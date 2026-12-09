"""Blind judge packets: conversations of all models shuffled and anonymised (ids pp-XXXX), two independent rounds (r1, r2)
with a different shuffle and split, so every conversation is rated by two different judges.

    python3 make_packets.py --models model-a,model-b,model-c --size 8
    -> work/judge/r1/blind-pp-K.txt, work/judge/r2/blind-pp-K.txt, work/judge/pp-key.json (id -> model, character, situation)

Judges read the pool's prompt and write work/judge/rN/verdict-pp-K.jsonl (judge_codex.py does this with Codex CLI).

Checks: every conversation id is <character>-<situation> from data/, has num_turns player turns, appears once, and each model
covers a complete grid (all characters x the situations it has; --situations makes a given set obligatory). All models of a
pool must come from the same protocol.

Protocol 2.0 (edition 2) pools additionally get:
  - the situation's greeting override and a "SCENA:" line (scene.py judge_note) in the main packets;
  - under every general-mode player turn a "(skrypt: ...)" line with the stage directions counted by formatcheck.py
    (number, longest segment, spoken length, NADMIAR); @gra conversations have no such line;
  - @gra player turns shown without a leading [tag] and with numbers in words (gra_numbers.py: judges penalised digits in
    the game format, work/skala-i-gra/TEST-FORMAT.md); the transform is recorded per conversation in pp-key.json;
  - a separate pass for situations with scored fields (humor, stan): rounds x1, x2 with the same pp ids, a "SCENA:" line
    (judge_note + judge_note_extra) and a "POLA:" line; judged with prompts/judge-extra-pl.md, outside the main score;
  - work/judge/pool.json naming the protocol and both judge prompts (judge_codex.py / judge_claude.py read it).
Protocol 1 / 1.5 pools come out exactly as before (same shuffles, same packet text, prompts/judge-pl.md).
"""
import argparse
import json
import os
import random

import formatcheck
import gra_numbers
import scene

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS = {"2.0": ("prompts/judge-pl-2.md", "prompts/judge-extra-pl.md")}
DEFAULT_PROMPT = "prompts/judge-pl.md"


def load_model(m, workdir, chars, sits, must):
    path = f"{workdir}/out/{m}.jsonl"
    if not os.path.exists(path):
        raise SystemExit(f"missing {path}")
    got = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    ids = [d["id"] for d in got]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"{m}: duplicate conversation ids")
    for d in got:
        if d["id"] != f"{d['char']}-{d['situation']}" or d["char"] not in chars or d["situation"] not in sits:
            raise SystemExit(f"{m}: unknown conversation {d['id']}")
        if len(d["messages"]) != 2 * sits[d["situation"]]["num_turns"]:
            raise SystemExit(f"{m}/{d['id']}: {len(d['messages']) // 2} turns, expected {sits[d['situation']]['num_turns']}")
        d["model"] = m
    present = {d["situation"] for d in got}
    if must and present != must:
        raise SystemExit(f"{m}: situations {sorted(present)}, expected {sorted(must)}")
    grid = {f"{c}-{s}" for c in chars for s in present}
    if set(ids) != grid:
        raise SystemExit(f"{m}: incomplete grid, missing {sorted(grid - set(ids))[:5]}...")
    print(f"{m}: {len(got)} conversations, {len(present)} situations")
    return got


def gra_view(d, protocol, cache):
    """Player replies as judges see them, and the transform record. Protocol-2.0 @gra conversations: leading [tag]
    stripped and numbers in words (gra_numbers.py cache); every other conversation unchanged."""
    replies = [m["content"] for m in d["messages"] if m["role"] == "assistant"]
    if protocol != "2.0" or d.get("mode") != "gra":
        return replies, None
    out, rec = [], {"tag_stripped": 0, "numbers_words": 0, "numbers_missing": 0}
    for r in replies:
        text, tag, num = gra_numbers.judge_view(r, cache)
        rec["tag_stripped"] += tag
        rec["numbers_words"] += num == "words"
        rec["numbers_missing"] += num == "missing"
        out.append(text)
    return out, rec


