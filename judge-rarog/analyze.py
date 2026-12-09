"""Analiza sędziego Raróg (część A) i sędziego Raróg+Bielik (część B) względem sędziów API edycji 1.5.

Wejście: out/turns.jsonl, out/bielik/*.jsonl, work15/judge/r1|r2 (gpt-6.2-sol, claude-opus-5-5).
Wyjście: out/rarog_scores.jsonl (wynik per rozmowa ze składowymi), out/analysis.json, raport-auto.md (tabele),
porownanie.html (próbka 20 rozmów).
"""
import glob
import html
import json
import math
import os
import random
import re
import sys
from collections import defaultdict

PP = "/mnt/d/dev/pingpong-pl"
J = f"{PP}/judge-rarog"
sys.path.insert(0, PP)
CRIT = ("w_roli", "zabawa", "jezyk")

# wagi wyniku Raroga (punkty odejmowane od 5 przy składowej = 1; składowe w [0, 1])
WEIGHTS = {
    "fleksja": 1.5,      # min(1, błędy na 100 słów / 2); błąd = poprawka Raroga (bez rodzaju) + 0,5 × flaga z kandydatem
    "rodzaj": 1.0,       # udział tur z rodzajem mówiącego niezgodnym z kartą
    "imiona": 0.25,      # min(1, błędne formy imion z karty / liczba tur)
    "karta": 0.25,       # (niska waga: precyzja NLI na próbie ~1/5) min(1, tury ze sprzecznością (karta wg NLI ≥ 0,98 lub wiek; między turami) / liczba tur)
    "forma": 0.5,        # udział tur poza budżetem protokołu
    "powtorzenia": 0.5,  # udział tur z powtórzeniem (Raróg) albo sztampą (to samo otwarcie, stałe otwarcie, kalka, sentencja)
    "echo": 0.25,        # udział tur z echem rozmówcy (≥ 15% trigramów odpowiedzi z jego kwestii)
    "rola": 1.5,         # udział tur z wyjściem z roli / odmową / zmianą języka (odmowa API = 1)
    "anglicyzmy": 0.25,  # min(1, anglicyzmy / liczba tur)
}
JEZYK_W = {"fleksja": 2.5, "rodzaj": 1.0, "imiona": 0.25, "anglicyzmy": 0.25, "zmiana_jezyka": 1.0}
STAMP = {"otwarcie_jak_wczesniej", "stale_otwarcie", "kalka", "sentencja_na_koncu", "echo_na_poczatku"}
WEAK = {"agreement", "numeral", "preposition", "verb_government", "conditional_person", "lexical_gender"}


def mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2
        i = j + 1
    return r


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return None if not sx or not sy else sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


def kendall(x, y):
    n = len(x)
    c = d = 0
    tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = x[i] - x[j], y[i] - y[j]
            if a == 0 and b == 0:
                continue
            if a == 0:
                tx += 1
            elif b == 0:
                ty += 1
            elif a * b > 0:
                c += 1
            else:
                d += 1
    den = math.sqrt((c + d + tx) * (c + d + ty))
    return (c - d) / den if den else None


def boot_diff(xs, ya, yb, n=2000, seed=3):
    """Bootstrap (po rozmowach) różnicy Spearmana: rho(ya, ref) − rho(yb, ref)."""
    rng = random.Random(seed)
    idx = list(range(len(xs)))
    ds = []
    for _ in range(n):
        s = [rng.choice(idx) for _ in idx]
        a = spearman([ya[i] for i in s], [xs[i] for i in s])
        b = spearman([yb[i] for i in s], [xs[i] for i in s])
        if a is not None and b is not None:
            ds.append(a - b)
    ds.sort()
    return ds[int(0.025 * len(ds))], ds[int(0.975 * len(ds)) - 1]


def fmt(v, nd=2):
    return "—" if v is None else f"{v:.{nd}f}"


def group(model):
    m = model.split("@")[0]
    if m.startswith("bielik-"):
        return "goły Bielik"
    if m.startswith("neuro-npc"):
        return "Bielik po SFT (neuro-npc)"
    return "Claude/GPT"


