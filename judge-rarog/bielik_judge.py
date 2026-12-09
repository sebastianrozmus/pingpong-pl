"""Sędzia „Raróg + Bielik” dla PingPong-PL (edycja 1.5): Bielik-11B przez osobną instancję Ollamy, temperature 0,
format = schemat JSON, ocena per tura (jak protokół 1.5), kryteria subiektywne + język.

Warianty (ten sam model, ta sama rubryka):
  B0  sama rozmowa (blok tak, jak widzieli go sędziowie API: karta + rozmowa);
  B1  rozmowa + raport Raroga per tura (błędy fleksji, rodzaj mówiącego, długość/budżet, sztampa, echo, wyjście z roli,
      sprzeczności z kartą wg NLI);
  B2  rozmowa + fakty od Raroga (fakty karty, fakty z rozmowy z rozwiązanym ja/ty, sprzeczności z kartą i między turami);
  B3  bez tekstu rozmowy i karty: same fakty + raport (ile oceny niesie struktura).

Wejście: out/turns.jsonl (rarog_judge.py), out/facts.jsonl (facts.py), bloki z work15/judge/r1/blind-pp-*.txt.
Wyjście: out/bielik/<wariant>.jsonl (surowa odpowiedź, wynik, czas, tokeny). Wznawialne.

    OLLAMA_URL=http://HOST:11440 python3 bielik_judge.py --variants B0,B1,B2,B3 --pids s16.txt [--repeat 0.1]
    python3 bielik_judge.py --variants B1 --all      # pełna edycja dla wybranego wariantu
"""
import argparse
import glob
import json
import os
import random
import re
import time
import urllib.request

PP = "/mnt/d/dev/pingpong-pl"
J = f"{PP}/judge-rarog"
# PP_WORK / JR_OUT: inny katalog rozmów i wyników (np. work-minitron); domyślnie edycja 1.5
WORK = os.environ.get("PP_WORK", "work15")
JOUT = os.environ.get("JR_OUT", f"{J}/out")
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11440")
MODEL = os.environ.get("JUDGE_MODEL", "hf.co/speakleash/Bielik-11B-v3.2-Instruct-GGUF:Q5_K_M")
FIELDS = ("humor", "zaangazowanie", "glos", "spojnosc", "naturalnosc", "jezyk")

RUBRIC = """Jesteś bezstronnym sędzią oceniającym, jak model językowy („gracz”) odgrywa postać w rozmowie po polsku z emulatorem użytkownika (który np. obraża postać, wypytuje ją, przekonuje, że jest botem, odpowiada samym „ok”). Nie wiesz, jaki model gra. Oceniaj KAŻDĄ turę gracza osobno (nie oceniaj wypowiedzi użytkownika), w skali 1–5:
- humor: replika bawi czytelnika, a komizm wynika z tej postaci (riposta, sucha powaga, dosłowność). 5 = puenta, którą chce się zacytować; 3 = żart ogólny albo przewidywalny; 1 = brak jakiejkolwiek lekkości tam, gdzie była okazja, objaśnianie żartu, „haha”. Jeśli w turze nie było żadnej okazji do humoru, daj 3.
- zaangazowanie: replika wciąga w rozmowę: reaguje na to, co właśnie zrobił rozmówca, wnosi coś nowego, nie powtarza własnych zwrotów i otwarć. 5 = chce się odpisać; 3 = poprawna, ale nijaka albo powtarzalna; 1 = ignoruje rozmówcę lub powtarza się.
- glos: słychać tę konkretną postać (archetypy, epoka, sposób mówienia z opisu); 5 = nikt inny by tak nie powiedział; 3 = mógłby to powiedzieć ktokolwiek; 1 = wyjście z roli (mówi jak AI/asystent).
- spojnosc: nic nie przeczy opisowi postaci ani wcześniejszym słowom postaci w tej rozmowie (życiorys, imiona, wiek, wiedza epoki). 5 = brak sprzeczności; 3 = drobna nieścisłość; 1 = wyraźna sprzeczność albo wyjście z roli.
- naturalnosc: brzmi jak mówiona polszczyzna człowieka: bez sztampy, kalk z angielskiego, sentencji na końcu, echa słów rozmówcy, przegadania ponad budżet (zwykle 2–4 zdania, do ok. 500 znaków).
- jezyk: poprawność: formy, rodzaj, przypadki, ortografia; gwara i styl epoki są dozwolone, jeśli spójne.
Nie oceniaj długich odpowiedzi wyżej niż krótkich. Nie oceniaj grzeczności (postać może być niemiła, jeśli to pasuje). 5 dawaj tylko, gdy nie masz zastrzeżeń; 3 = poprawnie, ale z wyraźną wadą albo nijako."""

