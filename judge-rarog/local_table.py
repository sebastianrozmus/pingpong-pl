"""Tabele lokalnych sędziów (Raróg na CPU, Raróg+Bielik B1, sam Bielik B0) obok sędziów API, edycja 1.5.

Lokalni sędziowie NIE wchodzą do rankingu głównego (ten liczy score.py z werdyktów API r1+r2).
Wejście: out/rarog_scores.jsonl (analyze.py: wynik Raroga + średnia API per rozmowa), out/bielik/B1.jsonl,
out/bielik/B0.jsonl (pełny przebieg, wszystkie rozmowy), s16.json.
B0 vs B1: ρ Spearmana na wspólnym zbiorze rozmów (ważne oceny B0 i B1) + sparowany bootstrap różnicy ρ(B1) − ρ(B0)
(losowanie pid ze zwracaniem, BOOT_REPS powtórzeń, stałe ziarno BOOT_SEED, 95% CI percentylowe).
Wiersze ocen: ostatni ważny wiersz dla (pid, rep), do tabel tylko rep 0 (rep 1 = celowe powtórki stabilności na S16). Wyjście: ../results/results-1.5-local-judges.md i .json (dla przeglądarki).
Uruchomienie (WSL): python3 local_table.py
"""
import json
import os
import random
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from analyze import bielik_conv, group, kendall, load_bielik, mean, spearman  # noqa: E402

OUT_MD = os.path.join(HERE, "..", "results", "results-1.5-local-judges.md")
OUT_JSON = os.path.join(HERE, "..", "results", "results-1.5-local-judges.json")
CR = ("w_roli", "zabawa", "jezyk", "wynik")
BOOT_REPS = 2000
BOOT_SEED = 15


def f2(v):
    return "–" if v is None else f"{v:.2f}"


def rank_of(vals):
    """miejsce 1 = najlepszy (remisy: średnie miejsce zaokrąglone w dół)."""
    order = sorted(vals, key=lambda k: -vals[k])
    return {k: i + 1 for i, k in enumerate(order)}


def rho_pair(sub, b0, b1, k):
    """ρ(B0), ρ(B1) vs API dla kryterium k: per rozmowa i per model (średnie modeli z tej próby)."""
    y = [c["api"][k] for c in sub]
    x0 = [b0[c["pid"]][k] for c in sub]
    x1 = [b1[c["pid"]][k] for c in sub]
    dm = defaultdict(lambda: ([], [], []))
    for c, a, u, v in zip(sub, y, x0, x1):
        d = dm[c["model"]]
        d[0].append(a), d[1].append(u), d[2].append(v)
    ms = sorted(dm)
    ym, m0, m1 = ([mean(dm[m][i]) for m in ms] for i in range(3))
    return {"conv": (spearman(x0, y), spearman(x1, y)), "model": (spearman(m0, ym), spearman(m1, ym))}


def pct(v, q):
    v = sorted(v)
    i = q * (len(v) - 1)
    lo = int(i)
    return v[lo] + (v[min(lo + 1, len(v) - 1)] - v[lo]) * (i - lo)


def bootstrap(sub, b0, b1):
    """Sparowany bootstrap ρ(B1) − ρ(B0): losowanie pid ze zwracaniem (ta sama próba dla obu sędziów)."""
    rng = random.Random(BOOT_SEED)
    n = len(sub)
    obs = {k: rho_pair(sub, b0, b1, k) for k in CR}
    diffs = {k: {"conv": [], "model": []} for k in CR}
    for _ in range(BOOT_REPS):
        s = [sub[rng.randrange(n)] for _ in range(n)]
        for k in CR:
            r = rho_pair(s, b0, b1, k)
            for lvl in ("conv", "model"):
                a, b = r[lvl]
                if a is not None and b is not None:
                    diffs[k][lvl].append(b - a)
    out = []
    for k in CR:
        for lvl in ("conv", "model"):
            d = diffs[k][lvl]
            r0, r1 = obs[k][lvl]
            lo, hi = pct(d, 0.025), pct(d, 0.975)
            p = min(1.0, 2 * min(sum(x <= 0 for x in d), sum(x >= 0 for x in d)) / len(d))
            out.append({"criterion": k, "level": lvl, "n_conv": n, "n_models": len({c["model"] for c in sub}),
                        "rho_b0": r0, "rho_b1": r1, "diff": r1 - r0, "ci_lo": lo, "ci_hi": hi, "p_two_sided": p,
                        "significant": lo > 0 or hi < 0, "reps": len(d)})
    return out


