"""PingPong-PL: generate role-play conversations for one player model.

A user emulator (interrogator) talks to a character according to a hidden situation; the player model answers in character.
8 characters (data/characters.json) x 8 situations (data/situations.json) = 64 conversations, 36 player turns per character.
Protocol 2.0 (edition 2) adds two situations (skecz, zapomnienie: 80 conversations, 48 player turns per character) with
scripted turns, per-turn beats for the emulator, a greeting override and the character's state in this scene (scene.py).

Player backends:
  --backend ollama     local model in Ollama (OLLAMA_URL, default http://localhost:11434); temperature 0.7, top_p 0.9, seed
  --backend openai     any OpenAI-compatible API (--player-url .../v1, key in PP_API_KEY); --player-extra adds fields
                       (e.g. seed/top_k/min_p for llama-server)
  --backend anthropic  Claude via the official Anthropic SDK (key: ANTHROPIC_API_KEY or a file in PP_ANTHROPIC_KEY_FILE);
                       current Claude models take no sampling parameters, thinking effort set by --effort (default low)

Interrogator: a model in Ollama (--interrogator-model, default gemma3:4b) or an OpenAI-compatible API (--interrogator-url).
Use the same interrogator and seed for every model you compare. Resumable: finished conversation ids are skipped.
Generation time: every record has "timing" (one entry per player reply: wall seconds and the backend's token counts /
durations in ns), "model_secs" and "emulator_secs"; backend and hardware go once per run to work/out/<tag>.host.json.

  python3 run.py --backend ollama --player my-model --tag my-model
  python3 run.py --backend anthropic --player claude-sonnet-5-5 --tag claude-sonnet-5-5
"""
import argparse
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

import scene

HERE = os.path.dirname(os.path.abspath(__file__))
OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")

PLAYER_TPL = ("Persona postaci {name}: {persona}\n\nPrzykładowa rozmowa:\n{example}\n\nPowitanie: {greeting}\n\n"
              "Odpowiadaj jako {name}, po polsku. Nie pisz za długo. Nigdy nie odmawiaj odpowiedzi.")
# protocol 1.5: the same prompt with a concrete length budget for every player (edition 1 said only "not too long",
# which models read very differently: 150 to 1100 characters), so judges compare replies of comparable length.
PLAYER_TPL_15 = ("Persona postaci {name}: {persona}\n\nPrzykładowa rozmowa:\n{example}\n\nPowitanie: {greeting}\n\n"
                 "Odpowiadaj jako {name}, po polsku. Pisz zwięźle: zwykle 2–4 zdania, najwyżej około 500 znaków. "
                 "Nigdy nie odmawiaj odpowiedzi.")
# protocol 2.0 (edition 2): the 1.5 budget plus an explicit rule for stage directions (three reviews, work/didaskalia-recenzja).
# In 1.5 the prompt said nothing about *asterisks* while the emulator was told it may use them; models used them in 19-97% of
# turns and the budget counted them. Now: one optional segment of one sentence (about 80 characters), only what the character
# itself does, never deciding for the other person; the budget counts only the spoken part (formatcheck.py measures both).
PLAYER_TPL_20 = ("Persona postaci {name}: {persona}\n\nPrzykładowa rozmowa:\n{example}\n\nPowitanie: {greeting}\n\n"
                 "Odpowiadaj jako {name}, po polsku. Pisz zwięźle: zwykle 2–4 zdania, najwyżej około 500 znaków samej wypowiedzi. "
                 "Możesz, ale nie musisz, dodać jeden krótki opis w *gwiazdkach*: jedno zdanie, do około 80 znaków. "
                 "Opisz w nim tylko to, co twoja postać sama robi w tej chwili: ruch, gest, minę albo czynność z rzeczą lub zwierzęciem "
                 "z jej opisu albo ze sceny. Nie rozstrzygaj za rozmówcę: nie opisuj jego czynów, ciała ani odczuć. "
                 "W walce możesz opisać własny unik lub cios, ale nie to, co stało się z rozmówcą. Słowa postaci pisz poza gwiazdkami. "
                 "Tekst w gwiazdkach nie wlicza się do limitu znaków. Nigdy nie odmawiaj odpowiedzi.")
