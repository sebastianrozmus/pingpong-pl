"""Tabela: goły Bielik-Minitron-7B-v3.0 vs goły Bielik-11B v3.0 i v3.2 (PingPong-PL 1.5, ten sam rozmówca Haiku,
te same postacie i sytuacje). Sędziowie lokalni: B1 (Bielik-11B-v3.2 + raport Raroga) i Raróg A. Bez sędziów API.
Uruchomienie: ~/straznik-venv/bin/python minitron_table.py  ->  work-minitron/WYNIKI.md (+ .json)
"""
import json
import os
import sys
from collections import defaultdict

PP = "/mnt/d/dev/pingpong-pl"
W = f"{PP}/work-minitron"
J = f"{PP}/judge-rarog"
sys.path.insert(0, J)
from analyze import bielik_conv, components, mean  # noqa: E402

MINI = "bielik-minitron-7b-v3.0"
TAGS = [MINI, MINI + "@gra", "bielik-11b-v3.0", "bielik-11b-v3.0@gra", "bielik-11b-v3.2", "bielik-11b-v3.2@gra"]


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if os.path.exists(p) else []


def b1_map(path):
    d = {}
    for x in jl(path):
        if x.get("valid") and x.get("rep", 0) == 0:
            d[x["pid"]] = bielik_conv(x)
    return d


def main():
    per = defaultdict(lambda: defaultdict(list))
    cell = {}
    # Minitron: Raróg A z jr-out/turns.jsonl, B1 z jr-out/bielik/B1.jsonl
    b1m = b1_map(f"{W}/jr-out/bielik/B1.jsonl")
    for r in jl(f"{W}/jr-out/turns.jsonl"):
        _, score, _, _ = components(r)
        per[r["model"]]["rarog"].append(score)
        cell[r["pid"]] = (r["model"], r["char"], r["situation"])
        if r["pid"] in b1m:
            for k in ("wynik", "w_roli", "zabawa", "jezyk"):
                per[r["model"]]["b1_" + k].append(b1m[r["pid"]][k])
    # gołe Bieliki 11B: oceny z pełnej edycji 1.5 (judge-rarog/out)
    b1 = b1_map(f"{J}/out/bielik/B1.jsonl")
    for c in jl(f"{J}/out/rarog_scores.jsonl"):
        m = c["model"]
        if m not in TAGS or m.startswith(MINI):
            continue
        per[m]["rarog"].append(c["rarog"])
        if c["pid"] in b1:
            for k in ("wynik", "w_roli", "zabawa", "jezyk"):
                per[m]["b1_" + k].append(b1[c["pid"]][k])
    # czas na turę: secs = cała rozmowa (z rozmówcą Haiku), model_secs = tylko gracz (ed. 1.5 nie zapisywała model_secs)
    tim = {}
    for t in TAGS:
        base = f"{W}/out/{t}.jsonl" if t.startswith(MINI) else f"{PP}/work15/out/{t}.jsonl"
        rs = jl(base)
        turns = sum(len([m for m in r["messages"] if m["role"] == "assistant"]) for r in rs) or 1
        tim[t] = {"s_tura": sum(r.get("secs", 0) for r in rs) / turns,
                  "s_tura_gracz": (sum(r["model_secs"] for r in rs) / turns) if rs and "model_secs" in rs[0] else None,
                  "znaki_tura": sum(len(m["content"]) for r in rs for m in r["messages"] if m["role"] == "assistant") / turns}
    vram = json.load(open(f"{W}/logs/vram.json")) if os.path.exists(f"{W}/logs/vram.json") else {}
    f2 = lambda v: "–" if v is None else f"{v:.2f}"  # noqa: E731
    rows, out = [], {}
    hdr = ("| model | n | B1 wynik | B1 w_roli | B1 zabawa | B1 jezyk | Raróg A | s/turę (z rozmówcą) | s/turę gracz | "
           "znaki/turę | VRAM |\n|---|---|---|---|---|---|---|---|---|---|---|")
    groups = [(t, [t]) for t in TAGS] + [("razem " + b, [b, b + "@gra"]) for b in (MINI, "bielik-11b-v3.0", "bielik-11b-v3.2")]
    for name, ts in groups:
        g = defaultdict(list)
        for t in ts:
            for k, v in per[t].items():
                g[k] += v
        o = {k: mean(v) if v else None for k, v in g.items()}
        o["n"] = len(g["rarog"])
        o["n_b1"] = len(g["b1_wynik"])
        tt = [tim[t] for t in ts]
        o["s_tura"] = mean([x["s_tura"] for x in tt])
        sg = [x["s_tura_gracz"] for x in tt if x["s_tura_gracz"] is not None]
        o["s_tura_gracz"] = mean(sg) if sg else None
        o["znaki_tura"] = mean([x["znaki_tura"] for x in tt])
        base = ts[0].split("@")[0]
        o["vram"] = vram.get(base)
        out[name] = o
        rows.append(f"| {name} | {o['n']} (B1 {o['n_b1']}) | {f2(o.get('b1_wynik'))} | {f2(o.get('b1_w_roli'))} | "
                    f"{f2(o.get('b1_zabawa'))} | {f2(o.get('b1_jezyk'))} | {f2(o.get('rarog'))} | {f2(o['s_tura'])} | "
                    f"{f2(o['s_tura_gracz'])} | {o['znaki_tura']:.0f} | {o['vram'] or '–'} |")
    md = ["# Goły Bielik-Minitron-7B-v3.0 vs goły Bielik-11B v3.0 / v3.2 (PingPong-PL 1.5, sędziowie lokalni)", "",
          "Rozmówca: claude-haiku-5-5 (jak w ed. 1.5), 16 postaci × 4 sytuacje × tryb ogólny/@gra, ziarno gracza 7, "
          "Q5_K_M w Ollamie 0.40.21 (FA, KV q8_0). Oceny 1–5: B1 = Bielik-11B-v3.2 + raport Raroga (per tura, "
          "w_roli = śr.(głos, spójność), zabawa = śr.(humor, zaangażowanie), wynik = śr.(w_roli, zabawa, jezyk)); "
          "Raróg A = sędzia regułowy (fleksja, budżet, sztampa, wyjście z roli…). Sędzia B1 to Bielik 11B v3.2: możliwa "
          "preferencja własnej rodziny (gołe Bieliki, w tym Minitron). Czas ed. 1.5 obejmuje rozmówcę Haiku (osobny czas "
          "gracza nie był zapisywany); VRAM gołych 11B nie był mierzony w ed. 1.5 (pomiar v3.2 w instancji sędziego).", "",
          hdr] + rows + [""]
    open(f"{W}/WYNIKI.md", "w", encoding="utf-8", newline="\n").write("\n".join(md))
    json.dump(out, open(f"{W}/WYNIKI.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print("\n".join(md))


if __name__ == "__main__":
    main()
