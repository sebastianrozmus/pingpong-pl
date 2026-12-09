"""Wejście sędziów lokalnych dla rozmów Minitrona: work-minitron/judge/pp-key.json i judge/r1/blind-pp-1.txt
(bloki jak w make_packets.py: karta + rozmowa, protokół 1.5). Identyfikatory pp-9001… (poza pulą ed. 1.5).
    python3 mk_judge_input.py
"""
import glob
import json
import os
import sys

PP = "/mnt/d/dev/pingpong-pl"
W = f"{PP}/work-minitron"
sys.path.insert(0, PP)
import make_packets  # noqa: E402
import scene  # noqa: E402

clist, slist = scene.load()
chars, sits = {c["id"]: c for c in clist}, {s["id"]: s for s in slist}
key, blocks, n = {}, [], 9000
for f in sorted(glob.glob(f"{W}/out/*.jsonl")):
    tag = os.path.basename(f)[:-6]
    for l in open(f, encoding="utf-8"):
        if not l.strip():
            continue
        d = json.loads(l)
        n += 1
        pid = f"pp-{n}"
        key[pid] = {"model": tag, "char": d["char"], "situation": d["situation"]}
        blocks.append(make_packets.block(pid, d, chars[d["char"]], sits[d["situation"]], d.get("protocol", "1.5")))
os.makedirs(f"{W}/judge/r1", exist_ok=True)
json.dump(key, open(f"{W}/judge/pp-key.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
open(f"{W}/judge/r1/blind-pp-1.txt", "w", encoding="utf-8").write("\n\n".join(blocks) + "\n")
print(len(key), "rozmów")
