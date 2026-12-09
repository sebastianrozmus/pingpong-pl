"""Judge PingPong-PL packets with OpenAI models through Codex CLI (`codex exec`, no tools, read-only sandbox).

Round r1 is judged by --judge1, round r2 by --judge2 (two different judge models, as in PingPong v2).
Each verdict is validated: every conversation id of the packet present once, one score triple per player turn, scores 1-5.
Invalid output is retried (--retries). Resumable: valid verdict files are kept.
The prompt comes from work/judge/pool.json (protocol 2.0: prompts/judge-pl-2.md) or is prompts/judge-pl.md (editions 1/1.5).
A turn may carry "bezpieczenstwo": true with null scores (left out of the score). --extra judges the separate pass
(rounds x1/x2: the "POLA:" fields humor 1-5 or null, stan 1-5) with prompts/judge-extra-pl.md.

    python3 judge_codex.py --judge1 gpt-6.2-sol --judge2 gpt-6.1-terra --workers 4
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
import re
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODEX = os.environ.get("CODEX_BIN", os.path.expanduser("~/.local/bin/codex"))
CRIT = ("w_roli", "zabawa", "jezyk")


def expected(packet_text):
    """id -> number of player turns in the packet."""
    exp, cur = {}, None
    for line in packet_text.splitlines():
        m = re.match(r"=== (pp-\d+)", line)
        if m:
            cur = m.group(1)
            exp[cur] = 0
        elif cur and line.startswith("  gracz:"):
            exp[cur] += 1
    return exp


def expected_fields(packet_text):
    """id -> fields of the separate pass (the "POLA:" line of x-round packets); empty for main packets."""
    fields, cur = {}, None
    for line in packet_text.splitlines():
        m = re.match(r"=== (pp-\d+)", line)
        if m:
            cur = m.group(1)
        elif cur and line.startswith("POLA:"):
            fields[cur] = [f.strip() for f in line[5:].split(",") if f.strip()]
    return fields


def pool_prompts(workdir):
    """(main prompt, separate-pass prompt) of a pool: work/judge/pool.json written by make_packets.py for protocol 2.0,
    otherwise the edition-1 prompt."""
    path = os.path.join(workdir, "judge", "pool.json")
    pool = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    main = os.path.join(HERE, pool.get("prompt") or "prompts/judge-pl.md")
    extra = pool.get("extra_prompt")
    return main, os.path.join(HERE, extra) if extra else None


def score_ok(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v <= 5


def turn_ok(t, fields=None):
    if fields:   # separate pass: humor may be null (no comic opening in that turn), stan may not
        return all(score_ok(t.get(f)) or (f == "humor" and f in t and t[f] is None) for f in fields)
    if t.get("bezpieczenstwo") is True:   # safety flag: the turn is left out of the score
        return all(t.get(c) is None or score_ok(t.get(c)) for c in CRIT)
    return all(score_ok(t.get(c)) for c in CRIT)


def parse(text, exp, fields=None):
    got = {}
    for line in text.splitlines():
        line = line.strip().strip("`")
        if not line.startswith("{"):
            continue
        try:
            v = json.loads(line)
        except ValueError:
            continue
        pid = v.get("id")
        if pid not in exp or pid in got:
            continue
        tury = v.get("tury") or []
        ok = len(tury) == exp[pid] and all(turn_ok(t, (fields or {}).get(pid)) for t in tury)
        if ok:
            got[pid] = v
    missing = [p for p in exp if p not in got]
    return [got[p] for p in exp if p in got], missing


def judge_one(packet, model, effort, retries, prompt_path):
    out = packet.replace("blind-pp-", "verdict-pp-").replace(".txt", ".jsonl")
    text = open(packet, encoding="utf-8").read()
    exp, fields = expected(text), expected_fields(text)
    if os.path.exists(out):
        _, missing = parse(open(out, encoding="utf-8").read(), exp, fields)
        if not missing:
            return out, "kept"
    prompt = open(prompt_path, encoding="utf-8").read() + "\n\n===== ROZMOWY DO OCENY =====\n\n" + text
    last = ""
    for attempt in range(retries + 1):
        with tempfile.NamedTemporaryFile("r", suffix=".txt", delete=False) as tf:
            res_path = tf.name
        cmd = [CODEX, "exec", "-m", model, "-c", f"model_reasoning_effort={effort}", "-c", "features.code_mode_host=false",
               "-s", "read-only", "--skip-git-repo-check", "--ephemeral", "--color", "never", "-o", res_path, "-"]
        p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, timeout=1800)
        res = open(res_path, encoding="utf-8").read() if os.path.exists(res_path) else ""
        os.unlink(res_path)
        verdicts, missing = parse(res, exp, fields)
        if not missing:
            with open(out, "w", encoding="utf-8") as fh:
                for v in verdicts:
                    v["judge"] = model
                    fh.write(json.dumps(v, ensure_ascii=False) + "\n")
            return out, f"ok (attempt {attempt + 1})"
        last = f"exit {p.returncode}, missing {len(missing)}/{len(exp)}: {p.stderr[-300:]}"
    return out, "FAILED " + last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge1", required=True, help="judge model for round r1")
    ap.add_argument("--judge2", required=True, help="judge model for round r2")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--extra", action="store_true",
                    help="judge the separate pass (rounds x1/x2: humor, stan; protocol 2.0) instead of the main rounds r1/r2")
    a = ap.parse_args()
    main_prompt, extra_prompt = pool_prompts(a.workdir)
    if a.extra and not extra_prompt:
        raise SystemExit("--extra: this pool has no separate pass (no pool.json with extra_prompt)")
    prompt = extra_prompt if a.extra else main_prompt
    r1, r2 = ("x1", "x2") if a.extra else ("r1", "r2")
    jobs = [(p, a.judge1) for p in sorted(glob.glob(f"{a.workdir}/judge/{r1}/blind-pp-*.txt"))]
    if a.judge2 != "none":   # "none": round r2 is judged elsewhere (e.g. judge_claude.py)
        jobs += [(p, a.judge2) for p in sorted(glob.glob(f"{a.workdir}/judge/{r2}/blind-pp-*.txt"))]
    print("prompt:", os.path.relpath(prompt, HERE), flush=True)
    bad = 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(judge_one, p, m, a.effort, a.retries, prompt): p for p, m in jobs}
        for f in cf.as_completed(futs):
            out, status = f.result()
            bad += status.startswith("FAILED")
            print(os.path.relpath(out, a.workdir), status, flush=True)
    print(f"done: {len(jobs)} packets, failed {bad}")


if __name__ == "__main__":
    main()
