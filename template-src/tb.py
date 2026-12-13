"""Template builder helpers (host side). Drives the running Unreal Editor through its MCP server.

Every template asset is created by scripts in this folder so the storytelling template can be rebuilt
from scratch and reviewed as text (Blueprint graphs are written in the editor's Graph DSL).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "pipeline", "tools"))
from silib.uemcp import UEMcp  # noqa: E402

UE_HELPERS = os.path.join(ROOT, "pipeline", "tools", "ue")

BT = "BlueprintToolsets.BlueprintToolset"
DSL = "BlueprintToolsets.BlueprintDslToolset"
ADSL = "AnimBlueprintToolset.AnimBlueprintDslToolset"
US = "EditorToolset.UserDefinedStructToolset"
UE_ = "EditorToolset.UserDefinedEnumToolset"
DT = "EditorToolset.DataTableToolset"
AT = "EditorToolset.AssetToolset"

PREAMBLE = (
    "import sys, importlib, json\n"
    "import unreal\n"
    "_P = r'%s'\n"
    "if _P not in sys.path:\n"
    "    sys.path.insert(0, _P)\n"
    "import si_editor as E\n"
    "importlib.reload(E)\n"
) % UE_HELPERS


class BuildError(RuntimeError):
    pass


class TB:
    def __init__(self, port=None, verbose=True):
        self.c = UEMcp(port=port or int(os.environ.get("UE_MCP_PORT", "8000")))
        self.verbose = verbose

    # ------------------------------------------------------------------ plumbing
    def log(self, *a):
        if self.verbose:
            print(*a)
            sys.stdout.flush()

    def call(self, toolset, tool, args=None, ok_errors=()):
        v, imgs, err = self.c.call(toolset, tool, args or {})
        if err:
            msg = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
            for pat in ok_errors:
                if pat.lower() in msg.lower():
                    return None
            raise BuildError("%s.%s failed: %s" % (toolset.split(".")[-1], tool, msg[:3000]))
        return v

    def py(self, code, raw=False):
        """Run Python inside the editor. The last expression is the return value (JSON-decoded when possible)."""
        v, err = self.c.py(PREAMBLE + code)
        if err:
            raise BuildError("editor python failed: %s" % (str(v)[:4000]))
        if raw or not isinstance(v, str):
            return v
        try:
            return json.loads(v)
        except Exception:
            return v

    # ------------------------------------------------------------------ assets
    def exists(self, path):
        return bool(self.call(AT, "Exists", {"path": path}))

    def ref(self, path):
        name = path.rsplit("/", 1)[-1]
        return {"refPath": path if "." in name else "%s.%s" % (path, name)}

    # ------------------------------------------------------------------ data
    def ensure_struct(self, folder, name, fields):
        """fields: list of (name, type, extra) where type is a primitive name, 'obj:<ClassPath>' or 'struct:<StructPath>';
        extra may carry containerType / elementType / defaultValue."""
        path = "%s/%s" % (folder, name)
        if not self.exists(path):
            self.call(US, "Create", {"folderPath": folder, "assetName": name})
        s = self.ref(path)
        have = {v["name"] for v in self.call(US, "ListVariables", {"struct": s})}
        for f in fields:
            fname, ftype = f[0], f[1]
            extra = dict(f[2]) if len(f) > 2 else {}
            if fname in have:
                continue
            spec = {"name": fname}
            spec.update(extra)
            if ftype.startswith("obj:"):
                self.call(US, "AddObjectVariable", {"struct": s, "objectClass": {"refPath": ftype[4:]}, "spec": spec})
            elif ftype.startswith("struct:"):
                self.call(US, "AddStructVariable", {"struct": s, "structType": self.ref(ftype[7:]), "spec": spec})
            else:
                self.call(US, "AddVariable", {"struct": s, "typeName": ftype, "spec": spec})
        if "MemberVar_0" in have:
            self.call(US, "RemoveVariable", {"struct": s, "variableName": "MemberVar_0"})
        self.call(AT, "SaveAsset", {"assetPath": path})
        self.log("struct", path)
        return path

    def ensure_enum(self, folder, name, entries):
        path = "%s/%s" % (folder, name)
        if not self.exists(path):
            self.call(UE_, "Create", {"folderPath": folder, "assetName": name})
        e = self.ref(path)
        have = [x["displayName"] for x in self.call(UE_, "GetEnumerators", {"enum": e})]
        for d in entries:
            if d not in have:
                self.call(UE_, "AddEnumerator", {"enum": e, "displayName": d})
        self.call(AT, "SaveAsset", {"assetPath": path})
        self.log("enum", path)
        return path

    def fill_table(self, folder, name, struct_path, rows):
        """Create (if needed) and refill a DataTable from a list of row dicts (each with a 'Name' key)."""
        path = "%s/%s" % (folder, name)
        if not self.exists(path):
            self.call(DT, "Create", {"folderPath": folder, "assetName": name, "schema": self.ref(struct_path)})
        tmp = os.path.join(os.environ.get("TEMP", "."), "si_dt_%s.json" % name)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        r = self.py(
            "dt = E.load(%r)\n"
            "ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_file(dt, %r)\n"
            "E.save(dt)\n"
            "E.j({'ok': bool(ok), 'rows': len(unreal.DataTableFunctionLibrary.get_data_table_row_names(dt))})\n" % (path, tmp))
        if not r.get("ok") or r.get("rows") != len(rows):
            raise BuildError("fill_table %s: %s (expected %d rows)" % (path, r, len(rows)))
        self.log("table", path, r["rows"], "rows")
        return path

    # ------------------------------------------------------------------ blueprints
    def ensure_bp(self, folder, name, parent):
        path = "%s/%s" % (folder, name)
        if not self.exists(path):
            self.call(BT, "Create", {"folderPath": folder, "assetName": name, "assetType": {"refPath": parent}})
            self.log("created", path)
        return path

    def variables(self, bp):
        r = self.call(BT, "ListVariables", {"blueprint": self.ref(bp)})
        names = set()
        for v in r or []:
            if isinstance(v, dict):
                names.add(v.get("name") or v.get("variableName"))
            else:
                names.add(str(v))
        return names

    def add_vars(self, bp, specs):
        """specs: list of dicts {name, type, default?, category?, editable?, expose?, container?, tooltip?}
        type: editor wording ('Integer', 'Map of Name to String', ...), 'obj:<ClassPath>' or 'struct:<StructPath>'."""
        have = self.variables(bp)
        b = self.ref(bp)
        for s in specs:
            n, t = s["name"], s["type"]
            if n not in have:
                opts = {"category": s.get("category", "SI")}
                if s.get("container"):
                    opts["containerType"] = s["container"]
                if s.get("tooltip"):
                    opts["tooltip"] = s["tooltip"]
                if t.startswith("obj:"):
                    self.call(BT, "AddObjectVariable", {"blueprint": b, "variableName": n, "objectClass": {"refPath": t[4:]}, "options": opts})
                elif t.startswith("struct:"):
                    self.call(BT, "AddStructVariable", {"blueprint": b, "variableName": n, "structType": self.ref(t[7:]) if t[7:].startswith("/Game") else {"refPath": t[7:]}, "options": opts})
                else:
                    if s.get("default") is not None:
                        opts["defaultValue"] = str(s["default"])
                    self.call(BT, "AddVariable", {"blueprint": b, "variableName": n, "typeName": t, "options": opts})
            if s.get("editable"):
                self.call(BT, "SetVariableInstanceEditable", {"blueprint": b, "variableName": n, "bInstanceEditable": True})
            if s.get("expose"):
                self.call(BT, "SetVariableFlags", {"blueprint": b, "variableName": n, "flags": {"bExposeOnSpawn": True}})

    def remove_vars(self, bp, names):
        """Drop variables an older version of the template declared (no-op when they are already gone)."""
        have = self.variables(bp)
        for n in names:
            if n in have:
                self.call(BT, "RemoveVariable", {"blueprint": self.ref(bp), "variableName": n})

    def add_fns(self, bp, names, pure=()):
        for n in names:
            args = {"blueprint": self.ref(bp), "graphName": n}
            if n in pure:
                args["flags"] = {"bIsPure": True}
            self.call(BT, "AddFunctionGraph", args)

    def add_dispatchers(self, bp, specs):
        """specs: list of (name, [(param, type), ...])"""
        have = set()
        r = self.call(BT, "ListEventDispatchers", {"blueprint": self.ref(bp)})
        for d in r or []:
            p = d.get("refPath", "") if isinstance(d, dict) else str(d)
            have.add(p.rsplit(":", 1)[-1])
        for name, params in specs:
            if name in have:
                continue
            g = self.call(BT, "AddEventDispatcher", {"blueprint": self.ref(bp), "name": name})
            for pn, pt in params:
                if pt.startswith("obj:"):
                    self.call(BT, "AddObjectFunctionParam", {"graph": g, "paramName": pn, "objectClass": {"refPath": pt[4:]}, "bInputParam": True})
                else:
                    self.call(BT, "AddFunctionParam", {"graph": g, "paramName": pn, "paramType": pt, "bInputParam": True})

    def add_interface(self, bp, iface):
        self.call(BT, "AddInterface", {"blueprint": self.ref(bp), "interfaceClass": {"refPath": iface}})

    def write(self, bp, dsl, scope="", anim=False):
        if os.path.exists(dsl):
            with open(dsl, encoding="utf-8") as f:
                dsl = f.read()
        v = self.call(ADSL if anim else DSL, "Write", {"assetPath": bp, "dsl": dsl, "scope": scope})
        return v

    def read(self, bp, scope="", anim=False):
        v = self.call(ADSL if anim else DSL, "Read", {"assetPath": bp, "scope": scope})
        return v.get("dsl") if isinstance(v, dict) else v

    def compile(self, bp, save=True):
        r = self.call(BT, "CompileBlueprint", {"blueprint": self.ref(bp)})
        if save:
            self.call(AT, "SaveAsset", {"assetPath": bp})
        self.log("compiled", bp, r if r else "")
        return r

    def schema(self, bp, node):
        return self.call(DSL, "Schema", {"assetPath": bp, "nodeType": node})

    def find_nodes(self, bp, query):
        return self.call(DSL, "FindNodeReferences", {"assetPath": bp, "query": query})


if __name__ == "__main__":
    # quick lookups:  python tb.py find <bp> <query> | schema <bp> <node> | read <bp> [scope] | aread <bp> [scope]
    t = TB(verbose=False)
    cmd = sys.argv[1]
    if cmd == "find":
        print(t.find_nodes(sys.argv[2], " ".join(sys.argv[3:])))
    elif cmd == "schema":
        print(t.schema(sys.argv[2], sys.argv[3]))
    elif cmd == "read":
        print(t.read(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
    elif cmd == "aread":
        print(t.read(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "", anim=True))
    elif cmd == "comps":
        print(t.py("E.j(E.list_components(%r))" % sys.argv[2]))
