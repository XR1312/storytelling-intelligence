"""Which characters can a font draw?  (No dependencies: reads the cmap table of a .ttf / .otf directly.)

The storytelling template ships four open fonts. Interface text falls back to the body font when a glyph is
missing, but lettering in the scene (Text 3D) has no fallback: a missing character is simply not there. So the
script check asks this module before anything is built.

    python fonts.py <font file>                 number of characters, some ranges
    python fonts.py --check "承天寺 · 中庭" title   characters of the text the template's title font lacks
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARAMS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "params", "fonts.json")
_CACHE = {}


def codepoints(path):
    """Set of Unicode code points a TrueType / OpenType font file maps to a glyph."""
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] == b"ttcf":                                   # a collection: use its first font
        base = struct.unpack(">I", d[12:16])[0]
    else:
        base = 0
    n = struct.unpack(">H", d[base + 4:base + 6])[0]
    cmap = None
    for i in range(n):
        tag, _, off, _ = struct.unpack(">4sIII", d[base + 12 + i * 16:base + 28 + i * 16])
        if tag == b"cmap":
            cmap = off
    if cmap is None:
        raise ValueError("no cmap table in " + path)
    count = struct.unpack(">H", d[cmap + 2:cmap + 4])[0]
    subs = []
    for i in range(count):
        pid, eid, off = struct.unpack(">HHI", d[cmap + 4 + i * 8:cmap + 12 + i * 8])
        subs.append((pid, eid, cmap + off))
    out = set()
    for pid, eid, off in subs:
        if not ((pid == 3 and eid in (1, 10)) or pid == 0):
            continue
        fmt = struct.unpack(">H", d[off:off + 2])[0]
        if fmt == 4:
            segx2 = struct.unpack(">H", d[off + 6:off + 8])[0]
            seg = segx2 // 2
            ends = struct.unpack(">%dH" % seg, d[off + 14:off + 14 + segx2])
            p = off + 16 + segx2
            starts = struct.unpack(">%dH" % seg, d[p:p + segx2])
            deltas = struct.unpack(">%dh" % seg, d[p + segx2:p + 2 * segx2])
            ro = p + 2 * segx2
            ranges = struct.unpack(">%dH" % seg, d[ro:ro + segx2])
            for k in range(seg):
                s, e = starts[k], ends[k]
                if s == 0xFFFF:
                    continue
                for c in range(s, e + 1):
                    if ranges[k] == 0:
                        g = (c + deltas[k]) & 0xFFFF
                    else:
                        q = ro + k * 2 + ranges[k] + (c - s) * 2
                        g = struct.unpack(">H", d[q:q + 2])[0]
                        if g:
                            g = (g + deltas[k]) & 0xFFFF
                    if g:
                        out.add(c)
        elif fmt == 12:
            groups = struct.unpack(">I", d[off + 12:off + 16])[0]
            for k in range(groups):
                s, e, g = struct.unpack(">III", d[off + 16 + k * 12:off + 28 + k * 12])
                out.update(range(s, e + 1))
    return out


def to_ranges(cps):
    out, start, prev = [], None, None
    for c in sorted(cps):
        if start is None:
            start = prev = c
        elif c == prev + 1:
            prev = c
        else:
            out.append([start, prev])
            start = prev = c
    if start is not None:
        out.append([start, prev])
    return out


def catalog():
    if "cat" not in _CACHE:
        try:
            with open(PARAMS, encoding="utf-8") as f:
                _CACHE["cat"] = json.load(f)["fonts"]
        except OSError:
            _CACHE["cat"] = {}
    return _CACHE["cat"]


def _set(role):
    key = "set:" + role
    if key not in _CACHE:
        f = catalog().get(role)
        if not f:
            return None
        s = set()
        for a, b in f["ranges"]:
            s.update(range(a, b + 1))
        _CACHE[key] = s
    return _CACHE[key]


def missing(text, role="body"):
    """Characters of `text` the template font `role` (body | title | fun | display) cannot draw. Unknown font: ''."""
    s = _set(role)
    if s is None:
        return ""
    out = []
    for ch in str(text):
        if ch in " \n\r\t　":
            continue
        if ord(ch) not in s and ch not in out:
            out.append(ch)
    return "".join(out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--check":
        m = missing(a[1], a[2] if len(a) > 2 else "body")
        print("missing: %s" % (" ".join("%s(U+%04X)" % (c, ord(c)) for c in m) if m else "none"))
    elif a:
        c = codepoints(a[0])
        print(len(c), "characters;", to_ranges(c)[:12], "...")
    else:
        print(__doc__)
