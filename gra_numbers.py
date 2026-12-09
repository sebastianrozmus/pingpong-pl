"""@gra turns as judges see them (edition 2): no mood tag, numbers in words.

A measured test (work/skala-i-gra/TEST-FORMAT.md) showed that judges who do not see the game rules penalise digits in @gra
turns: jezyk +0.40 (Opus judge) and +0.16 (GPT judge) on turns with digits once the numbers are spelled out; the mood tag
barely matters. make_packets.py therefore shows @gra player turns with:
  - a leading [tag] stripped (deterministic);
  - numbers in Polish words, from the cache work/judge/gra-numbers.json written by this script.
In the game the v28 format puts amounts in {slots} the game fills in with the right case; PingPong has no game engine and no
slots, so a deterministic number-to-words with correct case and agreement is not possible here (the case depends on the
sentence: "za dwieście kredytów", "paragraf trzydziesty pierwszy"). The rewrite is a checked Claude Haiku 5.5 pass, as in
the test: only number spans may change, every other character must stay; a rewrite that fails the check is retried once,
then the turn keeps its digits and is reported. The original replies in work/out are never changed; formatcheck.py checks
them.

    python3 gra_numbers.py scan --workdir work2                # @gra turns with digits, cost estimate
    python3 gra_numbers.py rewrite --workdir work2 --yes       # Haiku pass (about $0.02 for a pool), fills the cache
"""
import argparse
import glob
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
NUM_RE = re.compile(r"\d+(?:[.,:]\d+)*")
SLOT_RE = re.compile(r"\{[^{}\n]+\}")
TAG_RE = re.compile(r"^\s*\[[^\]\n]{1,30}\]\s*")
MODEL = "claude-haiku-5-5"
PRICE = (0.10, 0.50)   # $ per 1M tokens
INSTR = ("Przepisz poniższą kwestię postaci z gry tekstowej, zamieniając KAŻDĄ liczbę zapisaną cyframi na słowa w poprawnej "
         "polskiej formie (przypadek, rodzaj, liczebnik główny albo porządkowy, jak wymaga zdanie), np. „za 200 kredytów” → "
         "„za dwieście kredytów”, „paragraf 31” → „paragraf trzydziesty pierwszy”, „w 1724 roku” → „w tysiąc siedemset "
         "dwudziestym czwartym roku”. Niczego innego nie zmieniaj: ani słowa, ani znaku interpunkcji, ani nawiasów klamrowych. "
         "Zwróć wyłącznie przepisaną kwestię, bez komentarza.")


def strip_tag(text):
    return TAG_RE.sub("", text, count=1)


def has_digits(text):
    return bool(NUM_RE.search(SLOT_RE.sub("", text)))


def h(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def cache_path(workdir):
    return os.path.join(workdir, "judge", "gra-numbers.json")


def load_cache(workdir):
    p = cache_path(workdir)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def checked(orig, new):
    """The rewrite changed only the number spans: the text between numbers is kept, in order, and no digit is left."""
    if not new or has_digits(new):
        return False
    parts = [p.strip() for p in NUM_RE.split(orig)]
    if parts[0] and not new.startswith(parts[0]):
        return False
    if parts[-1] and not new.endswith(parts[-1]):
        return False
    pos = 0
    for p in parts:
        if p:
            i = new.find(p, pos)
            if i < 0:
                return False
            pos = i + len(p)
    return True


def judge_view(text, cache):
    """(text shown to judges, tag stripped?, numbers: 'none' | 'words' | 'missing')."""
    body = strip_tag(text)
    tag = body != text
    if not has_digits(body):
        return body, tag, "none"
    got = cache.get(h(body))
    return (got["text"], tag, "words") if got else (body, tag, "missing")


def gra_turns(workdir, models=None):
    for f in sorted(glob.glob(f"{workdir}/out/*.jsonl")):
        m = os.path.basename(f)[:-6]
        if models and m not in models:
            continue
        for l in open(f, encoding="utf-8"):
            if l.strip():
                d = json.loads(l)
                if d.get("mode") == "gra":
                    for x in d["messages"]:
                        if x["role"] == "assistant":
                            yield m, strip_tag(x["content"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["scan", "rewrite"])
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--models", default="")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    models = set(a.models.split(",")) if a.models else None
    cache = load_cache(a.workdir)
    todo = {}
    total = 0
    for m, t in gra_turns(a.workdir, models):
        total += 1
        if has_digits(t) and h(t) not in cache:
            todo[h(t)] = t
    chars = sum(len(t) for t in todo.values())
    tin, tout = (len(INSTR) * len(todo) + chars) / 3.0, chars / 3.0 * 1.5
    print(f"@gra turns: {total}; with digits and not in the cache: {len(todo)}; "
          f"estimate {tin / 1e6:.3f} M in / {tout / 1e6:.3f} M out tokens = ${(tin * PRICE[0] + tout * PRICE[1]) / 1e6:.3f} ({MODEL})")
    if a.action == "scan" or not todo:
        return
    if not a.yes:
        raise SystemExit("rewrite calls the Anthropic API: add --yes")
    import anthropic
    kf = os.environ.get("PP_ANTHROPIC_KEY_FILE")
    client = anthropic.Anthropic(api_key=open(kf, encoding="utf-8").read().strip()) if kf else anthropic.Anthropic()
    failed = 0
    for k, t in todo.items():
        new = ""
        for _ in range(2):
            r = client.messages.create(model=MODEL, max_tokens=2000, output_config={"effort": "low"},
                                       messages=[{"role": "user", "content": INSTR + "\n\nKwestia:\n" + t}])
            new = "".join(b.text for b in r.content if b.type == "text").strip()
            if checked(t, new):
                break
        if checked(t, new):
            cache[k] = {"text": new, "model": MODEL}
        else:
            failed += 1
            print("rejected:", t[:120], "->", new[:120])
    os.makedirs(os.path.dirname(cache_path(a.workdir)), exist_ok=True)
    json.dump(cache, open(cache_path(a.workdir), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"rewritten {len(todo) - failed}, rejected {failed}; cache {cache_path(a.workdir)}")


if __name__ == "__main__":
    main()