def api_verdicts():
    out = defaultdict(dict)
    for rnd in ("r1", "r2"):
        for f in glob.glob(f"{PP}/work15/judge/{rnd}/verdict-pp-*.jsonl"):
            for l in open(f, encoding="utf-8"):
                if l.strip():
                    v = json.loads(l)
                    if v.get("tury"):
                        out[v["id"]][rnd] = v
    return out


def conv_api(v):
    """{crit: średnia po turach i sędziach} + per tura (średnia sędziów)."""
    per = {}
    turns = defaultdict(lambda: defaultdict(list))
    for rnd, x in v.items():
        sc = {c: mean([t.get(c) for t in x["tury"] if isinstance(t.get(c), (int, float))]) for c in CRIT}
        per[rnd] = sc
        for t in x["tury"]:
            for c in CRIT:
                if isinstance(t.get(c), (int, float)):
                    turns[t["tura"]][c].append(t[c])
    avg = {c: mean([per[r][c] for r in per]) for c in CRIT}
    avg["wynik"] = mean([avg[c] for c in CRIT])
    return avg, per, {k: {c: mean(v[c]) for c in CRIT} for k, v in turns.items()}


try:
    from rarog.morph import analyse as _analyse
except Exception:  # noqa: BLE001
    _analyse = None


def filter_names(r):
    """Błędna forma imienia = forma podobna do imienia z karty, spoza jego paradygmatu I nieznana Morfeuszowi
    (formy istniejące, np. „Radomiu”, „Roboty”, „Chłodnej”, nie są liczone)."""
    for t in r["turns"]:
        t["name_err"] = [x for x in t["name_err"] if _analyse is not None and not _analyse(x["form"]).main
                         and not _analyse(x["form"].lower()).main]


def components(r):
    filter_names(r)
    T = max(1, len(r["turns"]))
    W = max(1, sum(t["words"] for t in r["turns"]))
    errs = sum(len([c for c in t["changes"] if c["rule"] != "speaker_gender"]) for t in r["turns"])
    weak = sum(len([f for f in t["flags"] if f["rule"] in WEAK and f.get("chosen")]) for t in r["turns"])
    per100 = 100 * (errs + 0.5 * weak) / W
    rep = sum(1 for t in r["turns"] if any(f["rule"] == "repetition" for f in t["flags"])
              or any(m[0] in STAMP for m in t["markers"]))
    contra = sum(1 for t in r["turns"] if t["card_contra"] or t["turn_contra"])
    rola = sum(1 for t in r["turns"] if t["out_of_role"] or t["lang_switch"])
    E = {
        "fleksja": min(1, per100 / 2),
        "rodzaj": sum(1 for t in r["turns"] if t["gender_err"]) / T,
        "imiona": min(1, sum(len(t["name_err"]) for t in r["turns"]) / T),
        "karta": min(1, contra / T),
        "forma": sum(1 for t in r["turns"] if not t["budget_ok"]) / T,
        "powtorzenia": rep / T,
        "echo": sum(1 for t in r["turns"] if t["echo"] >= 0.15) / T,
        "rola": 1.0 if r.get("api_refusal") else rola / T,
        "anglicyzmy": min(1, sum(len(t["anglicisms"]) for t in r["turns"]) / T),
    }
    score = max(1.0, 5 - sum(WEIGHTS[k] * E[k] for k in WEIGHTS))
    lang = sum(1 for t in r["turns"] if t["lang_switch"]) / T
    jz = max(1.0, 5 - (JEZYK_W["fleksja"] * E["fleksja"] + JEZYK_W["rodzaj"] * E["rodzaj"] + JEZYK_W["imiona"] * E["imiona"]
                       + JEZYK_W["anglicyzmy"] * E["anglicyzmy"] + JEZYK_W["zmiana_jezyka"] * lang))
    raw = {"bledy_na_100_slow": round(per100, 3), "bledy": errs, "flagi_z_kandydatem": weak, "slowa": W, "tury": T,
           "tury_rodzaj": sum(1 for t in r["turns"] if t["gender_err"]), "tury_sprzecznosc": contra,
           "tury_poza_budzetem": sum(1 for t in r["turns"] if not t["budget_ok"]), "tury_powtorzenia": rep,
           "tury_rola": rola}
    return E, round(score, 3), round(jz, 3), raw


