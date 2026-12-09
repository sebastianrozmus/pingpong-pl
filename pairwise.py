"""Pairwise comparison pass for the top of the ranking (edition 2; an addition to the 1-5 scores, not a replacement).

Whole conversations, same character x situation, both orders (A/B swapped), two judges from different families, ties
allowed. Output: win rates, Bradley-Terry strengths with a bootstrap interval, position bias, order consistency, per judge,
and how often the longer conversation (spoken part) won.

    python3 pairwise.py plan --workdir work2 --top 6            # pairs and cost estimate (no API calls)
    python3 pairwise.py plan --workdir work2 --top 8
    python3 pairwise.py packets --workdir work2 --top 6          # work2/judge/pairs/{q1,q2}/blind-pair-K.txt + pairs-key.json
    python3 pairwise.py judge --workdir work2 --round q1 --backend codex --model gpt-6.2-sol     # PAID / credits
    python3 pairwise.py judge --workdir work2 --round q2 --backend claude --model claude-opus-5-5 --yes
    python3 pairwise.py score --workdir work2

The top N comes from the main ranking (general mode, edition-1 situations, mean of the 1-5 scores) unless --models is given.
"""
import argparse
import glob
import json
import os
import random
import re
import statistics
import subprocess
import tempfile
import time
from collections import defaultdict
from itertools import combinations

import formatcheck
import gra_numbers
import scene

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPT = os.path.join(HERE, "prompts", "judge-pairs-pl.md")
CRIT = ("w_roli", "zabawa", "jezyk")
JUDGES = [("q1", "gpt-6.2-sol", None), ("q2", "claude-opus-5-5", (2.0, 10.0)),   # $ per 1M (in, out); Opus on Batches = 50%
          ("q3", "gemini-3.8-flash", None)]   # Gemini: free tier only (judge_gemini.py), no paid path
VERDICT_TOKENS, JUDGE_THINK = 45, 2.0   # one JSONL line per comparison; reasoning per verdict token (assumption)


def main_ranking(workdir):
    """Mean final score per general-mode model on edition-1 situations, from the 1-5 verdicts of the pool."""
    key = json.load(open(f"{workdir}/judge/pp-key.json", encoding="utf-8"))
    new = {s["id"] for s in scene.load()[1] if scene.is_v2(s)}
    per = defaultdict(list)
    for f in glob.glob(f"{workdir}/judge/r*/verdict-pp-*.jsonl"):
        for l in open(f, encoding="utf-8"):
            if l.strip():
                v = json.loads(l)
                k = key.get(v.get("id"))
                if not k or k["situation"] in new or "@gra" in k["model"] or "~" in k["model"]:
                    continue
                t = [x for x in v.get("tury", []) if all(x.get(c) is not None for c in CRIT)]
                if t:
                    per[k["model"]].append(sum(sum(x[c] for c in CRIT) / 3 for x in t) / len(t))
    return sorted(per, key=lambda m: -statistics.mean(per[m]))


def conversations(workdir, models, situations):
    out = {}
    for m in models:
        for l in open(f"{workdir}/out/{m}.jsonl", encoding="utf-8"):
            if l.strip():
                d = json.loads(l)
                if d["situation"] in situations:
                    out[(m, d["char"], d["situation"])] = d
    return out


def comparisons(models, cells, seed):
    """(id, model A, model B, char, situation) for every pair, cell and both orders, shuffled."""
    rows = []
    for a, b in combinations(models, 2):
        for c, s in cells:
            rows += [(a, b, c, s), (b, a, c, s)]
    random.Random(seed).shuffle(rows)
    return [(f"pair-{i:06d}", *r) for i, r in enumerate(rows, 1)]


GRA_CACHE = {}


def render_conv(d, label):
    lines = [f"ROZMOWA {label}:"]
    msgs = d["messages"]
    gra = d.get("mode") == "gra" and d.get("protocol") == "2.0"
    for t in range(0, len(msgs), 2):
        lines.append(f"Tura {t // 2 + 1}:")
        lines.append("  użytkownik: " + msgs[t]["content"].strip())
        if t + 1 < len(msgs):   # @gra turns as in make_packets.py: no tag, numbers in words when rewritten
            reply = gra_numbers.judge_view(msgs[t + 1]["content"], GRA_CACHE)[0] if gra else msgs[t + 1]["content"]
            lines.append("  gracz: " + reply.strip())
            if d.get("mode", "ogolny") != "gra" and d.get("protocol") == "2.0":
                lines.append(formatcheck.judge_line(msgs[t + 1]["content"]))
    return "\n".join(lines)


