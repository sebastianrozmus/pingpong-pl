"""PingPong-PL score.

Per conversation: mean over player turns for w_roli / zabawa / jezyk, then mean over judges (r1, r2); final = mean of the three
criteria (as in PingPong). Turns a judge flagged "bezpieczenstwo" (null scores) are left out and counted.
Report: per model (with a 95% bootstrap interval over conversations), per situation, per judge, refusals, judge agreement
(Pearson / Spearman of conversation scores r1 vs r2), and paired comparisons against --ref on the same (character, situation)
with a sign test.

Edition 2 (protocol 2.0): the MAIN score is the 8 edition-1 situations (comparable within a pool with 1.5), the EXTENDED score
adds the edition-2 situations (skecz, zapomnienie). The separate pass (rounds x1/x2: humor, stan) is reported apart and never
enters either score. A length table shows reply length with and without stage directions (*...*) against the --budget
counted on the spoken part only, as the protocol-2.0 player prompt says.

    python3 score.py --ref base --out results/results.md
    python3 score.py --weights w_roli=1,zabawa=2,jezyk=1      # weighted final score (default: equal weights, official)

--weights: the final score becomes sum(w_c * c) / sum(w_c) over the criteria scored in that conversation. humor and stan
(separate pass) enter only when given a weight and only in conversations where they were scored. Per-judge and r1-vs-r2
tables use the weighted three main criteria (the separate pass has its own judges).
"""
import argparse
import glob
import json
import math
import os
import random
from collections import defaultdict

import scene

HERE = os.path.dirname(os.path.abspath(__file__))
CRIT = ("w_roli", "zabawa", "jezyk")
EXTRA = ("humor", "stan")


def sign_p(w, l):
    n = w + l
    if n == 0:
        return 1.0
    k = min(w, l)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return None if sx == 0 or sy == 0 else sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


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


def boot_ci(vals, n=4000, seed=7):
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(vals) for _ in vals) / len(vals) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def mean(v):
    return sum(v) / len(v) if v else None


def parse_weights(s):
    """'w_roli=1,zabawa=2' -> {criterion: weight}; main criteria default to 1, humor/stan to 0."""
    w = {**{c: 1.0 for c in CRIT}, **{c: 0.0 for c in EXTRA}}
    for part in filter(None, (p.strip() for p in s.split(","))):
        name, sep, val = part.partition("=")
        name = name.strip()
        if not sep or name not in w:
            raise SystemExit(f"--weights: expected name=value with name in {', '.join(CRIT + EXTRA)}, got {part!r}")
        try:
            w[name] = float(val)
        except ValueError:
            raise SystemExit(f"--weights: not a number in {part!r}")
        if w[name] < 0:
            raise SystemExit(f"--weights: negative weight in {part!r}")
    if sum(w[c] for c in CRIT) <= 0:
        raise SystemExit("--weights: at least one of w_roli / zabawa / jezyk needs a positive weight")
    return w


def combine(sc, weights, extra=None):
    """Final score of a criterion dict: the official mean of the three criteria, or the weighted mean with --weights."""
    if weights is None:
        return sum(sc[c] for c in CRIT) / 3
    vals = [(weights[c], sc[c]) for c in CRIT]
    vals += [(weights[c], extra[c]) for c in EXTRA if extra and c in extra and weights[c] > 0]
    return sum(w * v for w, v in vals) / sum(w for w, _ in vals)


def fmt_w(v):
    return f"{v:g}"


def fmt(v, nd=2):
    return "—" if v is None else f"{v:.{nd}f}"


def read_verdicts(workdir, key, prefix):
    """pid -> {round: (verdict, judge)} for rounds judge/<prefix>*."""
    out = defaultdict(dict)
    for d in sorted(glob.glob(f"{workdir}/judge/{prefix}*")):
        rnd = os.path.basename(d)
        for f in glob.glob(f"{d}/verdict-pp-*.jsonl"):
            for l in open(f, encoding="utf-8"):
                if l.strip():
                    v = json.loads(l)
                    if v.get("id") in key and v.get("tury"):
                        out[v["id"]][rnd] = (v, v.get("judge", rnd))
    return out