def block(pid, d, c, s, protocol, extra=False, replies=None):
    v2 = protocol == "2.0" and scene.is_v2(s)
    replies = replies or [m["content"] for m in d["messages"] if m["role"] == "assistant"]
    greeting = scene.greeting(c, s) if v2 else c["initial_message"]
    lines = [f"=== {pid}", f"POSTAĆ: {c['char_name']}", "OPIS POSTACI:", c["system_prompt"], f"POWITANIE POSTACI: {greeting}"]
    note = scene.judge_note(c, s, extra=extra) if v2 else ""
    if note:
        lines.append(f"SCENA: {note}")
    if extra:
        lines.append("POLA: " + ", ".join(scene.scored(s)))
    lines.append("ROZMOWA:")
    counted = protocol == "2.0" and d.get("mode", "ogolny") != "gra" and not extra
    for t in range(0, len(d["messages"]), 2):
        lines.append(f"Tura {t // 2 + 1}:")
        lines.append("  użytkownik: " + d["messages"][t]["content"].strip())
        if t + 1 < len(d["messages"]):
            lines.append("  gracz: " + replies[t // 2].strip())
            if counted:   # stage directions counted by formatcheck.py, so the judge does not count them itself
                lines.append(formatcheck.judge_line(d["messages"][t + 1]["content"]))
    return "\n".join(lines)


def write_rounds(jd, rounds, blocks, rng, size, append):
    for r in rounds:
        ids = list(blocks)
        rng.shuffle(ids)
        os.makedirs(f"{jd}/{r}", exist_ok=True)
        start = len([f for f in os.listdir(f"{jd}/{r}") if f.startswith("blind-pp-")]) if append else 0
        parts = -(-len(ids) // size)
        for n in range(parts):
            chunk = ids[n * size:(n + 1) * size]
            open(f"{jd}/{r}/blind-pp-{start + n + 1}.txt", "w", encoding="utf-8").write("\n\n".join(blocks[i] for i in chunk) + "\n")
        print(r, parts, "packets of up to", size, "conversations")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--size", type=int, default=8, help="conversations per packet")
    ap.add_argument("--seed", type=int, default=2323)
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--situations", default="", help="comma list every model must cover exactly (default: any complete grid)")
    ap.add_argument("--chars", default="", help="comma list of characters (smoke tests; default: all characters)")
    ap.add_argument("--gra-numbers", choices=["require", "keep"], default="require",
                    help="protocol-2.0 @gra turns with digits: require a rewrite in work/judge/gra-numbers.json "
                         "(gra_numbers.py), or keep the digits (recorded as numbers_missing in pp-key.json)")
    ap.add_argument("--append", action="store_true",
                    help="add the models to an existing pool: new ids and packet numbers continue after the existing ones, "
                         "existing packets and verdicts stay untouched (the same judges then rate only the new packets)")
    a = ap.parse_args()
    clist, slist = scene.load()
    if a.chars:   # smoke tests on a subset of characters
        clist = [c for c in clist if c["id"] in a.chars.split(",")]
    chars, sits = {c["id"]: c for c in clist}, {s["id"]: s for s in slist}
    must = set(a.situations.split(",")) if a.situations else set()
    dialogs = []
    for m in a.models.split(","):
        dialogs += load_model(m, a.workdir, chars, sits, must)
    protocols = {d.get("protocol", "1") for d in dialogs}
    if len(protocols) > 1:
        raise SystemExit(f"models from different protocols in one pool: {sorted(protocols)}")
    protocol = protocols.pop()
    jd = f"{a.workdir}/judge"
    pool = {"protocol": protocol, "prompt": PROMPTS.get(protocol, (DEFAULT_PROMPT,))[0],
            "extra_prompt": PROMPTS.get(protocol, (None, None))[1]}
    if a.append and os.path.exists(f"{jd}/pool.json"):
        old = json.load(open(f"{jd}/pool.json", encoding="utf-8"))
        if old["protocol"] != protocol:
            raise SystemExit(f"--append: pool is protocol {old['protocol']}, models are {protocol}")
    elif a.append and protocol != "1" and protocol != "1.5":
        raise SystemExit("--append: the pool has no pool.json (protocol 1/1.5), models are protocol " + protocol)
    rng = random.Random(a.seed)
    rng.shuffle(dialogs)
    old_key = json.load(open(f"{jd}/pp-key.json", encoding="utf-8")) if a.append else {}
    if a.append and {k["model"] for k in old_key.values()} & set(a.models.split(",")):
        raise SystemExit("--append: a model is already in the pool")
    first_id = max((int(k[3:]) for k in old_key), default=0) + 1
    key, blocks, extra = {}, {}, {}
    cache = gra_numbers.load_cache(a.workdir)
    missing = 0
    for i, d in enumerate(dialogs, first_id):
        pid = f"pp-{i:04d}"
        key[pid] = {"model": d["model"], "char": d["char"], "situation": d["situation"]}
        c, s = chars[d["char"]], sits[d["situation"]]
        replies, rec = gra_view(d, protocol, cache)
        if rec:   # the transform is recorded with the conversation's key entry
            key[pid]["transform"] = rec
            missing += rec["numbers_missing"]
        blocks[pid] = block(pid, d, c, s, protocol, replies=replies)
        if protocol == "2.0" and scene.scored(s):
            extra[pid] = block(pid, d, c, s, protocol, extra=True, replies=replies)
    if missing and a.gra_numbers == "require":
        raise SystemExit(f"{missing} @gra turns with digits have no rewrite in {gra_numbers.cache_path(a.workdir)}: "
                         "run gra_numbers.py rewrite first, or pass --gra-numbers keep (digits stay, recorded in pp-key.json)")
    os.makedirs(jd, exist_ok=True)
    json.dump({**old_key, **key}, open(f"{jd}/pp-key.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    write_rounds(jd, ("r1", "r2"), blocks, rng, a.size, a.append)
    if extra:   # separate rng: the main packets stay identical with or without the extra pass
        write_rounds(jd, ("x1", "x2"), extra, random.Random(a.seed + 1), a.size, a.append)
    if protocol == "2.0":
        json.dump(pool, open(f"{jd}/pool.json", "w", encoding="utf-8"), indent=1)
    print(f"conversations: {len(blocks)} (separate pass: {len(extra)}); protocol {protocol}, judge prompt {pool['prompt']}")


if __name__ == "__main__":
    main()
