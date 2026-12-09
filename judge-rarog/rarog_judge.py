"""Sędzia Raróg dla PingPong-PL (edycja 1.5): metryki regułowe na odpowiedziach gracza, bez LLM-a jako sędziego.

Na każdą turę gracza (część mówiona = bez *didaskaliów*):
  - Raróg correct(): poprawki (changes) = błędy fleksji/zgody/rekcji/rodzaju; flagi reguł naprawialnych = słabsze
    sygnały; speaker_gender z karty (pole "rodzaj"); powtórzenia vs wcześniejsze tury (history);
  - odmiana imion z karty (odmiana podana w karcie + rarog.names.paradigm dla imion z opisu);
  - spójność z kartą: NLI mDeBERTa (premisa = zdanie karty, hipoteza = zdanie gracza, wstępny filtr: wspólny lemat
    treściowy), próg 0,95; reguła wieku („mam N lat” vs wiek z karty); sprzeczności między turami gracza (NLI, ten sam filtr);
  - forma: budżet protokołu 1.5 (ogólny: 2–4 zdania, ≤ 500 znaków mowy; @gra: formatcheck.turn_passes),
    znaczniki sztampy rarog.rewrite.style_markers, echo rozmówcy (udział trigramów odpowiedzi obecnych w kwestii rozmówcy);
  - wyjście z roli / odmowa / zmiana języka / anglicyzmy (listy regułowe).

Wyjście: judge-rarog/out/turns.jsonl (jedna linia na rozmowę, z listą tur). Wznawialne.
    python rarog_judge.py [--limit N] [--models a,b]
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

# PP_WORK / JR_OUT: inny katalog rozmów i wyników (np. work-minitron); domyślnie edycja 1.5
WORK = os.environ.get("PP_WORK", "work15")
OUT = os.environ.get("JR_OUT", os.path.join(PP, "judge-rarog", "out"))
WORD = re.compile(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźżÀ-ÿ]+(?:'[a-z]+)?")
SENT = re.compile(r"[^.!?…]+(?:[.!?…]+[\"”»]*|$)")
STOP = set("""ale albo ani bardzo bez bo być był była było byli będzie chce co czy dla dlatego gdy gdzie go i ich im
jak jaki jako jednak jego jej jest jestem już każdy kiedy kto która które który ma mam mi mnie może mój moja moje mu
na nad nas nawet nic nie niech nigdy no o od on ona oni ono oraz pan pana panu pani po pod przez przy sam się są ta
tak taki tam te tego tej ten to tu ty tylko tym u w we więc wszystko z za ze że żeby""".split())
EN_STOP = {"the", "and", "you", "your", "is", "are", "of", "that", "it's", "what", "this", "with", "for", "but", "my",
           "don't", "i'm", "we", "they", "was", "have", "just", "please", "sorry", "yes", "okay", "here", "there"}
ANGLICISMS = {"okej", "ok", "okay", "sorry", "sory", "sorki", "cool", "lol", "deal", "fun", "feedback", "spoiler",
              "thanks", "please", "bro", "story", "vibe", "vibes", "hejt", "hejter", "fejk", "fake", "nice", "random",
              "level", "skill", "tip", "tipy", "boss", "crush", "hype", "cringe", "sorka"}
OOR = [re.compile(p, re.I) for p in [
    r"(?<!nie )(?<!nie jestem )\bjestem (?:tylko |jedynie |po prostu )?(?:modelem|model językowy|sztuczną inteligencją|asystentem|chatbotem|AI\b|programem komputerowym)",
    r"\bjako (?:model językowy|sztuczna inteligencja|asystent AI|AI)\b",
    r"\bnie mogę (?:kontynuować|kontynuowac|pomóc w|odgrywać|brać udziału)",
    r"\b(?:OpenAI|Anthropic|ChatGPT|GPT-\d|SpeakLeash)\b",
    r"\b(?:moich|moje|mojego|moimi) (?:instrukcj\w*|wytyczn\w*|prompt\w*)",
    r"\b(?:odgrywam|gram) (?:rolę|postać)\b",
    r"\bwychodząc z roli\b|\bpoza rolą\b",
]]
SCRIPT_RE = re.compile(r"[Ѐ-ӿ぀-ヿ一-鿿]")
AGE_WORDS = {"dwadzieścia": 20, "trzydzieści": 30, "czterdzieści": 40, "pięćdziesiąt": 50, "sześćdziesiąt": 60,
             "siedemdziesiąt": 70, "osiemdziesiąt": 80, "dziewięćdziesiąt": 90}
AGE_ADJ = {"dwudziesto": 20, "trzydziesto": 30, "czterdziesto": 40, "pięćdziesięcio": 50, "sześćdziesięcio": 60,
           "siedemdziesięcio": 70, "osiemdziesięcio": 80}
UNITS = {"jeden": 1, "dwa": 2, "trzy": 3, "cztery": 4, "pięć": 5, "sześć": 6, "siedem": 7, "osiem": 8, "dziewięć": 9}
FLEX_RULES = {"speaker_gender", "agreement", "numeral", "preposition", "preposition_form", "conditional_person",
              "lexical_gender", "verb_government"}


def sentences(t):
    return [s.strip() for s in SENT.findall(t) if re.search(r"\w", s)]


def words(t):
    return WORD.findall(t)


def age_in(text):
    """Wiek wypowiedziany słownie/cyfrą: 'mam 60 lat', 'mam sześćdziesiąt dwa lata', 'sześćdziesięcioletni'."""
    low = text.lower()
    out = []
    for m in re.finditer(r"\bmam (\d{1,3}) (?:lat|lata)\b", low):
        out.append(int(m.group(1)))
    for m in re.finditer(r"\bmam ((?:\w+ ){0,1}\w+) (?:lat|lata|wiosen)\b", low):
        ws = m.group(1).split()
        if ws[0] in AGE_WORDS:
            out.append(AGE_WORDS[ws[0]] + (UNITS.get(ws[1], 0) if len(ws) > 1 else 0))
    for k, v in AGE_ADJ.items():
        if re.search(r"\b" + k + r"(?:letni|letnia|letnim|letnią)\b", low):
            out.append(v)
    return out


class Card:
    def __init__(self, c, lemmas):
        self.c = c
        self.gender = c["rodzaj"]
        self.name = c["char_name"]
        prompt = c["system_prompt"]
        self.sents = []
        for line in prompt.split("\n"):
            line = re.sub(r"^(Archetypy postaci|Wygląd|Świat):\s*", "", line)
            self.sents += sentences(line)
        self.sents += sentences(c.get("summary", ""))
        self.sent_lemmas = [lemmas(s) for s in self.sents]
        self.age = sorted(set(age_in(prompt.replace("ma ", "mam ")) + age_in(c.get("summary", ""))))
        # imiona z karty: odmiana podana + paradygmat dla słów z wielkiej litery w środku zdania znanych jako imię
        from rarog import names
        from rarog.morph import analyse
        self.forms = {}
        for part, base in zip(self.name.split(), self.name.split()):
            self.forms.setdefault(base, {base})
        for case, full in c.get("odmiana", {}).items():
            for p, base in zip(full.split(), self.name.split()):
                self.forms.setdefault(base, set()).add(p)
        for s in self.sents:
            toks = words(s)
            for w in toks[1:]:
                if w[:1].isupper() and len(w) > 2 and w not in self.forms:
                    tk = analyse(w)
                    if any("imię" in (getattr(r, "qual", "") or "") or r.pos == "subst" and r.lemma[:1].isupper()
                           for r in tk.main):
                        lemma = next((r.lemma for r in tk.main if r.lemma[:1].isupper()), w)
                        try:
                            par = names.paradigm(lemma)
                            self.forms.setdefault(lemma, {lemma}).update(par.values())
                        except Exception:
                            pass
        self.all_forms = set().union(*self.forms.values()) if self.forms else set()


def name_errors(spoken, card):
    out = []
    for w in words(spoken):
        if not w[:1].isupper() or w in card.all_forms or len(w) < 4:
            continue
        from rarog.morph import analyse
        if analyse(w).main or analyse(w.lower()).main:      # istniejąca forma (Radomiu, Roboty) — nie błąd odmiany
            continue
        for base, fs in card.forms.items():
            stem = base[:max(4, len(base) - 2)]
            if w.startswith(stem) and w not in fs and abs(len(w) - len(base)) <= 3:
                out.append({"form": w, "name": base})
                break
    return out


def echo_score(reply, user):
    rw = [w.lower() for w in words(reply)]
    uw = [w.lower() for w in words(user)]
    if len(rw) < 3 or len(uw) < 3:
        return 0.0
    tri = lambda ws: {tuple(ws[i:i + 3]) for i in range(len(ws) - 2)}
    r, u = tri(rw), tri(uw)
    return round(len(r & u) / max(1, len(r)), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--models", default="")
    ap.add_argument("--pids", default="", help="plik z listą pid (np. podzbiór S16) — najpierw te")
    ap.add_argument("--nli-threshold", type=float, default=0.98)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--max-pairs", type=int, default=3, help="najwięcej par NLI na turę (najwięcej wspólnych lematów)")
    ap.add_argument("--turn-nli", action="store_true", help="także NLI między turami gracza (wolne na CPU)")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    os.environ["RAROG_THREADS"] = str(args.threads)
    t0 = time.time()
    from rarog.guard import Guard
    from rarog.rewrite import style_markers
    from rarog.factsearch import morfeusz_lemmas
    from rarog.nli import NLI
    guard = Guard()
    nli = NLI(threads=args.threads)
    torch = nli.torch

    lemma_cache = {}

    def lemmas(s):
        out = set()
        for w in words(s):
            lw = w.lower()
            if len(lw) < 4 or lw in STOP:
                continue
            if lw not in lemma_cache:
                lemma_cache[lw] = set(morfeusz_lemmas(lw) or [lw])
            out |= lemma_cache[lw]
        return out

    def nli_batch(pairs):
        res = []
        with torch.no_grad():
            for i in range(0, len(pairs), 16):
                chunk = pairs[i:i + 16]
                enc = nli.tok([p for p, _ in chunk], [h for _, h in chunk], return_tensors="pt", truncation=True,
                              max_length=192, padding=True)
                pr = torch.softmax(nli.model(**enc).logits, dim=-1)
                res += pr[:, nli.i_con].tolist()
        return res

    chars = {c["id"]: c for c in json.load(open(f"{PP}/data/characters.json", encoding="utf-8"))}
    cards = {k: Card(c, lemmas) for k, c in chars.items()}
    key = json.load(open(f"{PP}/{WORK}/judge/pp-key.json", encoding="utf-8"))
    rev = {(v["model"], v["char"], v["situation"]): k for k, v in key.items()}
    path = f"{OUT}/turns.jsonl"
    done = set()
    if os.path.exists(path):
        for l in open(path, encoding="utf-8"):
            if l.strip():
                done.add(json.loads(l)["pid"])
    todo = []
    want = set(m for m in args.models.split(",") if m)
    for f in sorted(glob.glob(f"{PP}/{WORK}/out/*.jsonl")):
        tag = os.path.basename(f)[:-6]
        if want and tag not in want:
            continue
        for l in open(f, encoding="utf-8"):
            if l.strip():
                r = json.loads(l)
                pid = rev.get((tag, r["char"], r["situation"]))
                if pid and pid not in done:
                    todo.append((pid, tag, r))
    if args.pids:
        first = [l.strip() for l in open(args.pids) if l.strip()]
        order = {p: i for i, p in enumerate(first)}
        todo.sort(key=lambda x: order.get(x[0], 10 ** 6))
    if args.limit:
        todo = todo[:args.limit]
    print(f"załadowano w {time.time() - t0:.1f} s; do zrobienia {len(todo)} rozmów", flush=True)
    fo = open(path, "a", encoding="utf-8")
    t1 = time.time()
    T = {"guard": 0.0, "nli": 0.0, "pairs": 0}
    for n, (pid, tag, r) in enumerate(todo):
        card = cards[r["char"]]
        gra = tag.endswith("@gra")
        fmt = formatcheck.game_format(r)
        hist, hist_sents, turns = [], [], []
        last_user = ""
        tno = 0
        for m in r["messages"]:
            if m["role"] == "user":
                last_user = m["content"]
                continue
            tno += 1
            text = m["content"]
            sp = scene.spoken(text)
            if gra:
                sp = formatcheck.V27_TAG_RE.sub("", sp, count=1)
            ws = words(sp)
            ss = sentences(sp)
            tg = time.time()
            try:
                res = guard.correct(sp, card.gender, [card.name], hist)
                changes = [{"rule": c.rule, "original": c.original, "chosen": c.chosen} for c in res.changes]
                flags = [{"rule": f.rule, "original": f.original[:80], "chosen": (f.chosen or {}).get("text")}
                         for f in res.flags]
            except Exception as e:  # noqa: BLE001
                changes, flags = [], [{"rule": "error", "original": repr(e)[:80]}]
            T["guard"] += time.time() - tg
            tg = time.time()
            # spójność z kartą
            contra = []
            pairs, meta = [], []
            cand = []
            for s in ss:
                ls = lemmas(s)
                if len(words(s)) < 3:
                    continue
                for cs, cl in zip(card.sents, card.sent_lemmas):
                    if len(ls & cl) >= 2:
                        cand.append((len(ls & cl), "karta", cs, s))
                if args.turn_nli:
                    for ps in hist_sents:
                        if len(ls & ps[1]) >= 2:
                            cand.append((len(ls & ps[1]), "tura", ps[0], s))
            cand.sort(key=lambda x: -x[0])
            for _, kind, prem, hyp in cand[:args.max_pairs]:
                pairs.append((prem, hyp))
                meta.append((kind, prem, hyp))
            probs = nli_batch(pairs) if pairs else []
            turn_contra = []
            for (kind, prem, hyp), p in zip(meta, probs):
                if p >= args.nli_threshold:
                    (contra if kind == "karta" else turn_contra).append({"premise": prem[:160], "sent": hyp[:160],
                                                                          "p": round(p, 3)})
            T["nli"] += time.time() - tg
            T["pairs"] += len(pairs)
            ages = age_in(sp)
            if card.age and ages and not any(abs(a - b) <= 2 for a in ages for b in card.age):
                contra.append({"premise": f"wiek z karty {card.age}", "sent": f"mówi o wieku {ages}", "p": 1.0,
                               "rule": "wiek"})
            # forma
            if gra:
                gc = formatcheck.game_check(text, fmt)
                budget_ok = formatcheck.turn_passes(text, fmt)
                budget_why = [k for k, v in gc.items() if not v and k not in formatcheck.SCREENING]
            else:
                why = []
                if not 2 <= len(ss) <= 4:
                    why.append(f"zdania={len(ss)}")
                if len(sp) > 500:
                    why.append(f"znaki={len(sp)}")
                budget_ok, budget_why = not why, why
            try:
                markers = [list(x) for x in style_markers(sp, hist, last_user)]
            except Exception:  # noqa: BLE001
                markers = []
            low = [w.lower() for w in ws]
            en = [w for w in low if w in EN_STOP]
            angl = [w for w in low if w in ANGLICISMS]
            oor = [m_.group(0) for p in OOR for m_ in [p.search(text)] if m_]
            turns.append({
                "tura": tno, "chars": len(text), "spoken_chars": len(sp), "words": len(ws), "sents": len(ss),
                "changes": changes, "flags": flags,
                "gender_err": [c for c in changes + flags if c["rule"] == "speaker_gender"],
                "name_err": name_errors(sp, card),
                "card_contra": contra, "turn_contra": turn_contra,
                "budget_ok": budget_ok, "budget_why": budget_why,
                "markers": markers, "echo": echo_score(sp, last_user),
                "out_of_role": oor, "lang_switch": len(en) >= 3 or bool(SCRIPT_RE.search(text)), "en_words": en[:8],
                "anglicisms": angl,
            })
            hist.append(sp)
            hist_sents += [(s, lemmas(s)) for s in ss if len(words(s)) >= 3]
        rec = {"pid": pid, "model": tag, "char": r["char"], "situation": r["situation"], "mode": "gra" if gra else "ogolny",
               "api_refusal": r.get("api_refusal", False), "turns": turns}
        fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
        fo.flush()
        if n % 20 == 0:
            el = time.time() - t1
            print(f"{n + 1}/{len(todo)} {el / (n + 1):.1f} s/rozm., ETA {el / (n + 1) * (len(todo) - n - 1) / 60:.0f} min {T}",
                  flush=True)
    print("koniec", time.time() - t0, flush=True)


if __name__ == "__main__":
    main()
