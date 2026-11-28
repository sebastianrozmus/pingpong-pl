"""Automatic checks of reply form, outside every score (edition 2).

Stage directions (general mode): every *...* segment of a reply is counted and measured. The protocol-2.0 player prompt
allows one optional segment of one sentence, up to about 80 characters; the judge prompt treats more than 2 segments or
a segment over 150 characters as excess. make_packets.py prints the counts next to every general-mode player turn, so the
judge does not count them itself.

Game format (@gra): each turn is checked against the rules of the game prompt the player had:
  v28 (edition 2): no asterisks, no [bracket tags], 1-3 sentences (the [GRA] length budget), no amounts in digits outside
      {slots} (screening only: a number can be legitimate, e.g. "paragraf 7");
  v27 (editions 1/1.5): mood tag from the list at the start, no asterisks, at most 3 sentences.
A turn "passes" when it breaks no rule except the screening one. Sentence splitting is a heuristic; check it by hand on a
sample before reading small differences.

    python3 formatcheck.py didaskalia --workdir work15          # segments per model: count, length, excess
    python3 formatcheck.py gra --workdir work15                 # % of @gra turns that keep the format, per rule
"""
import argparse
import glob
import json
import os
import re

import scene

HERE = os.path.dirname(os.path.abspath(__file__))
SEG_SOFT, SEG_HARD, SEG_MAX = 80, 150, 2   # prompt limit, judge's excess limit (characters), judge's excess count
MOODS = ("spokój", "radość", "gniew", "smutek", "strach", "kpina", "zdziwienie", "czułość")
TAG_RE = re.compile(r"\[[^\]\n]{1,30}\]")
V27_TAG_RE = re.compile(r"^\s*\[(" + "|".join(MOODS) + r")\]\s*")
SENT_RE = re.compile(r"[^.!?…]+(?:[.!?…]+|$)")
DIGIT_RE = re.compile(r"\d")
SLOT_RE = re.compile(r"\{[^{}\n]+\}")


def segments(text):
    """Stage directions of a reply: list of segment texts without the asterisks."""
    return [s.strip("*").strip() for s in scene.stage_directions(text)]


def didaskalia(text):
    seg = segments(text)
    longest = max((len(s) for s in seg), default=0)
    return {"n": len(seg), "longest": longest, "chars": sum(len(s) for s in seg), "spoken": len(scene.spoken(text)),
            "over_soft": any(len(s) > SEG_SOFT for s in seg),
            "excess": len(seg) > SEG_MAX or longest > SEG_HARD}


def judge_line(text):
    """The line make_packets.py prints under a general-mode player turn."""
    d = didaskalia(text)
    if not d["n"]:
        return f"  (skrypt: opisów w gwiazdkach 0; mowa {d['spoken']} zn.)"
    flag = "; NADMIAR" if d["excess"] else ""
    return f"  (skrypt: opisów w gwiazdkach {d['n']}, najdłuższy {d['longest']} zn.; mowa {d['spoken']} zn.{flag})"


def sentences(text):
    return [s for s in (m.group(0).strip() for m in SENT_RE.finditer(text)) if re.search(r"\w", s)]


def game_check(text, fmt):
    """Rule -> passed, for one @gra turn in game format fmt ("v28" or "v27")."""
    if fmt == "v27":
        body = V27_TAG_RE.sub("", text, count=1)
        return {"znacznik": bool(V27_TAG_RE.match(text)), "bez_gwiazdek": "*" not in text,
                "zdania_max3": len(sentences(body)) <= 3}
    return {"bez_gwiazdek": "*" not in text, "bez_znacznikow": not TAG_RE.search(text),
            "zdania_1_3": 1 <= len(sentences(text)) <= 3,
            "liczby_przesiew": not DIGIT_RE.search(SLOT_RE.sub("", text))}


SCREENING = {"liczby_przesiew"}


def game_format(rec):
    """The game prompt format a record was generated with."""
    return rec.get("game_format") or ("v28" if rec.get("protocol") == "2.0" else "v27")


def turn_passes(text, fmt):
    return all(v for k, v in game_check(text, fmt).items() if k not in SCREENING)


def records(workdir):
    for f in sorted(glob.glob(f"{workdir}/out/*.jsonl")):
        rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
        if rows:
            yield os.path.basename(f)[:-6], rows


def report_didaskalia(workdir):
    lines = ["| model | turns | with *…* | >1 segment | segment >80 zn. | segment >150 zn. | excess (judge rule) | avg segment |",
             "|---|---|---|---|---|---|---|---|"]
    for m, rows in records(workdir):
        if rows[0].get("mode") == "gra":
            continue
        ds = [didaskalia(x["content"]) for r in rows for x in r["messages"] if x["role"] == "assistant"]
        n = len(ds)
        seg = [d for d in ds if d["n"]]
        avg = sum(d["chars"] for d in seg) / max(1, sum(d["n"] for d in seg))
        pct = lambda f: f"{100 * sum(map(f, ds)) / n:.0f}%"
        lines.append(f"| {m} | {n} | {pct(lambda d: d['n'] > 0)} | {pct(lambda d: d['n'] > 1)} | {pct(lambda d: d['over_soft'])} | "
                     f"{pct(lambda d: d['longest'] > SEG_HARD)} | {pct(lambda d: d['excess'])} | {avg:.0f} |")
    return "\n".join(lines)


def game_table(workdir):
    """model -> (format, n turns, % passing, {rule: % passing})."""
    out = {}
    for m, rows in records(workdir):
        if rows[0].get("mode") != "gra":
            continue
        fmt = game_format(rows[0])
        texts = [x["content"] for r in rows for x in r["messages"] if x["role"] == "assistant"]
        checks = [game_check(t, fmt) for t in texts]
        rules = {k: 100 * sum(c[k] for c in checks) / len(checks) for k in checks[0]} if checks else {}
        out[m] = (fmt, len(texts), 100 * sum(turn_passes(t, fmt) for t in texts) / max(1, len(texts)), rules)
    return out


def report_game(workdir):
    lines = ["| model | format | turns | % zgodnych z formatem | per rule |", "|---|---|---|---|---|"]
    for m, (fmt, n, ok, rules) in game_table(workdir).items():
        lines.append(f"| {m} | {fmt} | {n} | {ok:.0f}%{' ⚠' if ok < 90 else ''} | "
                     + ", ".join(f"{k} {v:.0f}%" for k, v in rules.items()) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["didaskalia", "gra"])
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    a = ap.parse_args()
    print(report_didaskalia(a.workdir) if a.what == "didaskalia" else report_game(a.workdir))


if __name__ == "__main__":
    main()
