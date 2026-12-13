#!/usr/bin/env python3
"""Minimal direct client for the Unreal Editor MCP server (streamable HTTP).

Usage:
  python uemcp.py call <Toolset> <Tool> '<json-args>' [--port 8000] [--max 4000]
  python uemcp.py py <script.py | -> [--port 8000] [--max 4000]     # run Python in the editor
  python uemcp.py top <tool> '<json-args>'                           # top-level MCP tool
  python uemcp.py dsl-read <AssetPath> [scope]
  python uemcp.py dsl-write <AssetPath> <file.dsl> [scope]

Only uses the Python standard library so it works with any interpreter.
"""
import json, sys, urllib.request, urllib.error, argparse, io, os, base64, time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


class UEMcp:
    def __init__(self, port=8000, host="127.0.0.1", timeout=600):
        self.url = f"http://{host}:{port}/mcp"
        self.timeout = timeout
        self.sid = None
        self._id = 0
        self._init()

    def _post(self, payload, expect_response=True):
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.sid:
            headers["Mcp-Session-Id"] = self.sid
            headers["MCP-Protocol-Version"] = "2025-06-18"
        req = urllib.request.Request(self.url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self.sid = sid
            ctype = resp.headers.get("content-type", "")
            body = resp.read().decode("utf-8", errors="replace")
        if not expect_response or not body.strip():
            return None
        if "text/event-stream" in ctype:
            last = None
            for line in body.splitlines():
                if line.startswith("data:"):
                    try:
                        msg = json.loads(line[5:].strip())
                    except Exception:
                        continue
                    if "result" in msg or "error" in msg:
                        last = msg
            return last
        return json.loads(body)

    def _init(self):
        self._id += 1
        self._post({"jsonrpc": "2.0", "id": self._id, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "si-uemcp", "version": "0.1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_response=False)

    def raw_tool(self, name, arguments):
        self._id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                          "params": {"name": name, "arguments": arguments}})
        if msg is None:
            raise RuntimeError("no response")
        if "error" in msg:
            raise RuntimeError(json.dumps(msg["error"], ensure_ascii=False))
        return msg["result"]

    def call(self, toolset, tool, arguments=None):
        """Call a toolset tool. Returns (value, images, is_error)."""
        for _ in range(90):
            res = self.raw_tool("call_tool", {"toolset_name": toolset, "tool_name": tool, "arguments": arguments or {}})
            out = self._unpack(res)
            # The editor refuses tools while a slow task (import, save, shader compile dialog) runs: wait and retry.
            if out[2] and isinstance(out[0], str) and out[0].startswith("Not run: the Unreal Editor is running a slow task"):
                time.sleep(2.0)
                continue
            return out
        return out

    def top(self, tool, arguments=None):
        return self._unpack(self.raw_tool(tool, arguments or {}))

    @staticmethod
    def _unpack(res):
        texts, images = [], []
        for c in res.get("content", []):
            if c.get("type") == "text":
                texts.append(c.get("text", ""))
            elif c.get("type") == "image":
                images.append(c)
        value = res.get("structuredContent")
        if value is None:
            joined = "\n".join(texts)
            try:
                value = json.loads(joined)
            except Exception:
                value = joined
        if isinstance(value, dict) and set(value.keys()) == {"returnValue"}:
            value = value["returnValue"]
        return value, images, bool(res.get("isError"))

    def py(self, code):
        v, imgs, err = self.call("editor_toolset.toolsets.python_scripting.PythonScriptingTools", "execute_python",
                                 {"script": {"content": code, "language": "Python"}})
        return v, err


def _show(value, maxlen):
    s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1)
    if maxlen and len(s) > maxlen:
        s = s[:maxlen] + f"\n...[truncated {len(s) - maxlen} chars]"
    print(s)


def _type(p, depth=0):
    if not isinstance(p, dict):
        return "?"
    if "anyOf" in p:
        return "|".join(_type(x, depth) for x in p["anyOf"])
    t = p.get("type")
    title = p.get("title", "")
    if t == "object":
        props = p.get("properties", {})
        if set(props.keys()) == {"refPath"}:
            return "ref<" + title.split(".")[-1].split("@")[-1] + ">"
        if props and depth < 2:
            req = set(p.get("required", []))
            return "{" + ", ".join(f"{k}{'' if k in req else '?'}:{_type(v, depth + 1)}" for k, v in props.items()) + "}"
        return title or "object"
    if t == "array":
        return "[" + _type(p.get("items", {}), depth) + "]"
    if "enum" in p:
        return "enum(" + "|".join(map(str, p["enum"])) + ")"
    return str(t)


def _sig(short, t):
    sch = t.get("inputSchema", {})
    req = set(sch.get("required", []))
    parts = []
    notes = []
    for k, v in sch.get("properties", {}).items():
        parts.append(f"{k}{'' if k in req else '?'}: {_type(v)}")
        d = (v.get("description") or "").strip().replace("\n", " ")
        if d and "软路径" not in d:
            notes.append(f"      {k}: {d[:260]}")
    out = t.get("outputSchema", {}).get("properties", {}).get("returnValue")
    desc = (t.get("description") or "").strip().replace("\n", " ")
    s = f"- {short}({', '.join(parts)})" + (f" -> {_type(out)}" if out else "") + f"\n    {desc[:400]}"
    if notes:
        s += "\n" + "\n".join(notes)
    return s


