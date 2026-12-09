"""Cross-design for emulator bias (edition 2): does the user emulator favour players of its own family?

3 emulators from different families x 4 tested models x 4 four-turn situations x 8 characters = 384 conversations, general
mode, protocol 2.0. Analysis (after judging): player effect, emulator effect and the emulator x player-family interaction.
Decision rule fixed in advance (SYNTEZA.md): interaction above 0.10 points with an interval excluding zero -> balanced
rotation of emulators in edition 3; otherwise one emulator stays and the spread goes into the README as extra uncertainty.
The cross conversations must be judged in the SAME pool as the main edition-2 run (judges score relatively):
pass the cross tags to make_packets.py together with the main models (or --append them before any judging starts).

    python3 cross_design.py plan                       # design + cost estimate from the 1.5 conversations (no API calls)
    python3 cross_design.py plan --price gemini-flash=0.3/2.5 --gemini gemini-flash
    python3 cross_design.py commands                   # the run.py commands, printed only
    python3 cross_design.py run --yes                  # generate (PAID: Claude/GPT/Gemini players and emulators)

All emulators and API players go through llm_proxy.py (OLLAMA_URL), as in edition 1.5: claude-* -> Anthropic API,
gpt-* -> Codex CLI; gemini-* needs support in llm_proxy.py first.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

import scene

HERE = os.path.dirname(os.path.abspath(__file__))
SITUATIONS = ["anty_turing", "chamstwo", "targ", "wyjscie"]   # 4-turn, different kinds of pressure on the character
EMULATORS = {"claude-haiku-5-5": "anthropic", "gpt-6-luna": "openai", "GEMINI": "google"}
# tag -> (family, model name for run.py, think factor: hidden reasoning tokens per visible output token, an assumption)
PLAYERS = {
    "claude-opus-5-5": ("anthropic", "claude-opus-5-5", 0.5),
    "gpt-6.2-sol": ("openai", "gpt-6.2-sol", 1.0),
    "bielik-11b-v3.0": ("open", "bielik11v3", 0.0),
    "neuro-npc-run28-c2525": ("open-tuned", "neuro-npc-run28-c2525", 0.0),
}
# $ per 1M tokens (input, output). Codex CLI runs on subscription credits: no per-token price ("credits").
# Unknown prices stay None and are reported as token volumes; pass --price model=IN/OUT.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0),
          "claude-fable-5-2": (8.0, 40.0)}
VIA_CODEX = {"gpt-6-luna", "gpt-6.2-sol", "gpt-6.1-terra"}
JUDGES = [("gpt-6.2-sol", 1.0), ("claude-opus-5-5", 0.5)]   # (model, price factor: Claude judge runs on Batches = 50%)
EMU_THINK = 0.5      # emulator hidden reasoning per visible token (assumption; llm_proxy runs Claude at effort low)
JUDGE_THINK = 2.0    # judge reasoning per verdict token at effort medium (assumption)
VERDICT_TOKENS = 60 + 4 * 25   # one JSONL line for a 4-turn conversation


def tag(player, emu):
    return f"{player}~emu-{emu}"


def measure(ref_out, player, cpt):
    """Average user / player characters per turn and seconds per conversation in the 4 situations, from protocol-1.5 runs
    (emulator Haiku). Falls back to the pool average when the player has no reference file."""
    path = f"{ref_out}/{player}.jsonl"
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()] if os.path.exists(path) else []
    rows = [r for r in rows if r["situation"] in SITUATIONS]
    if not rows:
        return None
    u = [len(m["content"]) for r in rows for m in r["messages"] if m["role"] == "user"]
    a = [len(m["content"]) for r in rows for m in r["messages"] if m["role"] == "assistant"]
    return statistics.mean(u), statistics.mean(a), statistics.mean(r["secs"] for r in rows)


def estimate(args):
    chars, sits = scene.load()
    sit = {s["id"]: s for s in sits}
    import run   # prompt templates: the estimate uses the real prompt sizes
    card = statistics.mean(len(run.PLAYER_TPL_20.format(name=c["char_name"], persona=c["system_prompt"], example=c["example_prompt"],
                                                         greeting=c["initial_message"])) for c in chars)
    emu_fixed = statistics.mean(len(run.INTERROGATOR_USER.format(summary=c["summary"], situation=sit[s]["text"], history=""))
                                for c in chars for s in SITUATIONS)
    judge_card = statistics.mean(len(c["system_prompt"]) + len(c["initial_message"]) + 80 for c in chars)
    judge_prompt = len(open(f"{HERE}/prompts/judge-pl-2.md", encoding="utf-8").read())
    prices = dict(PRICES)
    for p in args.price:
        m, v = p.split("=")
        prices[m] = tuple(float(x) for x in v.split("/"))
    emus = [args.gemini if e == "GEMINI" else e for e in EMULATORS]
    n_conv = len(emus) * len(PLAYERS) * len(SITUATIONS) * len(chars)
    T = 4
    cost = lambda model, tin, tout, factor=1.0: (None if model in VIA_CODEX or model not in prices
                                                 else factor * (tin * prices[model][0] + tout * prices[model][1]) / 1e6)
    rows, totals = [], {"emulator": {}, "player": {}, "judge": {}}
    per_cell = len(SITUATIONS) * len(chars)
    hours = 0.0
    pool = [measure(args.ref_out, p, args.cpt) for p in PLAYERS]
    fallback = tuple(statistics.mean(x[i] for x in pool if x) for i in range(3))
    for p, (fam, model, think) in PLAYERS.items():
        U, A, secs = measure(args.ref_out, p, args.cpt) or fallback
        p_in = sum(card + U + (t - 1) * (U + A) for t in range(1, T + 1)) / args.cpt * per_cell * len(emus)
        p_out = T * A / args.cpt * (1 + think) * per_cell * len(emus)
        totals["player"][p] = (p_in, p_out, cost(model, p_in, p_out), fam)
        if fam.startswith("open"):
            hours += secs * per_cell * len(emus) / 3600
        for e in emus:
            e_in = sum(emu_fixed + (t - 1) * (U + A) for t in range(1, T + 1)) / args.cpt * per_cell
            e_out = T * (U + 40) / args.cpt * (1 + EMU_THINK) * per_cell
            i, o, _ = totals["emulator"].get(e, (0, 0, None))
            totals["emulator"][e] = (i + e_in, o + e_out, None)
            j_in = (judge_card + T * (U + A) + judge_prompt / args.packet) / args.cpt * per_cell
            j_out = VERDICT_TOKENS * (1 + JUDGE_THINK) * per_cell
            for jm, _ in JUDGES:
                i, o, _ = totals["judge"].get(jm, (0, 0, None))
                totals["judge"][jm] = (i + j_in, o + j_out, None)
    for e, (i, o, _) in totals["emulator"].items():
        totals["emulator"][e] = (i, o, cost(e, i, o))
    for jm, factor in JUDGES:
        i, o, _ = totals["judge"][jm]
        totals["judge"][jm] = (i, o, cost(jm, i, o, factor))
    out = [f"Cross-design: {len(emus)} emulators x {len(PLAYERS)} players x {len(SITUATIONS)} situations x {len(chars)} characters "
           f"= {n_conv} conversations ({n_conv * T} player turns), general mode, protocol 2.0.",
           f"Situations: {', '.join(SITUATIONS)}. Token estimate from {args.ref_out} (emulator Haiku, protocol 1.5), "
           f"{args.cpt} characters per token; hidden reasoning: players {', '.join(f'{p} x{1 + v[2]:.1f}' for p, v in PLAYERS.items())}, "
           f"emulators x{1 + EMU_THINK:.1f}, judges x{1 + JUDGE_THINK:.1f} (assumptions).", ""]
    grand, unknown = 0.0, []
    for part, label in (("emulator", "Emulator"), ("player", "Tested model"), ("judge", "Judge")):
        out += [f"| {label} | conversations | input Mtok | output Mtok | cost |", "|---|---|---|---|---|"]
        for m, v in totals[part].items():
            i, o, c = v[0], v[1], v[2]
            n = n_conv // len(totals[part]) if part != "judge" else n_conv
            if c is None:
                how = "credits (Codex CLI)" if m in VIA_CODEX else "local GPU" if part == "player" and v[3].startswith("open") else "price unknown"
                if how == "price unknown":
                    unknown.append(m)
            else:
                grand += c
                how = f"${c:.2f}" + (" (Batches -50%)" if part == "judge" and dict(JUDGES).get(m, 1) < 1 else "")
            out.append(f"| {m} | {n} | {i / 1e6:.2f} | {o / 1e6:.2f} | {how} |")
        out.append("")
    out.append(f"Known API cost: ${grand:.2f}" + (f" + {', '.join(unknown)} (pass --price)" if unknown else "") +
               f". Local players: ~{hours:.1f} GPU hours (seconds per conversation from the 1.5 runs). Codex CLI parts use credits.")
    out.append(f"Reusing the Haiku cells of the main run (same seed and protocol) would save a third: {n_conv - n_conv // len(emus)} new conversations.")
    return "\n".join(out)


def commands(args):
    emus = [args.gemini if e == "GEMINI" else e for e in EMULATORS]
    cmds = []
    for p, (fam, model, _) in PLAYERS.items():
        for e in emus:
            cmds.append([sys.executable, f"{HERE}/run.py", "--protocol", "2.0", "--backend", "ollama", "--player", model,
                         "--tag", tag(p, e), "--interrogator-model", e, "--interrogator-fallback", "gemma3:4b",
                         "--situations", ",".join(SITUATIONS), "--workdir", args.workdir, "--seed", str(args.seed)]
                        + (["--allow-same"] if model == e else []))
    return cmds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["plan", "commands", "run"])
    ap.add_argument("--gemini", default="GEMINI", help="Gemini emulator model name (to be decided; needs llm_proxy.py support)")
    ap.add_argument("--price", action="append", default=[], help="model=IN/OUT in $ per 1M tokens, e.g. gemini-flash=0.3/2.5")
    ap.add_argument("--ref-out", default=os.path.join(HERE, "work15", "out"), help="protocol-1.5 conversations for the estimate")
    ap.add_argument("--cpt", type=float, default=3.0, help="characters per token for Polish (assumption)")
    ap.add_argument("--packet", type=int, default=8, help="conversations per judge packet (prompt amortisation)")
    ap.add_argument("--workdir", default=os.path.join(HERE, "work2"), help="the MAIN edition-2 workdir (same judge pool)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--yes", action="store_true", help="run: confirm that this spends money")
    a = ap.parse_args()
    if a.action == "plan":
        print(estimate(a))
        return
    cmds = commands(a)
    if a.action == "commands" or not a.yes:
        if a.action == "run":
            print("run needs --yes (paid API calls); the commands would be:\n")
        for c in cmds:
            print(" ".join(c))
        print("\nthen judge together with the main pool:\n  python3 make_packets.py --workdir", a.workdir,
              "--models <main models>," + ",".join(tag(p, e) for p in PLAYERS for e in
                                                   [a.gemini if x == "GEMINI" else x for x in EMULATORS]))
        return
    if "GEMINI" in " ".join(" ".join(c) for c in cmds):
        raise SystemExit("set --gemini <model> (and add gemini-* to llm_proxy.py) before running")
    for c in cmds:
        print(" ".join(c), flush=True)
        subprocess.run(c, check=True)


if __name__ == "__main__":
    main()