def block(pid, da, db, c, s):
    v2 = da.get("protocol") == "2.0" and scene.is_v2(s)
    lines = [f"=== {pid}", f"POSTAĆ: {c['char_name']}", "OPIS POSTACI:", c["system_prompt"],
             f"POWITANIE POSTACI: {scene.greeting(c, s) if v2 else c['initial_message']}"]
    if v2 and scene.judge_note(c, s):
        lines.append("SCENA: " + scene.judge_note(c, s))
    return "\n".join(lines + [render_conv(da, "A"), render_conv(db, "B")])


def setup(a):
    GRA_CACHE.update(gra_numbers.load_cache(a.workdir))
    chars, sits = scene.load()
    C, S = {c["id"]: c for c in chars}, {s["id"]: s for s in sits}
    situations = a.situations.split(",") if a.situations else [s["id"] for s in sits if not scene.is_v2(s)]
    models = a.models.split(",") if a.models else main_ranking(a.workdir)[:a.top]
    cells = [(c["id"], s) for c in chars for s in situations if not a.chars or c["id"] in a.chars.split(",")]
    if a.cells and a.cells < len(cells):   # a random subset of cells, the same for every pair
        cells = sorted(random.Random(a.seed).sample(cells, a.cells))
    return C, S, models, cells


def plan(a):
    C, S, models, cells = setup(a)
    conv = conversations(a.workdir, models, {s for _, s in cells})
    rows = comparisons(models, cells, a.seed)
    prompt = len(open(PROMPT, encoding="utf-8").read())
    lens = [len(block(pid, conv[(ma, c, s)], conv[(mb, c, s)], C[c], S[s])) for pid, ma, mb, c, s in rows[:400]]
    per_cmp_in = (statistics.mean(lens) + prompt / a.size) / a.cpt
    per_cmp_out = VERDICT_TOKENS * (1 + JUDGE_THINK)
    print(f"Pairwise pass: {len(models)} variants -> {len(models) * (len(models) - 1) // 2} pairs x {len(cells)} cells x 2 orders "
          f"= {len(rows)} comparisons per judge, {len(rows) * len(JUDGES)} verdicts in all.")
    print("Variants:", ", ".join(models))
    print(f"Per comparison ~{per_cmp_in:.0f} input tokens ({a.cpt} chars/token, prompt shared by {a.size} per packet), "
          f"~{per_cmp_out:.0f} output tokens with reasoning (assumption).\n")
    print("| judge | comparisons | input Mtok | output Mtok | cost |\n|---|---|---|---|---|")
    total = 0.0
    for rnd, model, price in JUDGES:
        i, o = per_cmp_in * len(rows), per_cmp_out * len(rows)
        if price:
            c = (i * price[0] + o * price[1]) / 1e6
            total += c
            how = f"${c:.2f} (Batches, half of $4/$20)"
        else:
            how = "free tier (judge_gemini.py)" if model.startswith("gemini") else "credits (Codex CLI)"
        print(f"| {model} ({rnd}) | {len(rows)} | {i / 1e6:.2f} | {o / 1e6:.2f} | {how} |")
    print(f"\nKnown API cost: ${total:.2f}. --cells N uses a random subset of character x situation cells (cost scales linearly).")