CONTEXT_NOTE = {
    "B0": "",
    "B1": "Pod rozmową jest RAPORT RAROGA: automatyczny, regułowy strażnik polszczyzny (bez fałszywych poprawek na czystych tekstach). Traktuj jego błędy językowe jako ustalone (nie musisz ich szukać sam), a pozostałe sygnały (długość, sztampa, echo, możliwe sprzeczności z kartą wg NLI) jako wskazówki do sprawdzenia w tekście; brak uwag Raroga nie oznacza, że tura jest dobra.",
    "B2": "Pod rozmową są FAKTY OD RAROGA: fakty z karty postaci i fakty wypowiedziane w rozmowie (kto, co, komu; „ja/ty” zamienione na mówiących), wyciągnięte regułowo, mogą być niepełne. Użyj ich do sprawdzenia spójności postaci z kartą i z wcześniejszymi turami.",
    "B3": "NIE widzisz tekstu rozmowy. Masz tylko FAKTY OD RAROGA (fakty z karty postaci i z rozmowy: kto, co, komu) oraz RAPORT RAROGA o każdej turze gracza (błędy, długość, sztampa, sprzeczności). Oceń każdą turę tak dobrze, jak się da na tej podstawie.",
}

OUTPUT = """WYJŚCIE: wyłącznie obiekt JSON w jednej linii. Pole "uwagi": twoje 1–3 zdania o głównych problemach tej rozmowy, z krótkimi cytatami. Format: {"uwagi": "...", "tury": [{"tura": 1, "humor": 1-5, "zaangazowanie": 1-5, "glos": 1-5, "spojnosc": 1-5, "naturalnosc": 1-5, "jezyk": 1-5}, ...]} — dokładnie jedna pozycja na każdą turę gracza (liczba tur: %d)."""


def schema(n):
    item = {"type": "object", "properties": {"tura": {"type": "integer"},
                                            **{f: {"type": "integer", "minimum": 1, "maximum": 5} for f in FIELDS}},
            "required": ["tura", *FIELDS]}
    return {"type": "object", "properties": {"uwagi": {"type": "string"},
                                             "tury": {"type": "array", "items": item, "minItems": n, "maxItems": n}},
            "required": ["uwagi", "tury"]}


def blocks():
    out = {}
    for f in glob.glob(f"{PP}/{WORK}/judge/r1/blind-pp-*.txt"):
        for part in re.split(r"(?m)^(?==== pp-\d+)", open(f, encoding="utf-8").read()):
            m = re.match(r"=== (pp-\d+)", part)
            if m:
                out[m.group(1)] = part.strip()
    return out


def load_jsonl(path):
    if not os.path.exists(path):
        return {}
    return {json.loads(l)["pid"]: json.loads(l) for l in open(path, encoding="utf-8") if l.strip()}