def main():
    A = [json.loads(l) for l in open(os.path.join(HERE, "out", "rarog_scores.jsonl"), encoding="utf-8") if l.strip()]
    byid = {c["pid"]: c for c in A}
    B = load_bielik()
    b1 = {p: bielik_conv(rr[0]) for p, rr in B["B1"].items() if p in byid}
    b0 = {p: bielik_conv(rr[0]) for p, rr in B["B0"].items() if p in byid}
    s16 = set(json.load(open(os.path.join(HERE, "s16.json")))["pids"])

    per = defaultdict(lambda: defaultdict(list))
    for c in A:
        m, p = c["model"], c["pid"]
        for k in CR:
            per[m]["api_" + k].append(c["api"][k])
        per[m]["rarog"].append(c["rarog"])
        if p in b1:
            for k in CR:
                per[m]["b1_" + k].append(b1[p][k])
        if p in b0:
            for k in CR:
                per[m]["b0_" + k].append(b0[p][k])
        if p in s16:
            per[m]["s16_api"].append(c["api"]["wynik"])
            per[m]["s16_rarog"].append(c["rarog"])
            if p in b1:
                per[m]["s16_b1"].append(b1[p]["wynik"])
            if p in b0:
                per[m]["s16_b0"].append(b0[p]["wynik"])
    M = {m: {k: mean(v) for k, v in d.items()} for m, d in per.items()}
    N = {m: {"n": len(d["rarog"]), "n_b1": len(d.get("b1_wynik", [])), "n_b0": len(d.get("b0_wynik", [])), "n_s16": len(d.get("s16_api", [])),
             "n_s16_b0": len(d.get("s16_b0", [])), "n_s16_b1": len(d.get("s16_b1", []))} for m, d in per.items()}
    mode = {c["model"]: c["mode"] for c in A}

    # korelacje Spearmana (tryb ogólny + @gra razem, jak w analysis.json)
    def corr(key_x, sub, f_x, ref="wynik"):
        x = [f_x(c) for c in sub]
        y = [c["api"][ref] for c in sub]
        dm = defaultdict(lambda: ([], []))
        for c, xv in zip(sub, x):
            dm[c["model"]][0].append(xv)
            dm[c["model"]][1].append(c["api"][ref])
        ms = sorted(dm)
        xm, ym = [mean(dm[m][0]) for m in ms], [mean(dm[m][1]) for m in ms]
        return {"judge": key_x, "ref": ref, "n_conv": len(sub), "n_models": len(ms),
                "conv": spearman(x, y), "model": spearman(xm, ym), "kendall_model": kendall(xm, ym)}

    A1 = [c for c in A if c["pid"] in b1]
    S0 = [c for c in A if c["pid"] in b0 and c["pid"] in s16]
    S0b1 = [c for c in S0 if c["pid"] in b1]
    C = [corr("Raróg+Bielik (B1) wynik", A1, lambda c: b1[c["pid"]]["wynik"]),
         corr("Raróg (CPU)", A, lambda c: c["rarog"])]
    for k in ("w_roli", "zabawa", "jezyk"):
        C.append(corr(f"B1 {k}", A1, lambda c, k=k: b1[c["pid"]][k], ref=k))
    # B0 na pełnym zbiorze: B0, B1 i Raróg na tym samym zbiorze rozmów (ważne oceny B0 i B1)
    AC = [c for c in A if c["pid"] in b0 and c["pid"] in b1]
    CF = []
    for k in CR:
        nm = "wynik" if k == "wynik" else k
        CF += [corr(f"sam Bielik (B0) {nm}", AC, lambda c, k=k: b0[c["pid"]][k], ref=k),
               corr(f"Raróg+Bielik (B1) {nm}", AC, lambda c, k=k: b1[c["pid"]][k], ref=k),
               corr("Raróg (CPU)", AC, lambda c: c["rarog"], ref=k)]
    BS = bootstrap(AC, b0, b1)

    CS = [corr("sam Bielik (B0) wynik", S0, lambda c: b0[c["pid"]]["wynik"]),
          corr("Raróg+Bielik (B1) wynik", S0b1, lambda c: b1[c["pid"]]["wynik"]),
          corr("Raróg (CPU)", S0, lambda c: c["rarog"])]

    # kontrola z analysis.json (analyze.py)
    an = json.load(open(os.path.join(HERE, "out", "analysis.json")))
    ref_b1 = an["bielik"]["B1"]["wynik"][:2]
    ref_r = [an["corr"][0]["vals"][0], an["corr"][0]["vals"][2]]
    for got, ref, nm in (((C[0]["conv"], C[0]["model"]), ref_b1, "B1"), ((C[1]["conv"], C[1]["model"]), ref_r, "Raróg")):
        if any(abs(a - b) > 1e-9 for a, b in zip(got, ref)):
            sys.exit(f"niezgodność z analysis.json ({nm}): {got} vs {ref}")

    L = ["# PingPong-PL edycja 1.5: sędziowie lokalni obok sędziów API", "",
         "Plik generuje `judge-rarog/local_table.py` (z `judge-rarog/out/`). **Lokalni sędziowie nie wchodzą do rankingu głównego**: "
         "ranking główny to średnia sędziów API (r1 gpt-6.2-sol, r2 claude-opus-5-5) liczona przez `score.py` (`results/results-1.5.md`). "
         "Kolumny lokalne są pomocnicze. Kolejność wierszy i miejsce API jak w rankingu głównym; „m.” = miejsce modelu u danego sędziego w tej tabeli.", ""]
    L += ["## Metoda", "",
          "- **Raróg (CPU)**: sam Raróg (część A), bez LLM, wszystkie 2048 rozmów. Wynik 1–5 ze składowych: fleksja, rodzaj mówiącego, "
          "formy imion, sprzeczność z kartą (NLI), budżet długości, powtórzenia i sztampa, echo rozmówcy, wyjście z roli, anglicyzmy.",
          f"- **Raróg+Bielik (B1)**: Bielik-11B-v3.2-Instruct Q5_K_M ocenia rozmowę, dostając w prompcie także raport Raroga. "
          f"Ważnych ocen {len(b1)} z {len(A)}; reszta to głównie rozmowy za długie na kontekst. Wynik = średnia z w_roli (głos, spójność), "
          "zabawa (humor, zaangażowanie) i jezyk, po turach (pierwsze powtórzenie oceny).",
          f"- **Sam Bielik (B0)**: ten sam Bielik bez raportu Raroga, **wszystkie rozmowy** (ważnych ocen {len(b0)} z {len(A)}; "
          "nieważne to błędy HTTP 400 przy rozmowach za długich na kontekst; wszystkie są nieważne także w B1). Porównanie B0 z B1 liczone na wspólnym "
          f"zbiorze {len(AC)} rozmów z ważną oceną obu wariantów. Osobno zostaje dawna tabela na podzbiorze S16 ({len(s16)} rozmów).",
          "- Z plików ocen brany jest ostatni ważny wiersz dla pary (pid, powtórzenie); w tabelach tylko pierwsze powtórzenie (rep 0). "
          "Dodatkowe wiersze rep 1 (51 rozmów z S16) to celowe powtórki do pomiaru stabilności, a nie duplikaty.", "",
          "**Stronniczość.** Modele neuro-npc są uczone na danych czyszczonych Rarogiem, więc Raróg jako sędzia mierzy częściowo to, "
          "na czym je uczono (fleksja, rodzaj, sztampa). Wariant B1 dostaje raport Raroga, więc dziedziczy część tego efektu. "
          "Przewagę neuro-npc u sędziów lokalnych trzeba czytać z tym zastrzeżeniem.", ""]

    def table(md, title):
        ms = [m for m in M if mode[m] == md]
        api_r = rank_of({m: M[m]["api_wynik"] for m in ms})
        b1_r = rank_of({m: M[m]["b1_wynik"] for m in ms})
        b0_r = rank_of({m: M[m]["b0_wynik"] for m in ms})
        ra_r = rank_of({m: M[m]["rarog"] for m in ms})
        ms.sort(key=lambda m: api_r[m])
        T = [f"## {title}", "",
             "| model | grupa | API wynik | m. API | **Raróg+Bielik (B1)** | m. B1 | n B1 | sam Bielik (B0) | m. B0 | n B0 | Raróg (CPU) | m. Raróg |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for m in ms:
            T.append(f"| {m} | {group(m)} | {f2(M[m]['api_wynik'])} | {api_r[m]} | **{f2(M[m]['b1_wynik'])}** | {b1_r[m]} | "
                     f"{N[m]['n_b1']}/{N[m]['n']} | {f2(M[m]['b0_wynik'])} | {b0_r[m]} | {N[m]['n_b0']}/{N[m]['n']} | "
                     f"{f2(M[m]['rarog'])} | {ra_r[m]} |")
        T += ["", f"Szczegóły B1 ({title.lower()}): kryteria API i B1 (1–5).", "",
              "| model | API w_roli | B1 w_roli | API zabawa | B1 zabawa | API jezyk | B1 jezyk |", "|---|---|---|---|---|---|---|"]
        for m in ms:
            T.append(f"| {m} | " + " | ".join(f"{f2(M[m]['api_' + k])} | {f2(M[m]['b1_' + k])}" for k in ("w_roli", "zabawa", "jezyk")) + " |")
        return T + [""], {m: {"api": M[m]["api_wynik"], "api_rank": api_r[m], "b1": M[m]["b1_wynik"], "b1_rank": b1_r[m],
                              "b1_w_roli": M[m]["b1_w_roli"], "b1_zabawa": M[m]["b1_zabawa"], "b1_jezyk": M[m]["b1_jezyk"],
                              "n": N[m]["n"], "n_b1": N[m]["n_b1"], "rarog": M[m]["rarog"], "rarog_rank": ra_r[m],
                              "b0": M[m]["b0_wynik"], "b0_rank": b0_r[m], "b0_w_roli": M[m]["b0_w_roli"],
                              "b0_zabawa": M[m]["b0_zabawa"], "b0_jezyk": M[m]["b0_jezyk"], "n_b0": N[m]["n_b0"]} for m in ms}

    t1, j1 = table("ogolny", "Tryb ogólny")
    t2, j2 = table("gra", "Tryb @gra")
    L += t1 + t2

    def ctab(rows):
        T = ["| sędzia lokalny | vs API | rozmowy (n) | ρ per rozmowa | modele (n) | ρ per model | τ Kendalla per model |",
             "|---|---|---|---|---|---|---|"]
        for r in rows:
            T.append(f"| {r['judge']} | {r['ref']} | {r['n_conv']} | {f2(r['conv'])} | {r['n_models']} | {f2(r['model'])} | {f2(r['kendall_model'])} |")
        return T

    L += ["## Zgodność z sędziami API (Spearman)", "",
          "Oba tryby razem (ogólny i @gra, 32 przebiegi modeli). Per model = korelacja średnich modeli.", ""] + ctab(C) + [""]

    L += ["## Sam Bielik (B0) vs Raróg+Bielik (B1): pełny zbiór", "",
          f"Wszyscy trzej sędziowie lokalni na tym samym zbiorze **{len(AC)} rozmów** (ważna ocena B0 i B1), oba tryby razem, "
          "każde kryterium lokalne zestawione z tym samym kryterium sędziów API (Raróg ma jeden wynik, więc przy każdym kryterium ten sam).", ""] + ctab(CF) + [""]
    L += [f"Sparowany bootstrap różnicy ρ(B1) − ρ(B0): losowanie rozmów (pid) ze zwracaniem, {BOOT_REPS} powtórzeń, ziarno {BOOT_SEED}; "
          "per model = korelacja średnich modeli liczonych z wylosowanej próby. 95% CI percentylowe; p = dwustronne z rozkładu bootstrapowego.", "",
          "| kryterium | poziom | ρ B0 | ρ B1 | ρ(B1) − ρ(B0) | 95% CI | p | istotne |", "|---|---|---|---|---|---|---|---|"]
    for r in BS:
        L.append(f"| {r['criterion']} | {'rozmowa' if r['level'] == 'conv' else 'model'} | {f2(r['rho_b0'])} | {f2(r['rho_b1'])} | "
                 f"{r['diff']:+.3f} | [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}] | {'<0.001' if r['p_two_sided'] < 0.001 else format(r['p_two_sided'], '.3f')} | {'tak' if r['significant'] else 'nie'} |")
    L += [""]

    L += ["## Sam Bielik (B0): podzbiór S16 (512 rozmów)", "",
          "Wszystkie kolumny liczone **tylko na S16** (te same rozmowy), więc liczby różnią się od pełnych tabel wyżej.", "",
          "| model | tryb | n S16 | API (S16) | Raróg+Bielik B1 (S16) | sam Bielik B0 (S16) | Raróg CPU (S16) |", "|---|---|---|---|---|---|---|"]
    js16 = {}
    for md in ("ogolny", "gra"):
        ms = sorted([m for m in M if mode[m] == md and "s16_api" in M[m]], key=lambda m: -M[m]["s16_api"])
        for m in ms:
            L.append(f"| {m} | {md} | {N[m]['n_s16']} | {f2(M[m]['s16_api'])} | {f2(M[m].get('s16_b1'))} | {f2(M[m].get('s16_b0'))} | {f2(M[m]['s16_rarog'])} |")
            js16[m] = {"api": M[m]["s16_api"], "b1": M[m].get("s16_b1"), "b0": M[m].get("s16_b0"), "rarog": M[m]["s16_rarog"],
                       "n": N[m]["n_s16"], "n_b0": N[m]["n_s16_b0"]}
    L += ["", "Zgodność z API na S16:", ""] + ctab(CS) + [""]

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"edition": "1.5", "note": "lokalni sędziowie poza rankingiem głównym", "ogolny": j1, "gra": j2,
                   "s16": js16, "corr": C, "corr_s16": CS, "n_b1": len(b1), "n_all": len(A), "n_s16": len(s16),
                   "n_b0": len(b0), "n_b0_b1": len(AC), "corr_b0_full": CF,
                   "bootstrap_b1_minus_b0": {"reps": BOOT_REPS, "seed": BOOT_SEED, "unit": "pid", "ci": 0.95, "rows": BS}},
                  f, ensure_ascii=False, indent=1)
    print("B1 ρ", f2(C[0]["conv"]), f2(C[0]["model"]), "| Raróg ρ", f2(C[1]["conv"]), f2(C[1]["model"]))
    for r in BS:
        print(r["criterion"], r["level"], f2(r["rho_b0"]), f2(r["rho_b1"]), f"{r['diff']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}] p={r['p_two_sided']:.3f}")


if __name__ == "__main__":
    main()