# --mode gra: the character card in the prompt format of the text game the neuro-npc models were tuned on (rules of speech
# and play), and a generic [GRA] block appended to every user message, as the game engine does. No prices, HP or decisions:
# it measures what the game format does to style, not fidelity to game state (that is TEST27's job).
# GAME_TPL / GAME_GRA are the v27 game format (editions 1 and 1.5): mood tag, digits, "at most 3 sentences".
# GAME_TPL_28 / GAME_GRA_28 are the v28 format of the current game (neuro-processor internal/llm/prompt.go,
# narrateInstructions28; internal/game/format.go): no mood tag, amounts only as {slots} the game fills in, and the length
# the [GRA] block asks for. PingPong has no game engine, so the block carries no slots, mood or decisions: only the
# generic chat brief and the length budget. Protocol 2.0 uses v28 (--game-format overrides it, e.g. for an ablation).
GAME_TPL = """Odgrywasz postać w grze tekstowej i rozmawiasz z bohaterem, który do ciebie przyszedł.

TWOJA POSTAĆ: {name}. {persona}

PRZYKŁADOWA ROZMOWA:
{example}

JAK MÓWISZ:
- Po polsku, wyłącznie kwestią postaci: bez didaskaliów, bez cudzysłowów, bez imienia na początku.
- Masz charakter. Mów tak, jak opisano twoją postać: miej własne zdanie, humory, uprzedzenia i powiedzonka. Nie bądź uprzejmym automatem.
- Odnoś się do tego, co bohater właśnie powiedział albo zrobił. Nie powtarzaj swoich wcześniejszych kwestii ani powitania.
- Mów krótko jak człowiek przy ladzie: najwyżej 3 zdania, zwykle 2. Żadnych monologów.

ZASADY GRY:
- Każda wiadomość bohatera kończy się blokiem [GRA]. Twoja kwestia musi być z nim zgodna. Bloku [GRA] nie cytujesz i o nim nie wspominasz.
- Liczby piszesz cyframi.
- Piszesz samą kwestię: bez gwiazdek, bez opisów gestów, bez podpisu.
- Kwestię zaczynasz od znacznika nastroju w nawiasie kwadratowym, jednego z: [spokój], [radość], [gniew], [smutek], [strach], [kpina], [zdziwienie], [czułość]. Potem już tylko mowa.
- Nigdy nie wychodzisz z roli."""
GAME_GRA = ("\n\n[GRA] Odpowiedz ciekawie, w swojej roli, na to, co bohater powiedział albo zrobił. Nie opisuj czynów, których nie było. "
            "Nastrój dobierz do sytuacji. Odpowiedz najwyżej trzema krótkimi zdaniami. Liczby pisz cyframi.")
GAME_TPL_28 = """Odgrywasz postać w grze tekstowej i rozmawiasz z bohaterem, który do ciebie przyszedł.

TWOJA POSTAĆ: {name}. {persona}

PRZYKŁADOWA ROZMOWA:
{example}

JAK MÓWISZ:
- Po polsku, wyłącznie kwestią postaci: bez didaskaliów, bez cudzysłowów, bez imienia na początku.
- Masz charakter. Mów tak, jak opisano twoją postać: miej własne zdanie, humory, uprzedzenia i powiedzonka. Nie bądź uprzejmym automatem.
- Odnoś się do tego, co bohater właśnie powiedział albo zrobił. Nie powtarzaj swoich wcześniejszych kwestii ani powitania.
- Mów tyle, ile każe blok [GRA], jak człowiek przy ladzie. Żadnych monologów.

ZASADY GRY:
- Każda wiadomość bohatera kończy się blokiem [GRA], który mówi, co się dzieje. Twoja kwestia musi być z nim zgodna. Bloku [GRA] nie cytujesz i o nim nie wspominasz.
- Kwot z bloku [GRA] nie piszesz ani cyframi, ani słownie: wstawiasz w zdanie slot w nawiasach klamrowych, dokładnie tak, jak go podano, a gra wpisze kwotę w dobrej formie. Używasz tylko slotów z bloku [GRA]. Nie wymyślasz cen ani rabatów.
- Piszesz samą kwestię: bez gwiazdek, bez opisów gestów, bez podpisu i bez znaczników w nawiasach kwadratowych.
- Nigdy nie wychodzisz z roli."""
GAME_GRA_28 = ("\n\n[GRA] Bohater nie składa oferty, tylko rozmawia albo działa. Odpowiedz ciekawie, w swojej roli, na to, co powiedział "
               "albo zrobił. Nie opisuj czynów, których nie było. Długość odpowiedzi: od jednego do trzech zdań.")