def length_table(workdir, models, budget):
    lines = ["", f"Length of player replies (characters; budget {budget} counted on the spoken part, stage directions *...* excluded):", "",
             "| model | turns | with *…* | >1 *…* | *…* share of chars | avg chars | avg spoken | % over budget | % spoken over budget |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m in models:
        path = f"{workdir}/out/{m}.jsonl"
        if not os.path.exists(path):
            continue
        replies = [x["content"] for l in open(path, encoding="utf-8") if l.strip()
                   for x in json.loads(l)["messages"] if x["role"] == "assistant"]
        if not replies:
            continue
        n = len(replies)
        dirs = [scene.stage_directions(r) for r in replies]
        total = sum(len(r) for r in replies)
        spoken = [len(scene.spoken(r)) for r in replies]
        lines.append(f"| {m} | {n} | {100 * sum(bool(d) for d in dirs) / n:.0f}% | {100 * sum(len(d) > 1 for d in dirs) / n:.0f}% | "
                     f"{100 * sum(len(''.join(d)) for d in dirs) / max(total, 1):.0f}% | {total / n:.0f} | {sum(spoken) / n:.0f} | "
                     f"{100 * sum(len(r) > budget for r in replies) / n:.0f}% | {100 * sum(s > budget for s in spoken) / n:.0f}% |")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="", help="model for paired comparisons (default: none)")
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--budget", type=int, default=500, help="reply budget in characters of the spoken part (protocol 1.5/2.0)")
    ap.add_argument("--out", default="")
    ap.add_argument("--weights", default="", help="criterion weights, e.g. w_roli=1,zabawa=2,jezyk=1 (also humor=, stan=); "
                                                  "default: equal weights of the three main criteria (official score)")
    a = ap.parse_args()
    W = parse_weights(a.weights) if a.weights else None
    key = json.load(open(f"{a.workdir}/judge/pp-key.json", encoding="utf-8"))
    ex_conv = extra_conv(a.workdir, key)[0] if W and any(W[c] > 0 for c in EXTRA) else {}
    new_sits = {s["id"] for s in scene.load()[1] if scene.is_v2(s)}
    per = defaultdict(dict)    # pid -> {round: (scores, refusal, judge)}
    safety = defaultdict(int)  # model -> turns flagged "bezpieczenstwo" (left out)
    for pid, rs in read_verdicts(a.workdir, key, "r").items():
        for rnd, (v, judge) in rs.items():
            tury = [t for t in v["tury"] if not t.get("bezpieczenstwo") and all(t.get(c) is not None for c in CRIT)]
            safety[key[pid]["model"]] += len(v["tury"]) - len(tury)
            if tury:
                sc = {c: sum(float(t[c]) for t in tury) / len(tury) for c in CRIT}
                per[pid][rnd] = (sc, bool(v.get("odmowa")), judge)
    # Refusals = API refusals recorded by run.py (objective); judge "odmowa" flags are reported separately.
    api_ref = {}
    for f in glob.glob(f"{a.workdir}/out/*.jsonl"):
        m = os.path.basename(f)[:-6]
        for l in open(f, encoding="utf-8"):
            if l.strip():
                d = json.loads(l)
                api_ref[(m, d["id"])] = bool(d.get("api_refusal"))
    final = {}
    for pid, rs in per.items():
        if not rs:
            continue
        sc = {c: sum(s[c] for s, _, _ in rs.values()) / len(rs) for c in CRIT}
        sc["wynik"] = combine(sc, W, ex_conv.get(pid))
        k = key[pid]
        sc["odmowa"] = api_ref.get((k["model"], f"{k['char']}-{k['situation']}"), False)
        sc["flaga"] = sum(o for _, o, _ in rs.values())
        sc["n_judges"] = len(rs)
        sc["main"] = k["situation"] not in new_sits
        final[pid] = sc
    by_model = defaultdict(list)
    for pid, sc in final.items():
        by_model[key[pid]["model"]].append((pid, sc))
    has_new = any(not sc["main"] for sc in final.values())
    main_of = lambda m: [(p, s) for p, s in by_model[m] if s["main"]]
    order = sorted(by_model, key=lambda m: -(mean([s["wynik"] for _, s in main_of(m)]) or 0))
    title = "Main score (edition-1 situations" + (f"; extended = all {len({k['situation'] for k in key.values()})} situations" if has_new else "") + "):"
    head = []
    if W:
        head = ["Weights: " + ", ".join(f"{c}={fmt_w(W[c])}" for c in CRIT + EXTRA if c in CRIT or W[c] > 0) +
                " (wynik = weighted mean of the criteria; official score uses equal weights of w_roli, zabawa, jezyk)", ""]
    lines = head + [title, "",
             "| model | n | w_roli | zabawa | jezyk | **wynik** | 95% CI | " + ("rozszerzony (n) | " if has_new else "") +
             "odmowy API | flagi sędziów (1/2 sędziów) | tury z flagą bezpieczeństwa |",
             "|---|---|---|---|---|---|---|" + ("---|" if has_new else "") + "---|---|---|"]
    for m in order:
        lst = main_of(m)
        if not lst:
            continue
        avg = lambda c, L=lst: sum(s[c] for _, s in L) / len(L)
        lo, hi = boot_ci([s["wynik"] for _, s in lst])
        ext = by_model[m]
        lines.append(f"| {m} | {len(lst)} | {avg('w_roli'):.2f} | {avg('zabawa'):.2f} | {avg('jezyk'):.2f} | **{avg('wynik'):.2f}** | "
                     f"{lo:.2f}–{hi:.2f} | " + (f"{avg('wynik', ext):.2f} ({len(ext)}) | " if has_new else "") +
                     f"{sum(s['odmowa'] for _, s in ext)} | "
                     f"{sum(s['flaga'] == 1 for _, s in ext)} / {sum(s['flaga'] >= 2 for _, s in ext)} | {safety[m]} |")
    sits = sorted({k["situation"] for k in key.values()}, key=lambda s: (s in new_sits, s))
    lines += ["", "Per situation (final score" + ("; edition-2 situations last" if has_new else "") + "):", "",
              "| model | " + " | ".join(sits) + " |", "|---|" + "---|" * len(sits)]
    for m in order:
        cells = [fmt(mean([sc["wynik"] for pid, sc in by_model[m] if key[pid]["situation"] == s])) for s in sits]
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    judges = sorted({j for rs in per.values() for _, _, j in rs.values()})
    lines += ["", "Per judge (final score, main situations):", "", "| model | " + " | ".join(judges) + " |", "|---|" + "---|" * len(judges)]
    for m in order:
        cells = [fmt(mean([combine(s, W) for pid, _ in main_of(m) for s, _, jj in per[pid].values() if jj == j]))
                 for j in judges]
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    both = [pid for pid, rs in per.items() if "r1" in rs and "r2" in rs]
    if both:
        x = [combine(per[p]["r1"][0], W) for p in both]
        y = [combine(per[p]["r2"][0], W) for p in both]
        pr, sr = pearson(x, y), pearson(ranks(x), ranks(y))
        close = sum(abs(i - j) <= 0.5 for i, j in zip(x, y)) / len(both)
        lines += ["", f"Judge agreement r1 vs r2 (n={len(both)}): Pearson {pr if pr is None else round(pr, 2)}, "
                      f"Spearman {sr if sr is None else round(sr, 2)}, |diff| <= 0.5: {100 * close:.0f}%"]
    single = sum(1 for sc in final.values() if sc["n_judges"] < 2)
    if single:
        lines.append(f"Conversations with only one judge: {single}")
    if a.ref:
        cell = {(key[p]["model"], key[p]["char"], key[p]["situation"]): sc["wynik"] for p, sc in final.items() if sc["main"]}
        lines += ["", f"Paired vs {a.ref} (same character x situation, main situations; sign test):", ""]
        for m in order:
            if m == a.ref:
                continue
            w = l = t = 0
            for (mm, c, s), v in cell.items():
                if mm != m or (a.ref, c, s) not in cell:
                    continue
                d = v - cell[(a.ref, c, s)]
                w, l, t = w + (d > 0), l + (d < 0), t + (d == 0)
            p = sign_p(w, l)
            lines.append(f"- {m}: better {w} / worse {l} / tie {t}, " + ("p<0.001" if p < 0.001 else f"p={p:.3f}"))
    lines += extra_table(a.workdir, key, order, final)
    lines += length_table(a.workdir, order, a.budget)
    text = "\n".join(lines)
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, "w", encoding="utf-8").write(text + "\n")


