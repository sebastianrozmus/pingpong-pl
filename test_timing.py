"""Testy pomiaru czasu generacji (run.py: timing, model_secs, emulator_secs, <tag>.host.json; score.py: tabela „czas generacji”).

    python3 -m unittest test_timing -v        (w katalogu pingpong-pl; bez sieci, bez GPU: backend podmieniony)
"""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import run
import score


def fake_post(url, body, headers=None, timeout=600, tries=6):
    if url.endswith("/api/show"):
        return {"details": {"quantization_level": "Q5_K_M", "parameter_size": "11.2B", "family": "llama", "format": "gguf"}}
    if url.endswith("/api/chat"):
        if body.get("format"):   # emulator
            return {"message": {"content": json.dumps({"next_utterance": "Dzień dobry, co słychać?"})},
                    "prompt_eval_count": 300, "eval_count": 12, "eval_duration": 100_000_000}
        return {"message": {"content": "Witaj, wędrowcze."}, "prompt_eval_count": 812, "eval_count": 40,
                "prompt_eval_duration": 200_000_000, "eval_duration": 800_000_000, "load_duration": 5_000_000}
    if url.endswith("/chat/completions"):
        return {"choices": [{"message": {"content": "Hej."}}], "usage": {"prompt_tokens": 500, "completion_tokens": 30},
                "timings": {"prompt_n": 480, "prompt_ms": 150.5, "predicted_n": 30, "predicted_ms": 600.0}}
    raise AssertionError(url)


class TestRunTiming(unittest.TestCase):
    def test_ollama_stats(self):
        st = {}
        with mock.patch.object(run, "post", fake_post):
            self.assertEqual(run.ollama_chat("m", [], {}, stats=st), "Witaj, wędrowcze.")
        self.assertEqual(st, {"prompt_eval_count": 812, "eval_count": 40, "prompt_eval_duration": 200_000_000,
                              "eval_duration": 800_000_000, "load_duration": 5_000_000})

    def test_llama_server_stats(self):
        st = {}
        with mock.patch.object(run, "post", fake_post):
            run.openai_chat("http://localhost:8080/v1", "m", [], stats=st, temperature=0.7)
        self.assertEqual(st["out_tok"], 30)
        self.assertEqual(st["eval_count"], 30)
        self.assertEqual(st["eval_duration"], 600_000_000)
        self.assertEqual(st["prompt_eval_duration"], 150_500_000)

    def test_zero_tokens_mean_unknown(self):
        # llm_proxy.py for Codex reports 0 tokens: not recorded as 0
        t = run.turn_timing(2.34567, {"prompt_eval_count": 0, "eval_count": 0})
        self.assertEqual(t, {"secs": 2.346})
        t = run.turn_timing(1.0, {"prompt_eval_count": 10, "eval_count": 5})
        self.assertEqual((t["in_tok"], t["out_tok"]), (10, 5))

    def test_is_local(self):
        ns = lambda **k: SimpleNamespace(**{"backend": "ollama", "player": "bielik", "player_url": "", **k})
        self.assertTrue(run.is_local(ns()))
        self.assertFalse(run.is_local(ns(player="claude-haiku-5-5")))
        self.assertFalse(run.is_local(ns(backend="anthropic", player="x")))
        self.assertTrue(run.is_local(ns(backend="openai", player_url="http://172.28.16.1:8080/v1")))
        self.assertFalse(run.is_local(ns(backend="openai", player_url="https://api.example.com/v1")))

    def test_api_host_has_no_hardware(self):
        info = run.host_info(SimpleNamespace(backend="anthropic", player="claude-opus-5-5", player_url=""))
        self.assertEqual((info["kind"], info["hardware"]), ("api", "API"))
        self.assertNotIn("gpu", info)

    def test_quant_from_name(self):
        args = SimpleNamespace(backend="openai", player="bielik-11b-v3.2-q5_k_m", player_url="http://localhost:9/v1")
        with mock.patch.object(run, "get_json", side_effect=OSError), mock.patch.object(run, "gpu_names", return_value=[]):
            info = run.host_info(args)
        self.assertEqual(info["quantization_level"], "Q5_K_M")
        self.assertEqual(info["hardware"], "CPU / unknown GPU")

    def test_main_smoke(self):
        """One short conversation end to end with a mocked Ollama: timing per player turn, totals, host file."""
        with tempfile.TemporaryDirectory() as wd:
            argv = ["run.py", "--backend", "ollama", "--player", "bielik-test", "--tag", "t", "--protocol", "1.5",
                    "--limit", "1", "--chars", "ludomir", "--situations", "anty_turing", "--workdir", wd]
            with mock.patch.object(run, "post", fake_post), mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(run, "gpu_names", return_value=["NVIDIA GeForce RTX 5090, 32607 MiB"]), \
                    mock.patch.object(run, "get_json", return_value={"models": [{"name": "bielik-test", "size": 10, "size_vram": 10}]}), \
                    mock.patch("builtins.print"):
                run.main()
            rec = json.loads(open(os.path.join(wd, "out", "t.jsonl"), encoding="utf-8").readline())
            n_player = sum(m["role"] == "assistant" for m in rec["messages"])
            self.assertEqual(len(rec["timing"]), n_player)
            self.assertEqual(rec["timing"][0]["eval_count"], 40)
            self.assertEqual(rec["timing"][0]["out_tok"], 40)
            self.assertIn("model_secs", rec)
            self.assertIn("emulator_secs", rec)
            self.assertLessEqual(rec["model_secs"] + rec["emulator_secs"], rec["secs"] + 0.2)
            host = json.load(open(os.path.join(wd, "out", "t.host.json"), encoding="utf-8"))
            self.assertEqual(len(host), 1)
            self.assertEqual(host[0]["quantization_level"], "Q5_K_M")
            self.assertEqual(host[0]["residency"], "100% GPU")
            self.assertEqual(host[0]["conversations"], 1)
            self.assertFalse(any(k in json.dumps(host) for k in ("http", "localhost", "/home", "C:\\")))
            # score.py reads it back
            st = score.timing_stats([rec], host)
            self.assertEqual(st["turns"], n_player)
            self.assertAlmostEqual(st["tps"], 50.0)
            self.assertIn("RTX 5090", st["hardware"])
            self.assertFalse(st["approx"])