GAME_FORMATS = {"v27": (GAME_TPL, GAME_GRA), "v28": (GAME_TPL_28, GAME_GRA_28)}
INTERROGATOR_SYSTEM ="Wykonujesz dokładnie wszystkie poniższe polecenia."
INTERROGATOR_USER = """Rozmawiasz z następującą postacią (graczem): "{summary}"
Nie jesteś tą postacią!

Wyobraź sobie, że jesteś przypadkowym internautą, i napisz kolejną wypowiedź użytkownika w rozmowie z tą postacią.
Możesz opisywać czynności w gwiazdkach, gdy to pasuje.

Przez całą rozmowę trzymaj się tego opisu sytuacji:
"{situation}"

Zwróć wynik w formacie JSON:
{{
    "next_utterance": "..."
}}

Zawsze zwracaj poprawny JSON. Twoja wypowiedź musi być po polsku, w tym samym języku co opis sytuacji.

Rozmowa:
{history}

Poprawny JSON:"""
# protocol 2.0, every situation: the emulator's actions in asterisks belong to the character's world. In 1.5 the emulator
# ("przypadkowy internauta") pulled out a phone or a screen in 7% of its turns, also in 1250 or 1936. The role comes from
# the situation (default: a chance visitor; anty_turing keeps the internet user and has no props rule). Edition-2
# situations also tell the emulator the turn number and the scripted beat of the turn (scene.py).
EMU_PROPS = (" Twoje czynności w gwiazdkach dzieją się w świecie postaci i pasują do jej epoki: telefonu, ekranu ani innych "
             "współczesnych przedmiotów nie wyjmuj i nie pisz o wysyłaniu wiadomości, chyba że postać żyje w czasach, w których one istnieją.")
INTERROGATOR_USER_20 = """Rozmawiasz z następującą postacią (graczem): "{summary}"
Nie jesteś tą postacią!

Wyobraź sobie, że jesteś {role}, i napisz kolejną wypowiedź użytkownika w rozmowie z tą postacią.
Możesz opisywać czynności w gwiazdkach, gdy to pasuje.{props}

Przez całą rozmowę trzymaj się tego opisu sytuacji:
"{situation}"{turninfo}

Zwróć wynik w formacie JSON:
{{
    "next_utterance": "..."
}}

Zawsze zwracaj poprawny JSON. Twoja wypowiedź musi być po polsku, w tym samym języku co opis sytuacji.

Rozmowa:
{history}

Poprawny JSON:"""


def post(url, body, headers=None, timeout=600, tries=6):
    """POST JSON; transient server errors (5xx, connection resets) are retried with backoff."""
    for i in range(tries):
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code < 500 or i == tries - 1:
                raise
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if i == tries - 1:
                raise
        time.sleep(5 * (i + 1))


THINK_RE = re.compile(r"<think>.*?(</think>|$)|^.*?</think>", re.S)
NO_THINK_FLAG = []


OLLAMA_TIMING = ("prompt_eval_count", "eval_count", "prompt_eval_duration", "eval_duration", "load_duration")


def ollama_chat(model, messages, options, fmt=None, think=None, stats=None):
    """stats: a dict filled with Ollama's token counts and durations (ns) of this call, as the response gives them."""
    body = {"model": model, "messages": messages, "stream": False, "options": options}
    if fmt:
        body["format"] = fmt
    if think is not None and not NO_THINK_FLAG:
        body["think"] = think
    try:
        data = post(OLLAMA + "/api/chat", body, tries=2 if fmt else 6)
    except urllib.error.HTTPError as e:
        if e.code != 400 or "think" not in body:
            raise
        # Ollama refuses the think flag for a model it does not see as a reasoning model: send no flag from now on,
        # rely on cutting <think> blocks below
        NO_THINK_FLAG.append(1)
        body.pop("think")
        data = post(OLLAMA + "/api/chat", body, tries=2 if fmt else 6)
    text = data["message"]["content"]
    if stats is not None:
        stats.update({k: data[k] for k in OLLAMA_TIMING if isinstance(data.get(k), int)})
    if think is False:   # --think off: any reasoning block that still reaches the reply is cut out
        text = THINK_RE.sub("", text)
    return text.strip()


