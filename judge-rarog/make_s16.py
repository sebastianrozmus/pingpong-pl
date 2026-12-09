"""Podzbiór S16 (kwadrat łaciński): 16 komórek postać×sytuacja (każda postać i każda sytuacja 2×) × wszystkie modele."""
import json
PP = "/mnt/d/dev/pingpong-pl"
key = json.load(open(f"{PP}/work15/judge/pp-key.json"))
chars = sorted({v["char"] for v in key.values()})
sits = sorted({v["situation"] for v in key.values()})
cells = [(chars[i], sits[i]) for i in range(8)] + [(chars[i], sits[(i + 3) % 8]) for i in range(8)]
pids = sorted(p for p, v in key.items() if (v["char"], v["situation"]) in cells)
json.dump({"cells": cells, "pids": pids}, open(f"{PP}/judge-rarog/s16.json", "w"), ensure_ascii=False, indent=1)
open(f"{PP}/judge-rarog/s16.txt", "w").write("\n".join(pids) + "\n")
print(len(cells), len(pids), len({key[p]["model"] for p in pids}))
