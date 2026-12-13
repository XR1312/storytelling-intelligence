"""Host-side session with a running Unreal Editor (through its built-in MCP server).

    ed = Editor(port=8000)
    ed.py("E.j(E.exists('/Game/SI/Core/BP_SI_Director'))")     # python inside the editor, si_editor preloaded as E
    ed.call("EditorToolset.AssetToolset", "Exists", {"path": "/Game/..."})
"""
import json
import os
import sys
import tempfile
import time

from .uemcp import UEMcp

HERE = os.path.dirname(os.path.abspath(__file__))
UE_HELPERS = os.path.join(os.path.dirname(HERE), "ue")

AT = "EditorToolset.AssetToolset"
DT = "EditorToolset.DataTableToolset"
SM = "EditorToolset.StaticMeshToolset"

PREAMBLE = (
    "import sys, importlib, json\n"
    "import unreal\n"
    "_P = r'%s'\n"
    "if _P not in sys.path:\n"
    "    sys.path.insert(0, _P)\n"
    "import si_editor as E\n"
    "importlib.reload(E)\n"
    "import si_level as L\n"
    "importlib.reload(L)\n"
) % UE_HELPERS


class EditorError(RuntimeError):
    pass


class Editor:
    def __init__(self, port=None, verbose=True):
        self.port = port or int(os.environ.get("UE_MCP_PORT", "8000"))
        self.c = UEMcp(port=self.port)
        self.verbose = verbose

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
            raise EditorError("%s.%s failed: %s" % (toolset.split(".")[-1], tool, msg[:3000]))
        return v

    def py(self, code):
        """Python inside the editor; the last expression is returned (JSON-decoded when possible)."""
        v, err = self.c.py(PREAMBLE + code)
        if err:
            raise EditorError("editor python failed: %s" % (str(v)[:4000]))
        if not isinstance(v, str):
            return v
        try:
            return json.loads(v)
        except Exception:
            return v

    def py_json(self, func, payload):
        """Call `func(<payload>)` inside the editor; the payload travels as a UTF-8 JSON file (no escaping problems)."""
        fd, tmp = tempfile.mkstemp(prefix="si_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        try:
            return self.py("with open(%r, encoding='utf-8') as _f:\n    _p = json.load(_f)\nE.j(%s(_p))\n" % (tmp, func))
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass

    # ------------------------------------------------------------------ assets
    def exists(self, path):
        return bool(self.call(AT, "Exists", {"path": path}))

    def ref(self, path):
        name = path.rsplit("/", 1)[-1]
        return {"refPath": path if "." in name else "%s.%s" % (path, name)}

    def save_all(self):
        return self.py("unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)")

    def fill_table(self, folder, name, struct_path, rows):
        """Create (if needed) and refill a DataTable from a list of row dicts (each with a 'Name' key)."""
        path = "%s/%s" % (folder, name)
        if not self.exists(path):
            self.py("E.ensure_dir(%r)\n'ok'" % folder)
            self.call(DT, "Create", {"folderPath": folder, "assetName": name, "schema": self.ref(struct_path)})
        fd, tmp = tempfile.mkstemp(prefix="si_dt_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        try:
            r = self.py(
                "dt = E.load(%r)\n"
                "ok = unreal.DataTableFunctionLibrary.fill_data_table_from_json_file(dt, %r)\n"
                "E.save(dt)\n"
                "E.j({'ok': bool(ok), 'rows': len(unreal.DataTableFunctionLibrary.get_data_table_row_names(dt))})\n" % (path, tmp))
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        if not r.get("ok") or r.get("rows") != len(rows):
            raise EditorError("fill_table %s: %s (expected %d rows)" % (path, r, len(rows)))
        return path

    def import_mesh(self, fbx, folder, name):
        self.py("E.ensure_dir(%r)\n'ok'" % folder)
        return self.call(SM, "ImportFile", {"folderPath": folder, "assetName": name, "sourceFile": os.path.abspath(fbx), "bImportMaterials": False,
                                            "bImportTextures": False, "bCombineMeshes": True, "bReplaceExisting": True, "bSave": True,
                                            "bImportCollision": False})

    def wait(self, predicate_code, timeout=120.0, every=0.5):
        """Poll an in-editor expression until it is truthy."""
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.py(predicate_code):
                return True
            time.sleep(every)
        return False