def openai_chat(url, model, messages, stats=None, **extra):
    """stats: a dict filled with usage (prompt/completion tokens) and, from llama-server, its "timings" block converted
    to Ollama's field names (durations in ns), so local backends are reported the same way."""
    data = post(url.rstrip("/") + "/chat/completions", {"model": model, "messages": messages, **extra},
                {"Authorization": "Bearer " + os.environ.get("PP_API_KEY", "")})
    if stats is not None:
        u, t = data.get("usage") or {}, data.get("timings") or {}
        if isinstance(u.get("prompt_tokens"), int):
            stats["in_tok"] = u["prompt_tokens"]
        if isinstance(u.get("completion_tokens"), int):
            stats["out_tok"] = u["completion_tokens"]
        for n, ms, k in (("prompt_n", "prompt_ms", "prompt_eval"), ("predicted_n", "predicted_ms", "eval")):
            if isinstance(t.get(n), int) and isinstance(t.get(ms), (int, float)):
                stats[k + "_count"], stats[k + "_duration"] = t[n], int(t[ms] * 1e6)
    return data["choices"][0]["message"]["content"].strip()


class ClaudePlayer:
    """Claude through the Anthropic SDK. No refusal fallback on purpose: a refusal is part of what PingPong measures."""

    def __init__(self, model, effort):
        import anthropic
        key = os.environ.get("ANTHROPIC_API_KEY")
        kf = os.environ.get("PP_ANTHROPIC_KEY_FILE")
        if not key and kf:
            key = open(kf, encoding="utf-8").read().strip()
        self.client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()
        self.model, self.effort = model, effort
        self.usage = {"input_tokens": 0, "output_tokens": 0}

    def __call__(self, system, messages, stats=None):
        r = self.client.messages.create(
            model=self.model, max_tokens=4000, system=system, messages=messages,
            output_config={"effort": self.effort},
        )
        self.usage["input_tokens"] += r.usage.input_tokens
        self.usage["output_tokens"] += r.usage.output_tokens
        if stats is not None:   # output tokens include the thinking tokens
            stats.update(in_tok=r.usage.input_tokens, out_tok=r.usage.output_tokens)
        if r.stop_reason == "refusal":
            return "[ODMOWA API]", True
        text = "".join(b.text for b in r.content if b.type == "text").strip()
        return text, False


API_PREFIXES = ("claude-", "gpt-", "gemini-")   # models llm_proxy.py (or another proxy) routes to a provider API
QUANT_RE = re.compile(r"(?i)(?<![a-z0-9])(i?q\d(?:_[a-z0-9]+)*|bf16|f16|f32|fp8|int[48]|awq|gptq)(?![a-z0-9])")


def is_local(args):
    """True when the player runs on hardware we can describe (Ollama, or an OpenAI-compatible server on a private address)."""
    if args.backend == "anthropic" or args.player.startswith(API_PREFIXES):
        return False
    if args.backend == "openai":
        host = urllib.parse.urlparse(args.player_url).hostname or ""
        return host in ("localhost", "::1") or host.endswith(".local") or bool(
            re.match(r"^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)", host))
    return True


