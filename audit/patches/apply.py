#!/usr/bin/env python3
"""Apply block patches {index(1-based): {"cn":..., "md":..., "speaker":...}} to data/intermediate/chNN.json."""
import json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "intermediate")
n, patch_path = int(sys.argv[1]), sys.argv[2]
p = f"{ROOT}/ch{n:02d}.json"
d = json.load(open(p, encoding="utf-8"))
patch = json.load(open(patch_path, encoding="utf-8"))
changed = 0
for k, v in patch.items():
    if k == "_append":  # list of new blocks appended
        for b in v:
            d["blocks"].append({"speaker": b["speaker"], "cn": b["cn"], "md": b["md"], "py_book": None, "start": None})
            changed += 1
        continue
    if k.startswith("_"):  # top-level key override (e.g. "_vocab")
        d[k[1:]] = v
        continue
    b = d["blocks"][int(k) - 1]
    for f in ("speaker", "cn", "md"):
        if f in v and b.get(f) != v[f]:
            b[f] = v[f]
            changed += 1
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"ch{n:02d}: {changed} field changes across {len([k for k in patch if not k.startswith('_')])} blocks; total blocks now {len(d['blocks'])}")