def _save_images(images, out_prefix):
    paths = []
    for i, im in enumerate(images):
        data = im.get("data")
        if not data:
            continue
        ext = ".png" if "png" in im.get("mimeType", "png") else ".jpg"
        p = f"{out_prefix}{'' if i == 0 else '_' + str(i)}{ext}"
        with open(p, "wb") as f:
            f.write(base64.b64decode(data))
        paths.append(p)
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("args", nargs="*")
    ap.add_argument("--port", type=int, default=int(os.environ.get("UE_MCP_PORT", "8000")))
    ap.add_argument("--max", type=int, default=6000)
    ap.add_argument("--img", default=None, help="path prefix to save returned images")
    a = ap.parse_args()
    c = UEMcp(port=a.port)
    try:
        if a.cmd == "call":
            toolset, tool = a.args[0], a.args[1]
            arguments = json.loads(a.args[2]) if len(a.args) > 2 else {}
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            v, imgs, err = c.call(toolset, tool, arguments)
        elif a.cmd == "top":
            arguments = json.loads(a.args[1]) if len(a.args) > 1 else {}
            v, imgs, err = c.top(a.args[0], arguments)
        elif a.cmd == "sig":
            # compact signatures: sig <Toolset> [ToolNameFilter...]  (filters are case-insensitive substrings)
            ts = a.args[0]
            d, _, _ = c.top("describe_toolsets", {"toolset_names": [ts], "include_schemas": True})
            tools = d["toolsets"][ts]["tools"]
            flt = [f.lower() for f in a.args[1:]]
            for t in sorted(tools, key=lambda t: t["name"]):
                short = t["name"].split(".")[-1]
                if flt and not any(f == short.lower() or (f.endswith("*") and f[:-1] in short.lower()) for f in flt):
                    continue
                print(_sig(short, t))
            sys.exit(0)
        elif a.cmd == "shot":
            # shot <out-prefix> [maxRes]  -> game viewport when PIE is running, else the level editor viewport
            res = int(a.args[1]) if len(a.args) > 1 else 1280
            worlds, _, _ = c.call("SceneCaptureToolset.SceneCaptureToolset", "ListWorlds", {})
            pie = [w for w in (worlds or []) if w.get("worldType") in ("PIE", "Game")]
            if pie:
                v, imgs, err = c.call("SceneCaptureToolset.SceneCaptureToolset", "CaptureGameViewport",
                                      {"world": pie[0]["world"], "maxResolution": res})
            else:
                v, imgs, err = c.call("SceneCaptureToolset.SceneCaptureToolset", "CaptureEditorViewport", {"bShowUI": False})
            if isinstance(v, dict):
                v = {k: v[k] for k in ("width", "height", "warnings") if k in v}
            a.img = a.args[0]
        elif a.cmd == "log":
            # log [category] [n] [regex]
            args = {"maxEntries": int(a.args[1]) if len(a.args) > 1 else 30, "maxCharsPerEntry": 600}
            if a.args and a.args[0] not in ("", "*"):
                args["logCategory"] = a.args[0]
            if len(a.args) > 2:
                args["pattern"] = a.args[2]
            v, imgs, err = c.call("Engine.LogSubsystem", "GetLogEntries", args)
            if isinstance(v, list):
                v = "\n".join(e.split("]", 2)[-1] if e.startswith("[") else e for e in v)
        elif a.cmd == "pie":
            # pie start|stop
            tool = "StartPIE" if a.args[0] == "start" else "StopPIE"
            v, imgs, err = c.call("EditorToolset.EditorAppToolset", tool, {})
        elif a.cmd == "py":
            src = a.args[0]
            # stdin is read as bytes: the Windows console code page would garble Chinese string literals
            code = sys.stdin.buffer.read().decode("utf-8") if src == "-" else open(src, encoding="utf-8").read()
            v, err = c.py(code)
            imgs = []
        elif a.cmd == "dsl-read":
            v, imgs, err = c.call("BlueprintToolsets.BlueprintDslToolset", "Read",
                                  {"assetPath": a.args[0], "scope": a.args[1] if len(a.args) > 1 else ""})
            if isinstance(v, dict) and "dsl" in v:
                print("REVISION", v.get("revision"))
                v = v["dsl"]
        elif a.cmd == "dsl-write":
            dsl = open(a.args[1], encoding="utf-8").read()
            v, imgs, err = c.call("BlueprintToolsets.BlueprintDslToolset", "Write",
                                  {"assetPath": a.args[0], "dsl": dsl, "scope": a.args[2] if len(a.args) > 2 else ""})
            if isinstance(v, dict):
                v = {k: v[k] for k in v if k != "dsl" or not v.get("bDslOmitted")}
                if "dsl" in v and len(v["dsl"]) > 300:
                    v["dsl"] = "(canonical dsl returned, %d chars)" % len(v["dsl"])
        else:
            print("unknown cmd", a.cmd); sys.exit(2)
    except urllib.error.HTTPError as e:
        print("HTTP ERROR", e.code, e.read().decode("utf-8", "replace")[:2000]); sys.exit(1)
    except RuntimeError as e:
        print("RPC ERROR", str(e)[:4000]); sys.exit(1)
    if err:
        print("[TOOL ERROR]")
    _show(v, a.max)
    if imgs:
        prefix = a.img or os.path.join(os.environ.get("TEMP", "."), f"uemcp_{int(time.time())}")
        print("IMAGES:", _save_images(imgs, prefix))
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
