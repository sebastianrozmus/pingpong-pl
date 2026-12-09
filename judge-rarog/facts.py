"""Fakty od Raroga dla wariantów B2/B3 sędziego Bielik: fakty karty postaci, fakty z rozmowy (kto, co, komu; ja/ty
rozwiązane na mówiących: rarog.analyze_dialogue, parser spaCy) i proste sprzeczności między turami postaci (ten sam
orzecznik i dopełnienie, różne przeczenie). Wyjście: judge-rarog/out/facts.jsonl (wznawialne).
    python facts.py --pids s16.txt [--all]
"""
import argparse
import glob
import json
import os
import re
import sys
import time

PP = "/mnt/d/dev/pingpong-pl"
sys.path.insert(0, PP)
import formatcheck  # noqa: E402
import scene  # noqa: E402

OUT = f"{PP}/judge-rarog/out/facts.jsonl"
MAX_FACTS = 40


def card_text(c):
    lines = [re.sub(r"^(Archetypy postaci|Wygląd|Świat):\s*", "", l) for l in c["system_prompt"].split("\n")]
    return " ".join(lines)


def compact(f):
    return {"turn": f.get("turn"), "speaker": f.get("speaker"), "summary": f.get("summary"), "kind": f.get("kind"),
            "conf": f.get("confidence")}


def neg_key(f):
    p = (f.get("predicate") or {}).get("lemma")
    s = re.sub(r"\bnie ", "", f.get("summary") or "")
    return (p, s), bool(f.get("negated"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pids", default=f"{PP}/judge-rarog/s16.txt")
    ap.add_argument("--all", action="store_true", help="po liście --pids także pozostałe rozmowy")
    args = ap.parse_args()
    from rarog.dialogue import analyze_dialogue
    chars = {c["id"]: c for c in json.load(open(f"{PP}/data/characters.json", encoding="utf-8"))}
    key = json.load(open(f"{PP}/work15/judge/pp-key.json", encoding="utf-8"))
    rev = {(v["model"], v["char"], v["situation"]): k for k, v in key.items()}
    recs = {}
    for f in glob.glob(f"{PP}/work15/out/*.jsonl"):
        tag = os.path.basename(f)[:-6]
        for l in open(f, encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                recs[rev[(tag, r["char"], r["situation"])]] = (tag, r)
    order = [l.strip() for l in open(args.pids) if l.strip()]
    if args.all:
        order += sorted(p for p in recs if p not in set(order))
    done = set()
    if os.path.exists(OUT):
        done = {json.loads(l)["pid"] for l in open(OUT, encoding="utf-8") if l.strip()}
    cardfacts = {}
    for cid, c in chars.items():
        d = analyze_dialogue([{"speaker": "Karta", "text": card_text(c)}], parser="spacy")
        cardfacts[cid] = [f["summary"] for f in d.facts() if f.get("summary")][:25]
    fo = open(OUT, "a", encoding="utf-8")
    t0 = time.time()
    todo = [p for p in order if p not in done]
    for n, pid in enumerate(todo):
        tag, r = recs[pid]
        c = chars[r["char"]]
        name = c["char_name"]
        turns, pturn = [], []
        tno = 0
        for m in r["messages"]:
            txt = scene.spoken(m["content"])
            if tag.endswith("@gra") and m["role"] == "assistant":
                txt = formatcheck.V27_TAG_RE.sub("", txt, count=1)
            if m["role"] == "assistant":
                tno += 1
            pturn.append(tno if m["role"] == "assistant" else None)
            turns.append({"speaker": name if m["role"] == "assistant" else "Rozmówca", "text": txt or "…",
                          "gender": c["rodzaj"] if m["role"] == "assistant" else None})
        try:
            d = analyze_dialogue(turns, parser="spacy")
            facts = d.facts()
            selff = d.self_facts(name)
        except Exception as e:  # noqa: BLE001
            facts, selff = [], []
            print(pid, "błąd", repr(e)[:100], flush=True)
        out = []
        for f in facts:
            cf = compact(f)
            ti = f.get("turn")
            cf["player_turn"] = pturn[ti] if isinstance(ti, int) and ti < len(pturn) else None
            out.append(cf)
        player = [f for f in out if f["speaker"] == name]
        other = [f for f in out if f["speaker"] != name]
        keep = (player + other)[:MAX_FACTS]
        seen, conflicts = {}, []
        for f in selff:
            k, neg = neg_key(f)
            if k[0] and k in seen and seen[k][1] != neg and seen[k][0] != f.get("turn"):
                conflicts.append({"a": seen[k][2], "b": f.get("summary"), "turns": [seen[k][0], f.get("turn")]})
            seen.setdefault(k, (f.get("turn"), neg, f.get("summary")))
        fo.write(json.dumps({"pid": pid, "card_facts": cardfacts[r["char"]], "facts": keep,
                             "self_facts": [f.get("summary") for f in selff][:25], "conflicts": conflicts},
                            ensure_ascii=False) + "\n")
        fo.flush()
        if n % 25 == 0:
            el = time.time() - t0
            print(f"{n + 1}/{len(todo)} {el / (n + 1):.1f} s/rozm.", flush=True)


if __name__ == "__main__":
    main()
