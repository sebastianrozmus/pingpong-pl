"""Judge PingPong-PL packets of one round with a Claude model through the Message Batches API (50% price).
Same prompt (prompts/judge-pl.md) and the same validation as judge_codex.py; packets that fail validation are retried
with plain requests. Resumable: valid verdict files are kept. The prompt comes from work/judge/pool.json (protocol 2.0)
or is prompts/judge-pl.md; rounds x1/x2 (the separate humor/stan pass of protocol 2.0) use the pool's extra prompt.

    PP_ANTHROPIC_KEY_FILE=~/.anthropic-key python3 judge_claude.py --round r2 --model claude-opus-5-5
"""
import argparse
import glob
import json
import os
import re
import time

from judge_codex import expected, expected_fields, parse, pool_prompts

HERE = os.path.dirname(os.path.abspath(__file__))


def client():
    import anthropic
    key = os.environ.get("ANTHROPIC_API_KEY")
    kf = os.environ.get("PP_ANTHROPIC_KEY_FILE")
    if not key and kf:
        key = open(kf, encoding="utf-8").read().strip()
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


def params(model, effort, system, text):
    return {"model": model, "max_tokens": 16000, "system": system, "output_config": {"effort": effort},
            "messages": [{"role": "user", "content": "===== ROZMOWY DO OCENY =====\n\n" + text}]}


def save(out, verdicts, model):
    with open(out, "w", encoding="utf-8") as fh:
        for v in verdicts:
            v["judge"] = model
            fh.write(json.dumps(v, ensure_ascii=False) + "\n")


def main():
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True)
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    a = ap.parse_args()
    main_prompt, extra_prompt = pool_prompts(a.workdir)
    if a.round.startswith("x") and not extra_prompt:
        raise SystemExit(f"{a.round}: this pool has no separate pass (no pool.json with extra_prompt)")
    system = open(extra_prompt if a.round.startswith("x") else main_prompt, encoding="utf-8").read()
    c = client()
    todo = {}
    for p in sorted(glob.glob(f"{a.workdir}/judge/{a.round}/blind-pp-*.txt")):
        out = p.replace("blind-pp-", "verdict-pp-").replace(".txt", ".jsonl")
        text = open(p, encoding="utf-8").read()
        exp = (expected(text), expected_fields(text))
        if os.path.exists(out) and not parse(open(out, encoding="utf-8").read(), *exp)[1]:
            continue
        todo[os.path.basename(p)[:-4]] = (out, text, exp)
    print(f"{a.round}: {len(todo)} packets to judge", flush=True)
    if not todo:
        return
    batch = c.messages.batches.create(requests=[
        Request(custom_id=cid, params=MessageCreateParamsNonStreaming(**params(a.model, a.effort, system, text)))
        for cid, (_, text, _) in todo.items()])
    print("batch", batch.id, flush=True)
    while c.messages.batches.retrieve(batch.id).processing_status != "ended":
        time.sleep(60)
    failed = []
    usage = {"batch": [0, 0], "plain": [0, 0]}   # input, output tokens (batch requests are billed at half price)

    def count(kind, m):
        if m is not None and getattr(m, "usage", None):
            usage[kind][0] += m.usage.input_tokens
            usage[kind][1] += m.usage.output_tokens
    for res in c.messages.batches.results(batch.id):
        out, text, exp = todo[res.custom_id]
        if res.result.type == "succeeded":
            msg = res.result.message
            count("batch", msg)
            verdicts, missing = parse("".join(b.text for b in msg.content if b.type == "text"), *exp)
            if not missing:
                save(out, verdicts, a.model)
                continue
        failed.append(res.custom_id)
    for cid in failed:   # retry with plain requests
        out, text, exp = todo[cid]
        refused = False
        for _ in range(2):
            msg = c.messages.create(**params(a.model, a.effort, system, text))
            count("plain", msg)
            verdicts, missing = parse("".join(b.text for b in msg.content if b.type == "text"), *exp)
            if not missing:
                save(out, verdicts, a.model)
                break
            if msg.stop_reason == "refusal":
                refused = True
                break
        else:
            refused = True
        if refused or missing:
            # one conversation can block the whole packet (API refusal): judge conversations one by one,
            # keep the verdicts that succeed so only the offending conversation lacks this judge
            parts = re.split(r"(?m)^(?==== pp-\d+)", text)
            got = []
            for part in (p for p in parts if p.strip().startswith("=== pp-")):
                pexp = expected(part)
                msg = None
                try:
                    msg = c.messages.create(**params(a.model, a.effort, system, part))
                    count("plain", msg)
                    v, miss = parse("".join(b.text for b in msg.content if b.type == "text"), pexp, expected_fields(part))
                except Exception as e:   # noqa: BLE001
                    v, miss = [], [str(e)]
                if miss:
                    print("FAILED", cid, list(pexp), getattr(msg, "stop_reason", "?"), flush=True)
                got += v
            if got:
                save(out, got, a.model)
            print(f"{cid}: split, {len(got)}/{len(exp)} conversations judged", flush=True)
    print("usage:", json.dumps(usage), flush=True)
    print(f"{a.round}: done, retried {len(failed)}", flush=True)


if __name__ == "__main__":
    main()