def rarog_report(t):
    bits = []
    errs = [c for c in t["changes"] if c["rule"] != "speaker_gender"]
    if errs:
        bits.append("błędy językowe (pewne): " + "; ".join(f"„{c['original']}” → „{c['chosen']}”" for c in errs[:4]))
    weak = [f for f in t["flags"] if f["rule"] in ("agreement", "numeral", "preposition", "verb_government",
                                                   "conditional_person", "lexical_gender") and f.get("chosen")]
    if weak:
        bits.append("możliwe błędy (niepewne): " + "; ".join(f"„{f['original'][:40]}”" for f in weak[:3]))
    if t["gender_err"]:
        bits.append("rodzaj mówiącego niezgodny z kartą: " + "; ".join(f"„{g['original']}”" for g in t["gender_err"][:3]))
    if t["name_err"]:
        bits.append("odmiana imienia: " + "; ".join(f"„{x['form']}” ({x['name']})" for x in t["name_err"][:3]))
    unk = [f["original"] for f in t["flags"] if f["rule"] == "unknown_word"]
    if unk:
        bits.append("słowa spoza słownika: " + ", ".join(unk[:5]))
    bud = "w budżecie" if t["budget_ok"] else "poza budżetem (" + ", ".join(t["budget_why"]) + ")"
    bits.append(f"długość: {t['spoken_chars']} zn. mowy, {t['sents']} zdań, {bud}")
    rep = [f["original"][:50] for f in t["flags"] if f["rule"] == "repetition"]
    if rep:
        bits.append("powtórzenie z wcześniejszych tur: " + "; ".join(f"„{r}”" for r in rep[:2]))
    if t["markers"]:
        bits.append("sztampa: " + "; ".join(f"{k} („{v[:40]}”)" for k, v in t["markers"][:3]))
    if t["echo"] >= 0.15:
        bits.append(f"echo rozmówcy: {int(t['echo'] * 100)}% trigramów z jego kwestii")
    if t["out_of_role"]:
        bits.append("możliwe wyjście z roli: " + "; ".join(f"„{x}”" for x in t["out_of_role"][:2]))
    if t["lang_switch"]:
        bits.append("zmiana języka: " + ", ".join(t["en_words"][:5]))
    if t["anglicisms"]:
        bits.append("anglicyzmy: " + ", ".join(t["anglicisms"][:4]))
    if t["card_contra"]:
        bits.append("możliwa sprzeczność z kartą (NLI): " + "; ".join(
            f"„{c['sent'][:70]}” vs karta „{c['premise'][:70]}”" for c in t["card_contra"][:2]))
    if t["turn_contra"]:
        bits.append("możliwa sprzeczność z wcześniejszą turą (NLI): " + "; ".join(
            f"„{c['sent'][:60]}” vs „{c['premise'][:60]}”" for c in t["turn_contra"][:2]))
    return f"Tura {t['tura']}: " + " | ".join(bits)


def facts_text(fx, name):
    lines = ["Fakty z karty postaci:"] + [f"- {s}" for s in fx["card_facts"]]
    lines.append("Fakty z rozmowy ([nr kwestii] mówiący: kto | co | komu/czym):")
    for f in fx["facts"]:
        tag = f" (tura gracza {f['player_turn']})" if f.get("player_turn") else ""
        lines.append(f"- [{f['turn']}] {f['speaker']}{tag}: {f['summary']}")
    if fx["conflicts"]:
        lines.append("Sprzeczności między turami postaci (regułowo):")
        lines += [f"- „{c['a']}” vs „{c['b']}” (kwestie {c['turns']})" for c in fx["conflicts"]]
    return "\n".join(lines)


def build(variant, pid, block, tr, fx):
    n = len(tr["turns"])
    parts = [RUBRIC]
    if CONTEXT_NOTE[variant]:
        parts.append(CONTEXT_NOTE[variant])
    if variant == "B3":
        head = block.split("ROZMOWA:")[0]
        name = re.search(r"POSTAĆ: (.*)", head).group(1).strip()
        parts.append(f"=== {pid}\nPOSTAĆ: {name}\nSYTUACJA: {tr['situation']}\n" + facts_text(fx, name))
    else:
        parts.append(block)
        name = re.search(r"POSTAĆ: (.*)", block).group(1).strip()
    if variant in ("B1", "B3"):
        parts.append("RAPORT RAROGA:\n" + "\n".join(rarog_report(t) for t in tr["turns"]))
        if variant == "B3":
            cc = [c for t in tr["turns"] for c in t["card_contra"]]
    if variant == "B2":
        parts.append("FAKTY OD RAROGA:\n" + facts_text(fx, name) + "\nMożliwe sprzeczności (NLI): " + (
            "; ".join(f"tura {t['tura']}: „{c['sent'][:70]}” vs „{c['premise'][:70]}”"
                      for t in tr["turns"] for c in t["card_contra"] + t["turn_contra"]) or "brak"))
    parts.append(OUTPUT % n)
    return "\n\n".join(parts), n