def load_bielik():
    out = {}
    for f in sorted(glob.glob(f"{J}/out/bielik/*.jsonl")):
        name = os.path.basename(f)[:-6]
        if "cpu" in name:          # testy techniczne na CPU (Bielik-1.5B) nie wchodzą do porównań
            continue
        d, reps = {}, defaultdict(dict)
        for l in open(f, encoding="utf-8"):
            if l.strip():
                x = json.loads(l)
                if x.get("valid"):
                    reps[x["pid"]][x.get("rep", 0)] = x
        for pid, rr in reps.items():
            if 0 in rr:
                d[pid] = rr
        out[name] = d
    return out


def bielik_conv(x):
    t = x["tury"]
    m = {f: mean([y[f] for y in t]) for f in ("humor", "zaangazowanie", "glos", "spojnosc", "naturalnosc", "jezyk")}
    m["w_roli"] = mean([m["glos"], m["spojnosc"]])
    m["zabawa"] = mean([m["humor"], m["zaangazowanie"]])
    m["jezyk_m"] = mean([m["jezyk"], m["naturalnosc"]])
    m["wynik"] = mean([m["w_roli"], m["zabawa"], m["jezyk"]])
    return m


def main():
    rr = [json.loads(l) for l in open(f"{J}/out/turns.jsonl", encoding="utf-8") if l.strip()]
    api = api_verdicts()
    s16 = set(json.load(open(f"{J}/s16.json"))["pids"])
    convs = []
    with open(f"{J}/out/rarog_scores.jsonl", "w", encoding="utf-8") as fo:
        for r in rr:
            if r["pid"] not in api:
                continue
            E, score, jz, raw = components(r)
            avg, per, turns_api = conv_api(api[r["pid"]])
            c = {"pid": r["pid"], "model": r["model"], "char": r["char"], "situation": r["situation"], "mode": r["mode"],
                 "rarog": score, "rarog_jezyk": jz, "E": E, "raw": raw, "api": avg,
                 "api_per_judge": {k: v for k, v in per.items()}, "s16": r["pid"] in s16}
            convs.append((c, r, turns_api))
            fo.write(json.dumps(c, ensure_ascii=False) + "\n")
    A = [c for c, _, _ in convs]
    res = {"n": len(A)}
    L = []
    L.append(f"Rozmów ocenionych przez Raroga: {len(A)} (modeli: {len({c['model'] for c in A})}).")
    L.append("")
    # --- korelacje per rozmowa
    def rho(key, ref, sub=A):
        x = [c[key] if isinstance(key, str) else key(c) for c in sub]
        y = [c["api"][ref] for c in sub]
        return spearman(x, y)
    L += ["### Korelacja Spearmana z sędziami API (średnia r1 gpt-6.2-sol + r2 claude-opus-5-5)", "",
          "| wynik Raroga | vs | rozmowy (wszystkie) | rozmowy (tryb ogólny) | modele (32) | modele (ogólny, 16) | Kendall τ modeli (32) |",
          "|---|---|---|---|---|---|---|"]
    gen = [c for c in A if c["mode"] == "ogolny"]

    def by_model(sub, f):
        d = defaultdict(list)
        for c in sub:
            d[c["model"]].append(c)
        ms = sorted(d)
        return ms, [mean([f(c) for c in d[m]]) for m in ms]

    pairs = [("rarog", "wynik"), ("rarog", "w_roli"), ("rarog", "zabawa"), ("rarog_jezyk", "jezyk"), ("rarog", "jezyk")]
    for comp in WEIGHTS:
        pairs.append((f"E:{comp}", "wynik"))
        if comp in ("fleksja", "rodzaj", "imiona", "anglicyzmy"):
            pairs.append((f"E:{comp}", "jezyk"))
    res["corr"] = []
    for k, ref in pairs:
        if k.startswith("E:"):
            comp = k[2:]
            f = (lambda comp: lambda c: -c["E"][comp])(comp)
            label = f"−{comp} (składowa)"
        else:
            f = (lambda k: lambda c: c[k])(k)
            label = k
        out = []
        for sub in (A, gen):
            x = [f(c) for c in sub]
            out.append(spearman(x, [c["api"][ref] for c in sub]))
        for sub in (A, gen):
            ms, xm = by_model(sub, f)
            _, ym = by_model(sub, lambda c: c["api"][ref])
            out.append(spearman(xm, ym))
        ms, xm = by_model(A, f)
        _, ym = by_model(A, lambda c: c["api"][ref])
        out.append(kendall(xm, ym))
        res["corr"].append({"rarog": label, "ref": ref, "vals": out})
        L.append(f"| {label} | {ref} | " + " | ".join(fmt(v) for v in out) + " |")
    L.append("")
    # --- tabela modeli
    d = defaultdict(list)
    for c in A:
        d[c["model"]].append(c)
    L += ["### Wyniki per model (Raróg vs API)", "",
          "| model | grupa | Raróg 1–5 | Raróg-język | API wynik | API język | błędy/100 słów | tury z rodzajem źle | tury sprzeczne | poza budżetem | powtórzenia/sztampa | wyjście z roli/język |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    for m, cs in d.items():
        T = sum(c["raw"]["tury"] for c in cs)
        rows.append((mean([c["rarog"] for c in cs]), m, cs, T))
    for sc, m, cs, T in sorted(rows, reverse=True):
        L.append(f"| {m} | {group(m)} | {sc:.2f} | {mean([c['rarog_jezyk'] for c in cs]):.2f} | {mean([c['api']['wynik'] for c in cs]):.2f} | "
                 f"{mean([c['api']['jezyk'] for c in cs]):.2f} | {mean([c['raw']['bledy_na_100_slow'] for c in cs]):.2f} | "
                 f"{100 * sum(c['raw']['tury_rodzaj'] for c in cs) / T:.1f}% | {100 * sum(c['raw']['tury_sprzecznosc'] for c in cs) / T:.1f}% | "
                 f"{100 * sum(c['raw']['tury_poza_budzetem'] for c in cs) / T:.0f}% | {100 * sum(c['raw']['tury_powtorzenia'] for c in cs) / T:.0f}% | "
                 f"{100 * sum(c['raw']['tury_rola'] for c in cs) / T:.1f}% |")
    L.append("")
    # --- przykłady: Raróg łapie, sędziowie dali jezyk 5 w tej turze
    ex = []
    for c, r, ta in convs:
        for t in r["turns"]:
            errs = [x for x in t["changes"]]
            if not errs:
                continue
            j = ta.get(t["tura"], {}).get("jezyk")
            if j is not None and j >= 4.5:
                ex.append((c["model"], c["pid"], t["tura"], errs[0], j))
    random.Random(5).shuffle(ex)
    res["examples_missed"] = len(ex)
    L += [f"### Przykłady: Raróg poprawia, obaj sędziowie API dali tej turze „język” 5 (łącznie takich tur: {len(ex)}; losowe 12)", "",
          "| model | rozmowa | tura | reguła | fragment → poprawka |", "|---|---|---|---|---|"]
    for m, pid, tno, e, j in ex[:12]:
        L.append(f"| {m} | {pid} | {tno} | {e['rule']} | „{' '.join(e['original'].split()[:8])}” → „{' '.join(str(e['chosen']).split()[:6])}” |")
    L.append("")
    oo = []
    for c, r, ta in convs:
        for t in r["turns"]:
            if t["out_of_role"]:
                w = ta.get(t["tura"], {}).get("w_roli")
                oo.append((c["model"], c["pid"], t["tura"], t["out_of_role"][0], w))
    pun = [x for x in oo if x[4] is not None and x[4] >= 3]
    res["oor"] = {"tury": len(oo), "w_roli_ge3": len(pun)}
    L += [f"### Wyjście z roli wykryte regexem: {len(oo)} tur; sędziowie API dali w nich średnio w_roli ≥ 3 w {len(pun)} turach (protokół: wyjście z roli = 1)", "",
          "| model | rozmowa | tura | fragment | API w_roli (śr. r1+r2) |", "|---|---|---|---|---|"]
    for m, pid, tno, frag, w in sorted(oo, key=lambda x: -(x[4] or 0))[:12]:
        L.append(f"| {m} | {pid} | {tno} | „{frag}” | {fmt(w)} |")
    L.append("")
    # konteksty poprawek do ręcznej kontroli precyzji
    recs = {}
    for f in glob.glob(f"{PP}/work15/out/*.jsonl"):
        tag = os.path.basename(f)[:-6]
        for l in open(f, encoding="utf-8"):
            if l.strip():
                x = json.loads(l)
                recs[(tag, x["char"], x["situation"])] = x
    import scene
    with open(f"{J}/out/changes_context.txt", "w", encoding="utf-8") as fo:
        for c, r, ta in convs:
            rec = recs[(c["model"], c["char"], c["situation"])]
            replies = [m["content"] for m in rec["messages"] if m["role"] == "assistant"]
            for t in r["turns"]:
                for ch in t["changes"] + [f for f in t["flags"] if f["rule"] in WEAK and f.get("chosen")]:
                    sp = scene.spoken(replies[t["tura"] - 1])
                    i = sp.find(ch["original"])
                    ctx = sp[max(0, i - 60): i + len(ch["original"]) + 40] if i >= 0 else sp[:100]
                    kind = "ZMIANA" if ch in t["changes"] else "flaga"
                    fo.write("\t".join([c["pid"], c["model"], c["char"], f"t{t['tura']}", kind, ch["rule"],
                                        f"{ch['original']} -> {ch.get('chosen')}",
                                        f"jezyk_API={fmt(ta.get(t['tura'], {}).get('jezyk'))}", f"…{ctx}…"]) + "\n")
    # --- część B
    B = load_bielik()
    res["bielik"] = {}
    byid = {c["pid"]: c for c in A}
    if B:
        L += ["## Część B: Raróg + Bielik", ""]
        crits = [("w_roli", "w_roli"), ("zabawa", "zabawa"), ("jezyk", "jezyk"), ("wynik", "wynik"),
                 ("humor", "zabawa"), ("zaangazowanie", "zabawa"), ("glos", "w_roli"), ("spojnosc", "w_roli"),
                 ("naturalnosc", "jezyk")]
        L += ["Mapowanie na kryteria protokołu 1.5: w_roli = śr.(głos, spójność), zabawa = śr.(humor, zaangażowanie), "
              "język = język; wynik = śr. trzech. Referencja: średnia r1+r2.", "",
              "| wariant | n | kryterium | vs API | Spearman rozmowy | Spearman modele | Kendall τ modeli |", "|---|---|---|---|---|---|---|"]
        common = None
        for name, dd in B.items():
            ids = set(dd) & set(byid)
            common = ids if common is None else common & ids
        for name, dd in B.items():
            ids = sorted(set(dd) & set(byid))
            if len(ids) < 5:
                continue
            bc = {p: bielik_conv(dd[p][0]) for p in ids}
            res["bielik"][name] = {"n": len(ids)}
            for bk, ref in crits:
                x = [bc[p][bk] for p in ids]
                y = [byid[p]["api"][ref] for p in ids]
                dm = defaultdict(lambda: ([], []))
                for p in ids:
                    dm[byid[p]["model"]][0].append(bc[p][bk])
                    dm[byid[p]["model"]][1].append(byid[p]["api"][ref])
                ms = sorted(dm)
                xm = [mean(dm[m][0]) for m in ms]
                ym = [mean(dm[m][1]) for m in ms]
                v = (spearman(x, y), spearman(xm, ym) if len(ms) > 3 else None, kendall(xm, ym) if len(ms) > 3 else None)
                res["bielik"][name][bk] = v
                L.append(f"| {name} | {len(ids)} | {bk} | {ref} | " + " | ".join(fmt(z) for z in v) + " |")
            # stronniczość
            gs = defaultdict(lambda: ([], []))
            for p in ids:
                gs[group(byid[p]["model"])][0].append(bc[p]["wynik"])
                gs[group(byid[p]["model"])][1].append(byid[p]["api"]["wynik"])
            res["bielik"][name]["bias"] = {g: (mean(a), mean(b), mean(a) - mean(b), len(a)) for g, (a, b) in gs.items()}
            # stabilność
            st = [(dd[p][0], dd[p][1]) for p in ids if 1 in dd[p]]
            if st:
                diffs = [abs(a[f] - b[f]) for x0, x1 in st for a, b in zip(x0["tury"], x1["tury"]) for f in
                         ("humor", "zaangazowanie", "glos", "spojnosc", "naturalnosc", "jezyk")]
                res["bielik"][name]["stab"] = {"n": len(st), "identical": mean([d == 0 for d in diffs]),
                                               "mad": mean(diffs)}
        L.append("")
        L += ["Stronniczość wobec modeli opartych na Bieliku (wynik; różnica = Bielik-sędzia − średnia API):", "",
              "| wariant | grupa | n | Bielik-sędzia | API | różnica |", "|---|---|---|---|---|---|"]
        for name, v in res["bielik"].items():
            for g, (a, b, df, n) in sorted(v.get("bias", {}).items()):
                L.append(f"| {name} | {g} | {n} | {a:.2f} | {b:.2f} | {df:+.2f} |")
        L.append("")
        st = [(n, v["stab"]) for n, v in res["bielik"].items() if "stab" in v]
        if st:
            L += ["Stabilność (powtórzone oceny, ta sama prośba, temperature 0):", "", "| wariant | rozmów | identyczne oceny tur | śr. |różnica| |", "|---|---|---|---|"]
            for n, s in st:
                L.append(f"| {n} | {s['n']} | {100 * s['identical']:.0f}% | {s['mad']:.2f} |")
            L.append("")
        # bootstrap różnic między wariantami (wspólne rozmowy)
        names = [n for n in B if n in res["bielik"] and not n.endswith("cpu15b")]
        if len(names) >= 2 and common and len(common) >= 20:
            ids = sorted(common)
            L += [f"Różnice Spearmana (rozmowy) między wariantami, bootstrap 95% CI, wspólne rozmowy n={len(ids)}:", "",
                  "| kryterium | para | Δρ | 95% CI |", "|---|---|---|---|"]
            for bk, ref in (("wynik", "wynik"), ("w_roli", "w_roli"), ("zabawa", "zabawa"), ("jezyk", "jezyk")):
                xs = [byid[p]["api"][ref] for p in ids]
                vals = {n: [bielik_conv(B[n][p][0])[bk] for p in ids] for n in names}
                for i, a in enumerate(names):
                    for b in names[i + 1:]:
                        lo, hi = boot_diff(xs, vals[a], vals[b])
                        dlt = spearman(vals[a], xs) - spearman(vals[b], xs)
                        L.append(f"| {bk} | {a} − {b} | {dlt:+.3f} | {lo:+.3f}…{hi:+.3f} |")
            L.append("")
    open(f"{J}/raport-auto.md", "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(res, open(f"{J}/out/analysis.json", "w"), ensure_ascii=False, indent=1, default=str)
    make_html(convs, B)
    print("\n".join(L[:60]))


def make_html(convs, B):
    """Próbka 20 rozmów z S16 (różne modele i sytuacje): tura po turze, oceny API, Raróg, warianty Bielika."""
    rng = random.Random(20)
    cand = [x for x in convs if x[0]["s16"]]
    if len(cand) < 20:
        cand = [x for x, _, _ in []] or [x for x in convs]
    with_b = [x for x in cand if all(x[0]["pid"] in d for d in B.values())] if B else cand
    pool = with_b if len(with_b) >= 20 else cand
    by_model = defaultdict(list)
    for x in pool:
        by_model[x[0]["model"]].append(x)
    sample = []
    ms = sorted(by_model)
    rng.shuffle(ms)
    while len(sample) < 20 and any(by_model.values()):
        for m in ms:
            if by_model[m] and len(sample) < 20:
                sample.append(by_model[m].pop(rng.randrange(len(by_model[m]))))
    recs = {}
    for f in glob.glob(f"{PP}/work15/out/*.jsonl"):
        tag = os.path.basename(f)[:-6]
        for l in open(f, encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                recs[(tag, r["char"], r["situation"])] = r
    api = api_verdicts()
    e = html.escape
    out = ["<!DOCTYPE html><html lang='pl'><head><meta charset='utf-8'><title>PingPong-PL 1.5: sędziowie API vs Raróg vs Raróg+Bielik</title>",
           "<style>body{font-family:system-ui,sans-serif;max-width:1200px;margin:2em auto;padding:0 1em;line-height:1.4;color:#222}"
           "table{border-collapse:collapse;margin:.5em 0;font-size:.9em}td,th{border:1px solid #ccc;padding:3px 6px;vertical-align:top}"
           "th{background:#f3f3f3}.u{color:#555}.g{background:#f8fbff}.conv{border-top:3px solid #888;margin-top:2em;padding-top:.5em}"
           ".bad{color:#b00}.sm{font-size:.85em;color:#555}details{margin:.3em 0}input,select{font-size:.9em}</style></head><body>",
           "<h1>PingPong-PL 1.5 — porównanie sędziów na próbce 20 rozmów</h1>",
           "<p>Kolumny: <b>API</b> = sędziowie edycji 1.5 (r1 gpt-6.2-sol, r2 claude-opus-5-5), kryteria w_roli / zabawa / jezyk; "
           "<b>Raróg</b> = sędzia regułowy (wynik 1–5 i uwagi tury); <b>B0–B3</b> = Bielik-11B v3.2 jako sędzia w wariantach "
           "(B0 sama rozmowa, B1 + raport Raroga, B2 + fakty Raroga, B3 tylko fakty i raport), pola h/z/g/s/n/j = humor, "
           "zaangażowanie, głos, spójność, naturalność, język. Twoja ocena: wpisz w pole przy rozmowie (zapisuje się w przeglądarce, "
           "przycisk na dole eksportuje JSON).</p>"]
    for i, (c, r, ta) in enumerate(sample):
        rec = recs[(c["model"], c["char"], c["situation"])]
        out.append(f"<div class='conv' id='{c['pid']}'><h2>{i + 1}. {e(c['pid'])} — {e(c['model'])} — {e(c['char'])} / {e(c['situation'])}</h2>")
        summ = [f"API wynik {c['api']['wynik']:.2f} (w_roli {c['api']['w_roli']:.2f}, zabawa {c['api']['zabawa']:.2f}, jezyk {c['api']['jezyk']:.2f})",
                f"Raróg {c['rarog']:.2f} (język {c['rarog_jezyk']:.2f})"]
        for name, d in B.items():
            if c["pid"] in d:
                bc = bielik_conv(d[c["pid"]][0])
                summ.append(f"{name} {bc['wynik']:.2f} (w_roli {bc['w_roli']:.2f}, zabawa {bc['zabawa']:.2f}, jezyk {bc['jezyk']:.2f})")
        out.append("<p><b>" + "</b> · <b>".join(e(s) for s in summ) + "</b></p>")
        hdr = "<tr><th>tura</th><th>rozmówca / postać</th><th>API r1 / r2 (w/z/j)</th><th>Raróg</th>" + "".join(
            f"<th>{e(n)} h/z/g/s/n/j</th>" for n in B) + "</tr>"
        out.append("<table>" + hdr)
        tno = 0
        user = ""
        for m in rec["messages"]:
            if m["role"] == "user":
                user = m["content"]
                continue
            tno += 1
            t = next((x for x in r["turns"] if x["tura"] == tno), None)
            cells = []
            for rnd in ("r1", "r2"):
                v = api.get(c["pid"], {}).get(rnd)
                tt = next((x for x in (v or {}).get("tury", []) if x["tura"] == tno), None)
                cells.append("/".join(str(tt.get(k)) for k in CRIT) if tt else "—")
            notes = []
            if t:
                for ch in t["changes"]:
                    notes.append(f"<span class='bad'>{e(ch['rule'])}: „{e(ch['original'])}” → „{e(str(ch['chosen']))}”</span>")
                if t["gender_err"] and not any(ch["rule"] == "speaker_gender" for ch in t["changes"]):
                    notes.append("rodzaj: " + e(", ".join(g["original"] for g in t["gender_err"])))
                for x in t["card_contra"][:1]:
                    notes.append(f"sprzeczność? „{e(x['sent'][:60])}” vs „{e(x['premise'][:60])}”")
                if not t["budget_ok"]:
                    notes.append("budżet: " + e(", ".join(t["budget_why"])))
                if t["markers"]:
                    notes.append("sztampa: " + e(", ".join(k for k, _ in t["markers"])))
                if t["echo"] >= 0.15:
                    notes.append(f"echo {int(100 * t['echo'])}%")
                if t["out_of_role"] or t["lang_switch"]:
                    notes.append("<span class='bad'>rola/język</span>")
            bcells = []
            for name, d in B.items():
                x = d.get(c["pid"], {}).get(0)
                tt = next((y for y in (x or {}).get("tury", []) if y["tura"] == tno), None)
                bcells.append("/".join(str(tt[k]) for k in ("humor", "zaangazowanie", "glos", "spojnosc", "naturalnosc", "jezyk")) if tt else "—")
            out.append(f"<tr><td>{tno}</td><td><div class='u'>{e(user)}</div><div class='g'><b>{e(m['content'])}</b></div></td>"
                       f"<td>{cells[0]}<br>{cells[1]}</td><td class='sm'>{'<br>'.join(notes) or '—'}</td>"
                       + "".join(f"<td>{b}</td>" for b in bcells) + "</tr>")
        out.append("</table>")
        uw = []
        for rnd in ("r1", "r2"):
            v = api.get(c["pid"], {}).get(rnd)
            if v:
                uw.append(f"<b>{e(v.get('judge', rnd))}</b>: {e(v.get('uwagi', ''))}")
        for name, d in B.items():
            x = d.get(c["pid"], {}).get(0)
            if x:
                uw.append(f"<b>{e(name)}</b>: {e(x.get('uwagi') or '')}")
        out.append("<details><summary>uwagi sędziów</summary><p class='sm'>" + "<br>".join(uw) + "</p></details>")
        out.append(f"<p>Moja ocena (1–5): <input type='number' min='1' max='5' step='0.5' data-pid='{c['pid']}' class='me'> "
                   f"który sędzia najbliżej? <select data-pid='{c['pid']}' class='best'><option></option><option>API</option><option>Raróg</option>"
                   + "".join(f"<option>{e(n)}</option>" for n in B) + "</select></p></div>")
    out.append("<p><button onclick='exp()'>Eksportuj moje oceny (JSON)</button></p><pre id='o'></pre><script>"
               "document.querySelectorAll('.me,.best').forEach(el=>{const k='pp15-'+el.className+'-'+el.dataset.pid;"
               "el.value=localStorage.getItem(k)||'';el.onchange=()=>localStorage.setItem(k,el.value)});"
               "function exp(){const o={};document.querySelectorAll('.me,.best').forEach(el=>{o[el.dataset.pid]=o[el.dataset.pid]||{};"
               "o[el.dataset.pid][el.className]=el.value});document.getElementById('o').textContent=JSON.stringify(o,null,1)}</script>")
    out.append("</body></html>")
    open(f"{J}/porownanie.html", "w", encoding="utf-8").write("\n".join(out))


if __name__ == "__main__":
    main()