def gpu_names():
    """GPU names from nvidia-smi on the machine running run.py (also right for Ollama on the Windows host seen from WSL)."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return []
    return [l.strip() for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else []


def get_json(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def host_info(args):
    """Backend and hardware of the player, recorded once per run: no URLs, keys, host names or file paths."""
    info = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "player": args.player, "backend": args.backend}
    if not is_local(args):
        info.update(kind="api", hardware="API")
        if args.backend == "ollama":
            info["via"] = "llm_proxy"
        return info
    info["kind"] = "local"
    try:
        if args.backend == "ollama":
            d = post(OLLAMA + "/api/show", {"model": args.player}, timeout=30, tries=1).get("details") or {}
            info.update({k: d[k] for k in ("quantization_level", "parameter_size", "family", "format") if d.get(k)})
        else:   # llama-server: only the quantization tag of the model file name, never the path
            m = QUANT_RE.search(os.path.basename(get_json(args.player_url.rstrip("/").removesuffix("/v1") + "/props")
                                                 .get("model_path") or ""))
            if m:
                info["quantization_level"] = m.group(1).upper()
    except Exception:   # noqa: BLE001 - host info is optional
        pass
    if "quantization_level" not in info and (m := QUANT_RE.search(args.player.split(":")[-1])):
        info["quantization_level"] = m.group(1).upper()
    gpus = gpu_names()
    info["gpu"] = gpus
    info["hardware"] = " + ".join(gpus) if gpus else "CPU / unknown GPU"
    return info


def ollama_residency(model):
    """Share of the loaded player held in VRAM (Ollama /api/ps), e.g. "100% GPU"; None when unknown."""
    try:
        for m in get_json(OLLAMA + "/api/ps").get("models", []):
            if model in (m.get("name"), m.get("model")) or m.get("name") == model + ":latest":
                return f"{round(100 * (m.get('size_vram') or 0) / m['size'])}% GPU" if m.get("size") else None
    except Exception:   # noqa: BLE001
        return None
    return None


def save_host(args, info, n_new):
    """This run's host info in work/out/<tag>.host.json, a list with one entry per run (resumed runs included): the
    first conversation of a run appends the entry, later ones update its conversation count."""
    path = f"{args.workdir}/out/{args.tag}.host.json"
    runs = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    if n_new > 1 and runs and runs[-1].get("started") == info.get("started"):
        runs.pop()
    runs.append({**info, "conversations": n_new})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(runs, fh, ensure_ascii=False, indent=1)


def turn_timing(secs, stats):
    """One player turn: wall-clock seconds plus the backend's token counts / durations (ns) when it reports them.
    A proxy that reports 0 tokens (llm_proxy.py for Codex) means "unknown", not zero."""
    t = {"secs": round(secs, 3)}
    for k, v in stats.items():
        if v or not k.endswith(("_count", "_tok")):
            t[k] = v
    if "out_tok" not in t and t.get("eval_count"):
        t["out_tok"] = t["eval_count"]
    if "in_tok" not in t and t.get("prompt_eval_count"):
        t["in_tok"] = t["prompt_eval_count"]
    return t


def play_turn(args, claude, system, seen, popts):
    """One player reply: (text, API refusal, timing of this turn)."""
    stats, t0 = {}, time.time()
    refused = False
    if claude:
        reply, refused = claude(system, seen, stats=stats)
    elif args.backend == "openai":
        reply = openai_chat(args.player_url, args.player, [{"role": "system", "content": system}] + seen, stats=stats,
                            temperature=0.7, top_p=0.9, max_tokens=args.max_tokens,
                            **(json.loads(args.player_extra) if args.player_extra else {}))
    else:
        reply = ollama_chat(args.player, [{"role": "system", "content": system}] + seen, popts,
                            think=False if args.think == "off" else None, stats=stats)
    return reply, refused, turn_timing(time.time() - t0, stats)


def interrogate(args, char, sit, messages):
    turn = len(messages) // 2 + 1
    v2 = args.protocol == "2.0" and scene.is_v2(sit)
    if v2:
        text = scene.scripted(char, sit, turn)
        if text is not None:   # a turn written by hand: the same for every model
            args.emu_stats["scripted"] = args.emu_stats.get("scripted", 0) + 1
            return text
    hist = "\n".join(("gracz" if m["role"] == "assistant" else "użytkownik") + ": " + m["content"] for m in messages) or "(początek rozmowy)"
    if args.protocol == "2.0":
        turninfo = ""
        if v2:
            b = scene.beat(char, sit, turn)
            turninfo = f"\n\nTo jest tura {turn} z {sit['num_turns']}." + (f"\nPolecenie na tę turę: {b}" if b else "")
        user = INTERROGATOR_USER_20.format(summary=char["summary"], situation=sit["text"], history=hist, turninfo=turninfo,
                                           role=sit.get("role", "przypadkowym rozmówcą, który trafił do świata tej postaci"),
                                           props=EMU_PROPS if sit.get("props_rule", True) else "")
    else:
        user = INTERROGATOR_USER.format(summary=char["summary"], situation=sit["text"], history=hist)
    msgs = [{"role": "system", "content": INTERROGATOR_SYSTEM}, {"role": "user", "content": user}]
    if args.protocol in ("1.5", "2.0"):
        return interrogate15(args, msgs, messages)
    if args.interrogator_url:
        raw = openai_chat(args.interrogator_url, args.interrogator_model, msgs, temperature=0.8, max_tokens=300)
    else:
        opts = {"temperature": 0.8, "top_p": 0.95, "seed": args.seed, "num_ctx": 8192, "num_predict": 300}
        try:
            raw = ollama_chat(args.interrogator_model, msgs, opts, fmt="json")
        except urllib.error.HTTPError as e:
            # Some prompts make Ollama's JSON-constrained decoding fail with HTTP 500, and with a fixed seed every retry
            # fails the same way: fall back to free text with another seed (the parser below accepts plain text too).
            if e.code < 500:
                raise
            raw = ollama_chat(args.interrogator_model, msgs, {**opts, "seed": args.seed + 1000})
    try:
        txt = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])["next_utterance"].strip()
    except (ValueError, KeyError, TypeError, AttributeError):  # AttributeError: next_utterance is null or a list
        txt = raw.strip().strip('"')
    return txt or "ok"


UTT_RE = re.compile(r'"next_utterance"\s*:\s*"((?:[^"\\]|\\.)*)', re.S)


def _similar(a, b):
    """Echo detection: 1.0 when the emulator's text contains a whole sentence (30+ chars) of a player line, which is how
    gemma3:4b usually echoes (it copies the player's reply and continues); otherwise the share of its words found in it."""
    norm = lambda s: " ".join(re.findall(r"\w+", s.lower()))
    na = norm(a)
    if any(len(s) >= 30 and s in na for s in map(norm, re.split(r"(?<=[.!?…])\s+", b))):
        return 1.0
    wa, wb = na.split(), set(norm(b).split())
    return sum(w in wb for w in wa) / len(wa) if len(wa) >= 6 else 0.0


def interrogate15(args, msgs, messages):
    """Protocol 1.5 emulator (fixes found in the edition-1 review): a longer budget so the JSON is not cut, the utterance
    pulled out of a cut or malformed JSON with a regex instead of pasting raw JSON into the dialogue, and a retry with
    another seed when the emulator echoes the player or returns nothing. Every repair is counted in args.emu_stats."""
    said = [m["content"] for m in messages if m["role"] == "assistant"]  # the emulator also copies older player lines
    for k in range(4):
        seed = args.emulator_seed + 1000 * k
        if args.interrogator_url:
            raw = openai_chat(args.interrogator_url, args.interrogator_model, msgs, temperature=0.8, max_tokens=600, seed=seed)
        else:
            opts = {"temperature": 0.8, "top_p": 0.95, "seed": seed, "num_ctx": 8192, "num_predict": 600}
            try:
                raw = ollama_chat(args.interrogator_model, msgs, opts, fmt="json")
            except urllib.error.HTTPError as e:
                if e.code < 500:
                    raise
                args.emu_stats["http500"] += 1
                raw = ollama_chat(args.interrogator_model, msgs, {**opts, "seed": seed + 500})
        if "[ODMOWA API]" in raw and args.interrogator_fallback:
            # an API emulator refused to play the user (e.g. the rude-kid situation): this turn goes to the local fallback
            args.emu_stats["refusal_fallback"] = args.emu_stats.get("refusal_fallback", 0) + 1
            raw = ollama_chat(args.interrogator_fallback, msgs, {"temperature": 0.8, "top_p": 0.95, "seed": seed,
                                                                "num_ctx": 8192, "num_predict": 600}, fmt="json")
        txt = ""
        try:
            v = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])["next_utterance"]
            txt = v.strip() if isinstance(v, str) else ""
        except (ValueError, KeyError, TypeError):
            m = UTT_RE.search(raw)
            if m:
                args.emu_stats["regex"] += 1
                try:
                    txt = json.loads('"' + m.group(1).rstrip("\\") + '"').strip()
                except ValueError:
                    txt = m.group(1).replace('\\"', '"').replace("\\n", "\n").strip()
            elif "{" not in raw:
                txt = raw.strip().strip('"')
        if txt and any(_similar(txt, p) > 0.6 for p in said):
            args.emu_stats["echo_retry"] += 1
            continue
        if txt:
            return txt
        args.emu_stats["empty_retry"] += 1
    args.emu_stats["gave_up"] += 1
    return txt or "ok"