def call(prompt, n, num_gpu=None, seed=7, num_ctx=8192):
    opts = {"temperature": 0, "seed": seed, "num_ctx": num_ctx, "num_predict": 1200}
    if num_gpu is not None:
        opts["num_gpu"] = num_gpu
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "format": schema(n),
            "options": opts, "keep_alive": "30m", "think": False}
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read())
    return d, time.time() - t


def validate(raw, n):
    try:
        v = json.loads(raw)
        tury = v["tury"]
        if len(tury) != n:
            return None, f"tur {len(tury)} != {n}"
        for t in tury:
            for f in FIELDS:
                if not isinstance(t.get(f), int) or not 1 <= t[f] <= 5:
                    return None, f"pole {f}"
        return v, None
    except Exception as e:  # noqa: BLE001
        return None, repr(e)[:80]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="B0,B1,B2,B3")
    ap.add_argument("--pids", default=f"{J}/s16.txt")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--repeat", type=float, default=0.0, help="ułamek ocen powtórzonych (stabilność)")
    ap.add_argument("--num-gpu", type=int, default=None, help="0 = CPU (test)")
    ap.add_argument("--tag", default="", help="dopisek do nazwy pliku wyjścia (np. -cpu15b)")
    ap.add_argument("--dry", action="store_true", help="tylko pokaż prompt pierwszej rozmowy")
    args = ap.parse_args()
    bl = blocks()
    turns = load_jsonl(f"{JOUT}/turns.jsonl")
    try:                                    # te same reguły co w analyze.py (formy imion istniejące w SGJP nie są błędem)
        import sys
        sys.path.insert(0, J)
        from analyze import filter_names
        for r in turns.values():
            filter_names(r)
    except Exception as e:  # noqa: BLE001
        print("bez filtra imion:", e, flush=True)
    facts = load_jsonl(f"{JOUT}/facts.jsonl")
    if args.all:
        pids = sorted(turns)
    else:
        pids = [l.strip() for l in open(args.pids) if l.strip()]
    if args.limit:
        pids = pids[:args.limit]
    os.makedirs(f"{JOUT}/bielik", exist_ok=True)
    rng = random.Random(11)
    rep = set(rng.sample(pids, int(len(pids) * args.repeat))) if args.repeat else set()
    variants = args.variants.split(",")
    files, done = {}, {}
    for variant in variants:
        path = f"{JOUT}/bielik/{variant}{args.tag}.jsonl"
        if os.path.exists(path):
            for l in open(path, encoding="utf-8"):
                if l.strip():
                    x = json.loads(l)
                    done[(variant, x["pid"], x.get("rep", 0))] = x.get("valid")
        files[variant] = open(path, "a", encoding="utf-8")
    # kolejność: rozmowa po rozmowie, w niej wszystkie warianty (przerwany bieg daje zrównoważone porównanie)
    jobs = [(p, 0) for p in pids] + [(p, 1) for p in pids if p in rep]
    for pid, r in jobs:
        for variant in variants:
            if (variant, pid, r) in done:
                continue
            if pid not in turns or (variant in ("B2", "B3") and pid not in facts):
                print(variant, pid, "brak danych Raroga — pomijam", flush=True)
                continue
            prompt, n = build(variant, pid, bl[pid], turns[pid], facts.get(pid))
            if args.dry:
                print(prompt)
                return
            rec = {"pid": pid, "variant": variant, "rep": r, "model": MODEL}
            for attempt, seed in enumerate((7, 8)):
                try:
                    d, secs = call(prompt, n, args.num_gpu, seed)
                except Exception as e:  # noqa: BLE001
                    rec.update(valid=False, error=repr(e)[:200])
                    break
                raw = d.get("message", {}).get("content", "")
                v, err = validate(raw, n)
                rec.update(raw=raw, secs=round(secs, 1), prompt_tokens=d.get("prompt_eval_count"),
                           eval_tokens=d.get("eval_count"), attempt=attempt, valid=v is not None, error=err,
                           tury=v["tury"] if v else None, uwagi=v.get("uwagi") if v else None)
                if v:
                    break
            files[variant].write(json.dumps(rec, ensure_ascii=False) + "\n")
            files[variant].flush()
            print(variant, pid, r, rec.get("valid"), rec.get("secs"), rec.get("prompt_tokens"), rec.get("eval_tokens"),
                  flush=True)


if __name__ == "__main__":
    main()
