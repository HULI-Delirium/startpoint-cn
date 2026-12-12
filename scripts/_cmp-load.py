import json, sys, collections

def walk(node, path, out):
    if isinstance(node, dict):
        for k, v in node.items():
            walk(v, f"{path}.{k}" if path else k, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, f"{path}[]", out)
    else:
        out.append((path, node))

def profile(p):
    stats = collections.defaultdict(lambda: {"n": 0, "nulls": 0, "min": None, "max": None,
                                             "types": collections.Counter(), "strmax": 0,
                                             "over32": [], "over16": []})
    flat = []
    walk(p, "", flat)
    for path, v in flat:
        s = stats[path]
        s["n"] += 1
        s["types"][type(v).__name__] += 1
        if v is None:
            s["nulls"] += 1
        elif isinstance(v, bool):
            pass
        elif isinstance(v, int):
            s["min"] = v if s["min"] is None else min(s["min"], v)
            s["max"] = v if s["max"] is None else max(s["max"], v)
            if v > 2147483647 or v < -2147483648:
                if len(s["over32"]) < 5: s["over32"].append(v)
            elif v > 65535:
                if len(s["over16"]) < 5: s["over16"].append(v)
        elif isinstance(v, float):
            if len(s["over32"]) < 5: s["over32"].append(f"float:{v!r}")
        elif isinstance(v, str):
            s["strmax"] = max(s["strmax"], len(v))
    return stats

bad = profile(json.load(open(sys.argv[1], encoding="utf-8")))
good = profile(json.load(open(sys.argv[2], encoding="utf-8")))

print("=== A: values beyond int32 in BAD payload ===")
for path, s in bad.items():
    if s["over32"]:
        g = good.get(path)
        print(f"{path}: n={s['n']} over32={s['over32']} | good: min={g['min'] if g else '-'} max={g['max'] if g else '-'} n={g['n'] if g else '-'}")

print("\n=== B: >65535 in BAD where GOOD never exceeds 65535 (16-bit suspects) ===")
rows = []
for path, s in sorted(bad.items()):
    g = good.get(path)
    if not g or g["max"] is None or s["max"] is None:
        continue
    if s["max"] > 65535 and g["max"] <= 65535 and g["n"] > 0:
        rows.append((s["max"], path, s, g))
for mx, path, s, g in sorted(rows, reverse=True)[:40]:
    print(f"{path}: bad max={s['max']} min={s['min']} n={s['n']} | good max={g['max']} min={g['min']} n={g['n']}")

print("\n=== C: paths present in BAD but absent in GOOD ===")
for path in sorted(bad):
    if path not in good:
        print(f"{path}: n={bad[path]['n']} max={bad[path]['max']}")

print("\n=== D: type shape differs at same path ===")
for path in sorted(bad):
    g = good.get(path)
    if not g: continue
    if set(bad[path]["types"]) != set(g["types"]):
        print(f"{path}: bad types={dict(bad[path]['types'])} good types={dict(g['types'])}")

print("\n=== E: floats anywhere in BAD ===")
for path, s in bad.items():
    if s["types"].get("float"):
        print(f"{path}: floats={s['types']['float']} sample={s['over32'][:3]}")