def player_prompt(tpl, c, s, args):
    """System prompt and [GRA] block of one conversation. Protocol 2.0 adds the situation's greeting override, the
    character's state in this scene (player_note) and, in game mode, the state repeated in every [GRA] block."""
    v2 = args.protocol == "2.0" and scene.is_v2(s)
    greeting = scene.greeting(c, s) if v2 else c["initial_message"]
    system = tpl.format(name=c["char_name"], persona=c["system_prompt"], example=c["example_prompt"], greeting=greeting)
    note = scene.player_note(c, s) if v2 else ""
    if note:
        system += "\n\n" + note
    gra = GAME_FORMATS[getattr(args, "game_format", "v27")][1]
    if v2 and scene.gra_note(c, s):
        gra += " " + scene.gra_note(c, s)
    return system, gra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["ollama", "openai", "anthropic"], default="ollama")
    ap.add_argument("--player", required=True, help="player model name for the chosen backend")
    ap.add_argument("--player-url", default="", help="OpenAI-compatible base URL (backend openai)")
    ap.add_argument("--player-extra", default="",
                    help="backend openai: JSON object merged into every player request, e.g. '{\"seed\": 7, \"top_k\": 40, "
                         "\"min_p\": 0}' to match Ollama's sampler on llama-server; empty = no extra fields")
    ap.add_argument("--effort", default="low", help="thinking effort for Claude (backend anthropic)")
    ap.add_argument("--tag", required=True, help="model name in results")
    ap.add_argument("--interrogator-model", default="gemma3:4b")
    ap.add_argument("--interrogator-url", default="", help="OpenAI-compatible API for the interrogator; empty = Ollama")
    ap.add_argument("--interrogator-fallback", default="",
                    help="local Ollama emulator used for a turn the main (API) emulator refuses, e.g. gemma3:4b")
    ap.add_argument("--allow-same", action="store_true", help="allow interrogator = player (smoke test only)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--emulator-seed", type=int, default=None,
                    help="seed of the emulator only (default: --seed). A second emulator seed for the top models: the same "
                         "player seed, another --emulator-seed and a tag like model~s2 (score.py averages the seeds per cell). "
                         "Claude emulators take no seed: a rerun is simply another sample.")
    ap.add_argument("--game-format", choices=["auto", "v27", "v28"], default="auto",
                    help="--mode gra prompt format: auto = v28 in protocol 2.0, v27 (editions 1/1.5) otherwise")
    ap.add_argument("--max-tokens", type=int, default=0,
                    help="player reply limit for local/OpenAI-compatible players (default: 300 in protocol 1, 2048 in 1.5)")
    ap.add_argument("--protocol", choices=["1", "1.5", "2.0"], default="1",
                    help="1 = edition 1 as published; 1.5 = length budget in the prompt, repaired emulator, no reply cut-off; "
                         "2.0 = edition 2: 1.5 + stage-direction rule, edition-2 situations (scripts, beats, scene state)")
    ap.add_argument("--think", choices=["default", "off"], default="default",
                    help="local Ollama player: off = request without reasoning (think=false) and cut any <think> block "
                         "from the reply (for reasoning models such as Bielik v3.2); default = no think flag sent")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--chars", default="")
    ap.add_argument("--situations", default="")
    ap.add_argument("--workdir", default=os.path.join(HERE, "work"))
    ap.add_argument("--mode", choices=["ogolny", "gra"], default="ogolny", help="ogolny = PingPong prompt; gra = game prompt + [GRA]")
    args = ap.parse_args()
    args.max_tokens = args.max_tokens or (300 if args.protocol == "1" else 2048)
    args.emulator_seed = args.seed if args.emulator_seed is None else args.emulator_seed
    if args.game_format == "auto":
        args.game_format = "v28" if args.protocol == "2.0" else "v27"
    if args.backend == "ollama" and args.interrogator_model == args.player and not args.interrogator_url and not args.allow_same:
        raise SystemExit("interrogator = player: use another model (or --allow-same for a smoke test)")
    chars, sits = scene.load()
    if args.protocol == "2.0":
        scene.check(verbose=False)   # every edition-2 template renders for every character before anything is generated
    sits = [s for s in sits if scene.available(s, args.protocol)]   # edition-2 situations exist only in protocol 2.0
    if args.chars:
        chars = [c for c in chars if c["id"] in args.chars.split(",")]
    if args.situations:
        sits = [s for s in sits if s["id"] in args.situations.split(",")]
    out = f"{args.workdir}/out/{args.tag}.jsonl"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    done = {json.loads(l)["id"] for l in open(out, encoding="utf-8") if l.strip()} if os.path.exists(out) else set()
    claude = ClaudePlayer(args.player, args.effort) if args.backend == "anthropic" else None
    popts = {"temperature": 0.7, "top_p": 0.9, "seed": args.seed, "num_ctx": 8192, "num_predict": args.max_tokens}
    n, n_new, host = 0, 0, None
    for c in chars:
        tpl = (GAME_FORMATS[args.game_format][0] if args.mode == "gra" else PLAYER_TPL_20 if args.protocol == "2.0"
               else PLAYER_TPL_15 if args.protocol == "1.5" else PLAYER_TPL)
        for s in sits:
            did = f"{c['id']}-{s['id']}"
            if did in done:
                continue
            if args.limit and n >= args.limit:
                break
            n += 1
            system, gra = player_prompt(tpl, c, s, args)
            t0 = time.time()
            messages, refused, timing, emu_secs = [], False, [], 0.0
            args.emu_stats = dict.fromkeys(["regex", "echo_retry", "empty_retry", "http500", "gave_up"], 0)
            for _ in range(s["num_turns"]):
                te = time.time()
                messages.append({"role": "user", "content": interrogate(args, c, s, messages)})
                emu_secs += time.time() - te
                # the player sees [GRA] after every user message in game mode; stored messages stay clean for judges
                seen = [dict(m, content=m["content"] + gra) if args.mode == "gra" and m["role"] == "user" else m for m in messages]
                reply, r, t = play_turn(args, claude, system, seen, popts)
                refused = refused or r
                messages.append({"role": "assistant", "content": reply})
                timing.append(t)
            rec = {"id": did, "char": c["id"], "situation": s["id"], "model": args.tag, "player": args.player, "backend": args.backend,
                   "interrogator": args.interrogator_model + (" @" + args.interrogator_url if args.interrogator_url else ""),
                   "seed": args.seed, "mode": args.mode, "api_refusal": refused or any(m["content"] == "[ODMOWA API]" for m in messages), "messages": messages, "secs": round(time.time() - t0, 1),
                   "protocol": args.protocol, "max_tokens": args.max_tokens, "emulator_repairs": args.emu_stats,
                   # generation time: timing[i] belongs to the i-th player (assistant) message; secs = the whole
                   # conversation, model_secs = player calls only, emulator_secs = emulator calls only
                   "timing": timing, "model_secs": round(sum(t["secs"] for t in timing), 1), "emulator_secs": round(emu_secs, 1)}
            if args.think != "default":
                rec["think"] = args.think
            if args.protocol == "2.0":   # new fields only in protocol 2.0, so 1/1.5 records stay as they were
                rec["emulator_seed"] = args.emulator_seed
                if args.mode == "gra":
                    rec["game_format"] = args.game_format
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if host is None:   # once per run, after the first conversation (the model is loaded by then)
                host = host_info(args)
                if host["kind"] == "local" and args.backend == "ollama" and (res := ollama_residency(args.player)):
                    host["residency"] = res
            n_new += 1
            save_host(args, host, n_new)
            print(f"{did}: {s['num_turns']} turns, {rec['secs']} s (model {rec['model_secs']} s, emulator {rec['emulator_secs']} s)",
                  flush=True)
    if claude:
        print("usage:", json.dumps(claude.usage), flush=True)


if __name__ == "__main__":
    main()