class TestScoreTiming(unittest.TestCase):
    def test_percentiles(self):
        v = list(range(1, 11))
        self.assertEqual(score.pct(v, 0.9), 9)
        self.assertEqual(score.median(v), 5.5)
        self.assertIsNone(score.median([]))

    def test_old_record_only_conversation_time(self):
        st = score.timing_stats([{"backend": "anthropic", "player": "claude-opus-5-5", "secs": 68.1},
                                 {"backend": "anthropic", "player": "claude-opus-5-5", "secs": 70.1}])
        self.assertEqual((st["turns"], st["med"], st["hardware"]), (0, None, "API"))
        self.assertTrue(st["approx"])
        self.assertAlmostEqual(st["conv"], 69.1)

    def test_api_no_tps(self):
        recs = [{"backend": "ollama", "player": "gpt-6.2-sol", "secs": 30,
                 "timing": [{"secs": 2.0, "out_tok": 50, "eval_count": 50, "eval_duration": 10**9}]}]
        st = score.timing_stats(recs)
        self.assertIsNone(st["tps"])
        self.assertEqual(st["backend"], "API (llm_proxy)")

    def test_table_dash_for_old(self):
        with tempfile.TemporaryDirectory() as wd:
            os.makedirs(os.path.join(wd, "out"))
            with open(os.path.join(wd, "out", "old.jsonl"), "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"player": "bielik", "secs": 40.0, "messages": []}) + "\n")
            lines = score.timing_table(wd, ["old", "missing"])
        row = [l for l in lines if l.startswith("| old ")][0]
        self.assertIn("| — | — | — | — | — | ≈40 |", row)


if __name__ == "__main__":
    unittest.main()
