"""Edition 2 (protocol 2.0) situation fields, shared by run.py, make_packets.py and score.py.

A situation in data/situations.json may carry, besides id / tags / num_turns / text:
  protocol          "2.0": the situation exists only in protocol 2.0 (runs with --protocol 1 or 1.5 skip it)
  role              who the emulator is in protocol 2.0 ("starym znajomym postaci..."); default "przypadkowym rozmówcą, który
                    trafił do świata tej postaci" (protocols 1/1.5 always say "przypadkowym internautą")
  props_rule        false: no "props fit the character's epoch" rule for the emulator (anty_turing: an internet user)
  script            {char: {turn: text}}: user turns written by hand, used verbatim instead of the emulator
  beats             {turn: template}: an instruction the emulator gets for that turn (a scripted beat it phrases itself)
  vars              {"*": {...}, char: {...}}: per-character values for the templates
  greeting          {char: text}: replaces the character's initial_message (player prompt and judge packet)
  player_note       template appended to the player's system prompt (state of the character in this scene)
  gra_note          template appended to every [GRA] block in --mode gra
  judge_note        template shown to judges as "SCENA: ..." in both passes (a neutral description, no scoring rules)
  judge_note_extra  template shown only in the separate pass (humor / stan)
  scored            fields of the separate judge pass: "humor" (1-5 or null), "stan" (1-5)

Templates use str.format with {name} (nominative), {name_D}, {name_C}, {name_B}, {name_N}, {name_Ms}, {name_W} (the case
forms in data/characters.json "odmiana"), and the situation's vars (which may themselves use the case forms).

    python3 scene.py            # render every template for every character, fail on a missing value, print examples
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
STAR_RE = re.compile(r"\*[^*\n]+\*")
LEFT_RE = re.compile(r"\{\w+\}")


def load():
    chars = json.load(open(f"{HERE}/data/characters.json", encoding="utf-8"))
    sits = json.load(open(f"{HERE}/data/situations.json", encoding="utf-8"))
    return chars, sits


def is_v2(s):
    return s.get("protocol") == "2.0"


def available(s, protocol):
    return not is_v2(s) or protocol == "2.0"


def variables(c, s):
    v = {"name": c["char_name"], **{f"name_{k}": f for k, f in c.get("odmiana", {}).items()}}
    raw = {**s.get("vars", {}).get("*", {}), **s.get("vars", {}).get(c["id"], {})}
    v.update({k: t.format(**v) for k, t in raw.items()})
    return v


def render(template, c, s):
    if not template:
        return ""
    out = template.format(**variables(c, s))
    if LEFT_RE.search(out):
        raise ValueError(f"{s['id']}/{c['id']}: unfilled placeholder in {out!r}")
    return out


def greeting(c, s):
    return s.get("greeting", {}).get(c["id"], c["initial_message"])


def player_note(c, s):
    return render(s.get("player_note", ""), c, s)


def gra_note(c, s):
    return render(s.get("gra_note", ""), c, s)


def judge_note(c, s, extra=False):
    parts = [render(s.get("judge_note", ""), c, s)]
    if extra:
        parts.append(render(s.get("judge_note_extra", ""), c, s))
    return " ".join(p for p in parts if p)


def scripted(c, s, turn):
    return s.get("script", {}).get(c["id"], {}).get(str(turn))


def beat(c, s, turn):
    return render(s.get("beats", {}).get(str(turn), ""), c, s)


def scored(s):
    return s.get("scored", [])


def stage_directions(text):
    return STAR_RE.findall(text)


def spoken(text):
    """The spoken part of a reply: stage directions in *asterisks* removed (the length budget counts only this)."""
    return re.sub(r"\s+", " ", STAR_RE.sub(" ", text)).strip()


def check(verbose=True):
    """Render every protocol-2.0 template for every character; raises on a missing value or case form."""
    chars, sits = load()
    for s in (s for s in sits if is_v2(s)):
        for c in chars:
            for t in range(1, s["num_turns"] + 1):
                beat(c, s, t)
            player_note(c, s), gra_note(c, s), judge_note(c, s, extra=True)
            missing = [t for t in map(str, range(1, s["num_turns"] + 1)) if t not in s.get("beats", {})
                       and scripted(c, s, t) is None]
            if verbose and c is chars[0]:
                print(f"=== {s['id']} ({c['char_name']}); emulator turns without a beat or script: {missing or 'none'}")
                print("greeting:   ", greeting(c, s))
                print("player_note:", player_note(c, s) or "-")
                print("gra_note:   ", gra_note(c, s) or "-")
                print("SCENA main: ", judge_note(c, s) or "-")
                print("SCENA extra:", judge_note(c, s, extra=True) or "-")
                for t in range(1, s["num_turns"] + 1):
                    print(f"turn {t}:", ("SCRIPT " + scripted(c, s, t)) if scripted(c, s, t) else ("BEAT " + beat(c, s, t)) if beat(c, s, t) else "-")
    if verbose:
        print("case forms (Ms / C):", "; ".join(f"{c['odmiana']['Ms']} / {c['odmiana']['C']}" for c in chars))
    return True


if __name__ == "__main__":
    check()
    print("all templates render for all characters")