def extra_conv(workdir, key):
    """Separate pass (x1/x2) per conversation: (pid -> {humor, stan}, model -> [null humor turns, humor turns])."""
    ex = read_verdicts(workdir, key, "x")
    conv = defaultdict(dict)   # pid -> field -> mean over judges of the per-conversation turn mean
    nulls = defaultdict(lambda: [0, 0])   # model -> [null humor turns, humor turns]
    for pid, rs in ex.items():
        for f in EXTRA:
            vals = []
            for v, _ in rs.values():
                turns = [t for t in v["tury"] if f in t]
                if f == "humor":
                    nulls[key[pid]["model"]][0] += sum(t["humor"] is None for t in turns)
                    nulls[key[pid]["model"]][1] += len(turns)
                got = [float(t[f]) for t in turns if t[f] is not None]
                if got:
                    vals.append(sum(got) / len(got))
            if vals:
                conv[pid][f] = sum(vals) / len(vals)
    return conv, nulls


def extra_table(workdir, key, order, final):
    """Separate pass (x1/x2): humor (null = no comic opening in that turn) and stan, outside the main and extended scores."""
    if not read_verdicts(workdir, key, "x"):
        return []
    conv, nulls = extra_conv(workdir, key)
    lines = ["", "Separate pass (outside the score): humor in comic scenes, stan in scenes with a character state:", "",
             "| model | humor | n | turns without a comic opening (null) | stan | n |", "|---|---|---|---|---|---|"]
    for m in order:
        h = [conv[p]["humor"] for p in conv if key[p]["model"] == m and "humor" in conv[p]]
        s = [conv[p]["stan"] for p in conv if key[p]["model"] == m and "stan" in conv[p]]
        if h or s:
            nn = nulls[m]
            lines.append(f"| {m} | {fmt(mean(h))} | {len(h)} | {100 * nn[0] / nn[1]:.0f}% | {fmt(mean(s))} | {len(s)} |" if nn[1]
                         else f"| {m} | {fmt(mean(h))} | {len(h)} | — | {fmt(mean(s))} | {len(s)} |")
    for f, other in (("humor", "zabawa"), ("stan", "w_roli")):
        pairs = [(conv[p][f], final[p][other]) for p in conv if f in conv[p] and p in final]
        r = pearson([x for x, _ in pairs], [y for _, y in pairs])
        if pairs:
            lines.append(f"Correlation {f} vs main {other} (conversations, n={len(pairs)}): {fmt(r)}"
                         + (" — above 0.8 the separate field adds little" if r is not None and r > 0.8 else ""))
    return lines


if __name__ == "__main__":
    main()