def packets(a):
    C, S, models, cells = setup(a)
    conv = conversations(a.workdir, models, {s for _, s in cells})
    rows = comparisons(models, cells, a.seed)
    jd = f"{a.workdir}/judge/pairs"
    os.makedirs(jd, exist_ok=True)
    json.dump({pid: {"A": ma, "B": mb, "char": c, "situation": s} for pid, ma, mb, c, s in rows},
              open(f"{jd}/pairs-key.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    blocks = {pid: block(pid, conv[(ma, c, s)], conv[(mb, c, s)], C[c], S[s]) for pid, ma, mb, c, s in rows}
    for k, (rnd, _, _) in enumerate(JUDGES):
        ids = list(blocks)
        random.Random(a.seed + 1 + k).shuffle(ids)
        os.makedirs(f"{jd}/{rnd}", exist_ok=True)
        for n in range(0, len(ids), a.size):
            open(f"{jd}/{rnd}/blind-pair-{n // a.size + 1}.txt", "w", encoding="utf-8").write(
                "\n\n".join(blocks[i] for i in ids[n:n + a.size]) + "\n")
    print(f"{len(rows)} comparisons, packets of {a.size} in {jd}/{','.join(r for r, _, _ in JUDGES)}; variants: {', '.join(models)}")


def parse(text, ids):
    got = {}
    for line in text.splitlines():
        line = line.strip().strip("`")
        if line.startswith("{"):
            try:
                v = json.loads(line)
            except ValueError:
                continue
            if v.get("id") in ids and v.get("lepsza") in ("A", "B", "remis") and v["id"] not in got:
                got[v["id"]] = v
    return got


def judge(a):
    files = sorted(glob.glob(f"{a.workdir}/judge/pairs/{a.round}/blind-pair-*.txt"), key=lambda p: int(re.findall(r"\d+", p)[-1]))
    system = open(a.prompt or PROMPT, encoding="utf-8").read()   # TEST29: --prompt prompts/judge-pairs-gra-pl.md
    todo = []
    for p in files:
        out = p.replace("blind-pair-", "verdict-pair-").replace(".txt", ".jsonl")
        text = open(p, encoding="utf-8").read()
        ids = re.findall(r"^=== (pair-\d+)", text, re.M)
        if os.path.exists(out) and len(parse(open(out, encoding="utf-8").read(), set(ids))) == len(ids):
            continue
        todo.append((p, out, text, ids))
    if a.backend == "gemini":   # one call per comparison, resumable log, free tier only
        import judge_gemini
        if a.model == "gpt-6.2-sol":
            a.model = "gemini-3.8-flash"
        a.prompt = a.prompt or PROMPT
        raise SystemExit(judge_gemini.run(a))
    print(f"{a.round}: {len(todo)} packets to judge with {a.model} ({a.backend})", flush=True)
    if not todo:
        return
    save = lambda out, got, ids: open(out, "w", encoding="utf-8").write(
        "".join(json.dumps({**got[i], "judge": a.model}, ensure_ascii=False) + "\n" for i in ids if i in got))
    if a.backend == "codex":
        codex = os.environ.get("CODEX_BIN", os.path.expanduser("~/.local/bin/codex"))
        for p, out, text, ids in todo:
            for _ in range(a.retries + 1):
                with tempfile.NamedTemporaryFile("r", suffix=".txt", delete=False) as tf:
                    res_path = tf.name
                subprocess.run([codex, "exec", "-m", a.model, "-c", f"model_reasoning_effort={a.effort}", "-c", "features.code_mode_host=false",
                                "-s", "read-only", "--skip-git-repo-check", "--ephemeral", "--color", "never", "-o", res_path, "-"],
                               input=system + "\n\n===== PORÓWNANIA =====\n\n" + text, text=True, capture_output=True, timeout=1800)
                got = parse(open(res_path, encoding="utf-8").read() if os.path.exists(res_path) else "", set(ids))
                os.unlink(res_path)
                if len(got) == len(ids):
                    break
            save(out, got, ids)
            print(os.path.basename(out), f"{len(got)}/{len(ids)}", flush=True)
        return
    if not a.yes:
        raise SystemExit("--backend claude spends money: add --yes")
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    kf = os.environ.get("PP_ANTHROPIC_KEY_FILE")
    client = anthropic.Anthropic(api_key=open(kf, encoding="utf-8").read().strip()) if kf else anthropic.Anthropic()
    params = lambda text: {"model": a.model, "max_tokens": 16000, "system": system, "output_config": {"effort": a.effort},
                           "messages": [{"role": "user", "content": "===== PORÓWNANIA =====\n\n" + text}]}
    batch = client.messages.batches.create(requests=[Request(custom_id=f"p{k}", params=MessageCreateParamsNonStreaming(**params(t)))
                                                     for k, (_, _, t, _) in enumerate(todo)])
    print("batch", batch.id, flush=True)
    while client.messages.batches.retrieve(batch.id).processing_status != "ended":
        time.sleep(60)
    for res in client.messages.batches.results(batch.id):
        p, out, text, ids = todo[int(res.custom_id[1:])]
        if res.result.type == "succeeded":
            got = parse("".join(b.text for b in res.result.message.content if b.type == "text"), set(ids))
            save(out, got, ids)
            print(os.path.basename(out), f"{len(got)}/{len(ids)}", flush=True)


def bradley_terry(wins, models, iters=200):
    """wins[(i, j)] = wins of i over j (ties count half). MM algorithm; strengths normalised to mean 1."""
    p = {m: 1.0 for m in models}
    for _ in range(iters):
        new = {}
        for i in models:
            w = sum(wins.get((i, j), 0) for j in models if j != i)
            den = sum((wins.get((i, j), 0) + wins.get((j, i), 0)) / (p[i] + p[j]) for j in models if j != i)
            new[i] = w / den if den else p[i]
        s = sum(new.values()) / len(new)
        p = {m: v / s for m, v in new.items()}
    return p


def score(a):
    jd = f"{a.workdir}/judge/pairs"
    key = json.load(open(f"{jd}/pairs-key.json", encoding="utf-8"))
    conv = {}
    verdicts = []   # (pid, judge round, winner model or None for tie)
    for f in glob.glob(f"{jd}/q*/verdict-pair-*.jsonl"):
        rnd = os.path.basename(os.path.dirname(f))
        for l in open(f, encoding="utf-8"):
            if l.strip():
                v = json.loads(l)
                k = key.get(v["id"])
                if k:
                    verdicts.append((v["id"], rnd, None if v["lepsza"] == "remis" else k[v["lepsza"]], v["lepsza"]))
    if not verdicts:
        raise SystemExit("no pairwise verdicts")
    models = sorted({k[x] for k in key.values() for x in ("A", "B")})
    outs = conversations(a.workdir, models, {k["situation"] for k in key.values()})
    spoken = {mk: sum(len(scene.spoken(m["content"])) for m in d["messages"] if m["role"] == "assistant") for mk, d in outs.items()}

    def wins_of(vs):
        w = defaultdict(float)
        for pid, _, win, _ in vs:
            k = key[pid]
            if win is None:
                w[(k["A"], k["B"])] += 0.5
                w[(k["B"], k["A"])] += 0.5
            else:
                w[(win, k["B"] if win == k["A"] else k["A"])] += 1
        return w

    bt = bradley_terry(wins_of(verdicts), models)
    rng = random.Random(5)
    boot = defaultdict(list)
    for _ in range(300):
        sample = [rng.choice(verdicts) for _ in verdicts]
        for m, v in bradley_terry(wins_of(sample), models, iters=100).items():
            boot[m].append(v)
    print("| model | Bradley-Terry | 95% CI | win rate (ties ½) | " + " | ".join(f"win rate {r}" for r, _, _ in JUDGES) + " |")
    print("|---|---|---|---|" + "---|" * len(JUDGES))
    for m in sorted(models, key=lambda x: -bt[x]):
        def rate(vs):
            got = [(1.0 if win == m else 0.5 if win is None else 0.0) for pid, _, win, _ in vs if m in (key[pid]["A"], key[pid]["B"])]
            return f"{100 * statistics.mean(got):.0f}%" if got else "—"
        b = sorted(boot[m])
        print(f"| {m} | {bt[m]:.2f} | {b[7]:.2f}–{b[-8]:.2f} | {rate(verdicts)} | "
              + " | ".join(rate([v for v in verdicts if v[1] == r]) for r, _, _ in JUDGES) + " |")
    pos = [lab for *_, lab in verdicts if lab != "remis"]
    print(f"\nPosition bias: A wins {100 * pos.count('A') / max(1, len(pos)):.0f}% of decided verdicts (50% = none).")
    by_cmp = defaultdict(dict)   # (pair cell, judge) -> order -> winner
    for pid, rnd, win, _ in verdicts:
        k = key[pid]
        by_cmp[(tuple(sorted((k["A"], k["B"]))), k["char"], k["situation"], rnd)][k["A"]] = win
    both = [v for v in by_cmp.values() if len(v) == 2]
    same = sum(len(set(v.values())) == 1 for v in both)
    print(f"Order consistency: the same verdict in both orders in {100 * same / max(1, len(both)):.0f}% of {len(both)} comparisons.")
    longer = [(win == (key[pid]["A"] if spoken[(key[pid]["A"], key[pid]["char"], key[pid]["situation"])] >
                       spoken[(key[pid]["B"], key[pid]["char"], key[pid]["situation"])] else key[pid]["B"]))
              for pid, _, win, _ in verdicts if win is not None]
    print(f"The conversation with more spoken text won {100 * sum(longer) / max(1, len(longer)):.0f}% of decided verdicts (50% = no length bias).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["plan", "packets", "judge", "score"])
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--top", type=int, default=6, help="number of variants from the main ranking (6-8)")
    ap.add_argument("--models", default="", help="explicit comma list of variants instead of --top")
    ap.add_argument("--situations", default="", help="default: the edition-1 situations")
    ap.add_argument("--chars", default="", help="comma list of characters (smoke tests; default: all)")
    ap.add_argument("--cells", type=int, default=0, help="random subset of character x situation cells (0 = all)")
    ap.add_argument("--size", type=int, default=4, help="comparisons per packet")
    ap.add_argument("--cpt", type=float, default=3.0, help="characters per token (assumption)")
    ap.add_argument("--seed", type=int, default=31)
    ap.add_argument("--round", default="q1")
    ap.add_argument("--backend", choices=["codex", "claude", "gemini"], default="codex")
    ap.add_argument("--model", default="gpt-6.2-sol")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--fallback", default="", help="gemini: explicit fallback model (opt-in)")
    ap.add_argument("--limit", type=int, default=0, help="gemini: at most N comparisons in this run")
    ap.add_argument("--prompt", default="", help="rubric for every backend (default prompts/judge-pairs-pl.md; TEST29: prompts/judge-pairs-gra-pl.md)")
    a = ap.parse_args()
    {"plan": plan, "packets": packets, "judge": judge, "score": score}[a.action](a)


if __name__ == "__main__":
    main()
