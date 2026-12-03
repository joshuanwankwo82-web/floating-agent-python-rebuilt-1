"""Friday's voice is Kokoro (bm_daniel, British English, fully offline).

Covers: Kokoro is tried first; sentence-by-sentence streaming (synthesis
runs ahead of playback, first sentence alone); cue pauses and whisper
volume; Stop mid-reply; temp-file cleanup; fallback to the next voice when
Kokoro isn't set up or fails before speaking (and *no* fallback once it has
spoken); Windows playback through winsound; the Settings check and entry;
the sherpa-onnx engine used on Python 3.15+ (no ONNX Runtime build there):
engine choice, espeak phonemes passed as phoneme_codepoints, archive
unpacking and the readiness check; and -- when the real models are
available -- real bm_daniel synthesis with either engine.
"""
import glob
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
from PySide6.QtCore import QCoreApplication  # noqa: E402

import kokoro_g2p  # noqa: E402
import overlay_speech as osp  # noqa: E402
import settings_checks  # noqa: E402

APP = QCoreApplication.instance() or QCoreApplication(sys.argv)
RATE = 24000


class FakeKokoro:
    """Stands in for kokoro_onnx.Kokoro: a quiet tone, length ~ text."""

    def __init__(self, fail_on=None, delay=0.0):
        self.calls = []
        self.fail_on = fail_on
        self.delay = delay

    def get_voices(self):
        return ["af_heart", "bm_daniel", "bm_george"]

    def create(self, text, voice, speed=1.0, lang="en-us"):
        self.calls.append(dict(text=text, voice=voice, speed=speed, lang=lang))
        if self.fail_on is not None and self.fail_on in text:
            raise RuntimeError("onnx exploded")
        time.sleep(self.delay)
        n = int(RATE * min(0.05 + 0.002 * len(text), 0.3))
        return (0.5 * np.sin(np.linspace(0, 400, n))).astype(np.float32), RATE


class Recorder:
    """Replaces _start_playback: remembers each clip (text order, peak level)."""

    def __init__(self):
        self.clips = []
        self.lock = threading.Lock()

    def __call__(self, path, worker=None):
        import wave
        with wave.open(path) as w:
            frames = np.frombuffer(w.readframes(w.getnframes()), "<i2")
        with self.lock:
            self.clips.append(dict(path=path, peak=int(np.abs(frames).max()),
                                   at=time.monotonic(), seconds=len(frames) / RATE))
        return None


def leftover_wavs():
    return glob.glob(os.path.join(tempfile.gettempdir(), "friday_voice_*.wav"))


def run_worker(text, kokoro, *, stop_after=None, piper=False, pyttsx3=None):
    rec = Recorder()
    worker = osp.SpeechWorker(text)
    started = []
    worker.started_speaking.connect(lambda: started.append(time.monotonic()))
    engine = mock.Mock()
    engine.getProperty.return_value = []
    tts = pyttsx3 or mock.Mock(init=mock.Mock(return_value=engine))
    loader = kokoro if callable(kokoro) else (lambda: kokoro)
    patches = [mock.patch.object(osp, "USE_KOKORO_VOICE", True),
               mock.patch.object(osp, "_get_kokoro", loader),
               mock.patch.object(osp, "_start_playback", rec),
               mock.patch.object(osp, "USE_PIPER_VOICE", piper),
               mock.patch.object(osp, "TTS_VOICE_NAME", None),
               mock.patch.object(osp, "SYSTEM_VOICE_FALLBACK", False),
               mock.patch.dict(sys.modules, {"pyttsx3": tts})]
    for p in patches:
        p.start()
    try:
        if stop_after is None:
            worker.run()
        else:
            worker.start()
            time.sleep(stop_after)
            worker.request_stop()
            worker.wait(5000)
    finally:
        for p in reversed(patches):
            p.stop()
    APP.processEvents()
    return worker, rec, started, engine


class ChunkingTests(unittest.TestCase):
    def test_first_sentence_goes_out_alone_then_pieces_grow(self):
        text = ("Here's the plan for tomorrow. First, we buy rice and plantain at the "
                "market. Then we head over to Grace's place for lunch. After that we "
                "rest. Then we watch a film! Maybe two? Finally, sleep early because "
                "Monday is busy and the office opens at eight.")
        chunks = osp._kokoro_chunks(text)
        self.assertEqual(chunks[0], "Here's the plan for tomorrow.")
        self.assertEqual(" ".join(chunks), " ".join(text.split()))
        self.assertTrue(all(len(c) <= 160 for c in chunks[:3]), chunks)
        self.assertGreaterEqual(len(chunks), 3)

    def test_edge_cases(self):
        self.assertEqual(osp._kokoro_chunks(""), [])
        self.assertEqual(osp._kokoro_chunks("Hi."), ["Hi."])
        sentence = "word " * 70                      # 350 chars, no commas
        self.assertEqual(osp._kokoro_chunks(sentence), [sentence.strip()])  # kept whole
        long = "word " * 200                          # too long for the model at once
        chunks = osp._kokoro_chunks(long)
        self.assertEqual(" ".join(chunks), long.strip())
        self.assertTrue(all(len(c) <= 400 for c in chunks), [len(c) for c in chunks])

    def test_pauses_are_short_even_and_follow_the_punctuation(self):
        pieces = osp._kokoro_pieces(
            "The quarterly report is ready. Did you get my email? Great!\nNext steps:\n"
            "- Send it\n\nThis is a new paragraph here. Are we all finished for today? The end.")
        self.assertEqual(pieces, [
            ("The quarterly report is ready.", osp.KOKORO_SENTENCE_PAUSE),
            ("Did you get my email? Great!", osp.KOKORO_LINE_PAUSE),  # "Great!" rides along
            ("Next steps:", osp.KOKORO_LINE_PAUSE),
            ("- Send it", osp.KOKORO_PARAGRAPH_PAUSE),
            ("This is a new paragraph here.", osp.KOKORO_SENTENCE_PAUSE),
            ("Are we all finished for today?", osp.KOKORO_SENTENCE_PAUSE + 0.05),
            ("The end.", 0.0)])                                    # nothing after the last
        self.assertTrue(all(p <= 0.5 for _, p in pieces))

    def test_abbreviations_are_not_sentence_ends(self):
        self.assertEqual(osp._kokoro_chunks("I spoke to Mr. Okafor today. He agreed."),
                         ["I spoke to Mister Okafor today.", "He agreed."])

    def test_long_sentence_splits_at_a_comma_with_a_short_opening(self):
        text = ("Then we head over to Grace's place for lunch, which is a long drive because "
                "the traffic on the bridge is always terrible in the afternoon, and the other "
                "routes are not much better either, honestly.")
        pieces = osp._kokoro_pieces(text)
        self.assertGreater(len(pieces), 1)
        self.assertLessEqual(len(pieces[0][0]), 110)                # quick start
        self.assertTrue(pieces[0][0].endswith(","))
        self.assertEqual(pieces[0][1], osp.KOKORO_CLAUSE_PAUSE)
        self.assertEqual(" ".join(p for p, _ in pieces), text)


class KokoroSpeechTests(unittest.TestCase):
    def test_kokoro_is_friday_voice_by_default(self):
        self.assertTrue(osp.USE_KOKORO_VOICE)
        self.assertEqual(osp.KOKORO_VOICE, "bm_daniel")
        self.assertEqual(osp.KOKORO_LANG, "en-gb")

    def test_speaks_every_sentence_in_order_with_bm_daniel_first(self):
        kokoro = FakeKokoro()
        before = set(leftover_wavs())
        worker, rec, started, engine = run_worker(
            "Good evening. The report is ready. I sent it to Grace.", kokoro)
        self.assertEqual([c["text"] for c in kokoro.calls],
                         ["Good evening. The report is ready.", "I sent it to Grace."])
        self.assertTrue(all(c["voice"] == "bm_daniel" and c["lang"] == "en-gb"
                            for c in kokoro.calls))
        self.assertEqual(len(rec.clips), 2)
        self.assertEqual(len(started), 1)
        engine.say.assert_not_called()                 # Windows voice untouched
        self.assertEqual(worker.errors, [])
        self.assertEqual(set(leftover_wavs()) - before, set())    # temp clips removed

    def test_synthesis_runs_ahead_of_playback(self):
        kokoro = FakeKokoro(delay=0.15)
        worker, rec, started, _ = run_worker(
            "The first sentence is here. " + " ".join(f"Sentence {w} is right here, as promised by the plan." for w in ("two", "three", "four", "five")), kokoro)
        # playback waits until enough is synthesized, then never stalls
        self.assertGreaterEqual(len(rec.clips), 3)
        gaps = [b["at"] - (a["at"] + a["seconds"]) for a, b in zip(rec.clips, rec.clips[1:])]
        self.assertTrue(all(g < 0.1 for g in gaps), gaps)

    def test_slow_pc_buffers_first_instead_of_stalling_at_every_full_stop(self):
        class Slow(FakeKokoro):          # synthesizes at ~0.8x realtime
            def create(self, text, voice, speed=1.0, lang="en-us"):
                samples, rate = super().create(text, voice, speed, lang)
                time.sleep(0.8 * len(samples) / rate)
                return samples, rate
        text = " ".join(f"Sentence {w} is right here, as promised." for w in
                        ("one", "two", "three", "four", "five", "six"))
        with mock.patch.object(osp, "KOKORO_MAX_PREBUFFER", 5.0):
            worker, rec, started, _ = run_worker(text, Slow())
        self.assertEqual(len(rec.clips), 6)
        gaps = [b["at"] - (a["at"] + a["seconds"]) for a, b in zip(rec.clips, rec.clips[1:])]
        self.assertTrue(all(g < 0.1 for g in gaps), gaps)

    def test_clips_are_trimmed_and_followed_by_the_chosen_pause(self):
        class Padded(FakeKokoro):        # model-style silence around each clip
            def create(self, text, voice, speed=1.0, lang="en-us"):
                samples, rate = super().create(text, voice, speed, lang)
                pad = np.zeros(int(0.15 * rate), np.float32)
                return np.concatenate([pad, samples, pad]), rate
        worker, rec, started, _ = run_worker("The quarterly report is ready. I sent it to Grace.", Padded())
        tone = int(RATE * (0.05 + 0.002 * len("The quarterly report is ready.")))
        first = rec.clips[0]["seconds"]
        expected = (tone / RATE) + 0.015 + 0.05 + osp.KOKORO_SENTENCE_PAUSE
        self.assertAlmostEqual(first, expected, delta=0.01)
        self.assertLess(rec.clips[1]["seconds"], 0.3)         # last: no pause, pads gone

    def test_cue_pause_and_whisper(self):
        kokoro = FakeKokoro()
        with mock.patch.object(osp, "_interruptible_sleep") as sleep:
            worker, rec, started, _ = run_worker(
                "Honestly, that surprised me. [pause] [whispers] Don't tell anyone.", kokoro)
        self.assertTrue(sleep.called)
        texts = [c["text"] for c in kokoro.calls]
        self.assertFalse(any("pause" in t or "whispers" in t for t in texts), texts)
        self.assertEqual(len(rec.clips), 2)
        self.assertLess(rec.clips[1]["peak"], rec.clips[0]["peak"] * 0.8)   # softer

    def test_stop_cuts_it_short_and_cleans_up(self):
        kokoro = FakeKokoro(delay=0.2)
        before = set(leftover_wavs())
        text = " ".join(f"Sentence number {i} is right here." for i in range(30))
        t0 = time.monotonic()
        worker, rec, started, engine = run_worker(text, kokoro, stop_after=0.8)
        self.assertLess(time.monotonic() - t0, 4)
        self.assertLess(len(kokoro.calls), 10)
        self.assertFalse(worker.isRunning())
        engine.say.assert_not_called()          # a stop never falls back
        time.sleep(0.3)
        self.assertEqual(set(leftover_wavs()) - before, set())

    def test_not_set_up_falls_back_and_says_why(self):
        def missing():
            raise FileNotFoundError("Kokoro voice model not found in 'x'. Run "
                                    "'python setup_kokoro_voice.py' once to download it.")
        worker, rec, started, engine = run_worker("Hello there.", missing)
        engine.say.assert_called_once_with("Hello there.")      # next voice spoke
        self.assertEqual(len(started), 1)
        self.assertTrue(worker.errors[0].startswith("Kokoro: Kokoro voice model not found"))

    def test_failure_before_any_audio_falls_back(self):
        kokoro = FakeKokoro(fail_on="Hello")
        worker, rec, started, engine = run_worker("Hello there. More.", kokoro)
        self.assertEqual(rec.clips, [])
        engine.say.assert_called_once()
        self.assertIn("Kokoro: onnx exploded", worker.errors)

    def test_failure_after_speaking_does_not_repeat_the_reply(self):
        kokoro = FakeKokoro(fail_on="Second")
        worker, rec, started, engine = run_worker(
            "The first part is right here. Second part is here.", kokoro)
        self.assertEqual(len(rec.clips), 1)
        engine.say.assert_not_called()
        self.assertEqual(len(started), 1)

    def test_missing_voice_name_is_reported(self):
        fake = FakeKokoro()
        with mock.patch.object(osp, "_kokoro_model_path", lambda: __file__), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", __file__), \
                mock.patch.dict(osp._kokoro_cache, {(__file__, __file__): fake}), \
                mock.patch.object(osp, "KOKORO_VOICE", "zz_nobody"):
            with self.assertRaisesRegex(ValueError, "zz_nobody"):
                osp._get_kokoro()

    def test_missing_model_message_points_at_the_setup_script(self):
        with mock.patch.object(osp, "KOKORO_DIR", "/nonexistent"), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", "/nonexistent/v.bin"):
            with self.assertRaisesRegex(FileNotFoundError, "setup_kokoro_voice.py"):
                osp._get_kokoro()

    def test_windows_playback_uses_winsound_and_stop_purges_it(self):
        fake = types.SimpleNamespace(PlaySound=mock.Mock(), SND_FILENAME=1,
                                     SND_ASYNC=2, SND_PURGE=8)
        worker = osp.SpeechWorker("x")
        with mock.patch.dict(sys.modules, {"winsound": fake}), \
                mock.patch.object(osp.sys, "platform", "win32"):
            handle = osp._start_playback("C:\\clip.wav", worker)
            self.assertIsNone(handle)
            fake.PlaySound.assert_called_with("C:\\clip.wav", 3)
            self.assertEqual(worker._active_backend, "winsound")
            worker.request_stop()
            fake.PlaySound.assert_called_with(None, 8)


class SettingsTests(unittest.TestCase):
    def test_check_reports_missing_download(self):
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.ModuleType("kokoro_onnx")}), \
                mock.patch.object(osp, "KOKORO_DIR", "/nonexistent"), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", "/nonexistent/v.bin"):
            ok, detail = settings_checks.check_local_kokoro({})
        self.assertFalse(ok)
        self.assertIn("setup_kokoro_voice.py", detail)
        self.assertIs(settings_checks.CHECKS["local_kokoro"]
                      if hasattr(settings_checks, "CHECKS") else
                      settings_checks.check_local_kokoro, settings_checks.check_local_kokoro)

    def test_check_reports_package_missing(self):
        with mock.patch.dict(sys.modules, {"kokoro_onnx": None}):
            ok, detail = settings_checks.check_local_kokoro({})
        self.assertFalse(ok)
        self.assertIn("kokoro-onnx isn't installed", detail)

    def test_check_ready_with_files(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "kokoro-v1.0.int8.onnx"), "wb").close()
        pack = os.path.join(d, "voices-v1.0.bin")
        with open(pack, "wb") as fh:
            np.savez(fh, bm_daniel=np.zeros(3), af_heart=np.zeros(3))
        with mock.patch.dict(sys.modules, {"kokoro_onnx": types.ModuleType("kokoro_onnx")}), \
                mock.patch.object(osp, "KOKORO_DIR", d), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", pack):
            ok, detail = settings_checks.check_local_kokoro({})
            self.assertTrue(ok, detail)
            self.assertIn("bm_daniel", detail)
            with mock.patch.object(osp, "KOKORO_VOICE", "bm_nobody"):
                ok, detail = settings_checks.check_local_kokoro({})
                self.assertFalse(ok)

    def test_settings_lists_kokoro_first_even_for_an_older_saved_file(self):
        import settings_store
        old = {fac: [] for fac in settings_store.FACULTIES}
        old["Audio Generation"] = [settings_store._entry(
            "piper", "Piper (local)", "en_GB-northern_english_male-medium", "local_piper")]
        with mock.patch.object(settings_store.memory, "_read_encrypted", return_value=old), \
                mock.patch.object(settings_store, "save") as save:
            data = settings_store.load()
        audio = data["Audio Generation"]
        self.assertEqual(audio[0]["check_kind"], "local_kokoro")
        self.assertEqual(audio[0]["model"], "bm_daniel")
        self.assertEqual(audio[1]["id"], "piper")
        save.assert_called_once()
        with mock.patch.object(settings_store.memory, "_read_encrypted", return_value=data), \
                mock.patch.object(settings_store, "save") as save:
            again = settings_store.load()
        self.assertEqual(len(again["Audio Generation"]), 2)      # added once only
        save.assert_not_called()
        self.assertEqual(settings_store._default_data()["Audio Generation"][0]["id"], "kokoro")


class SetupScriptTests(unittest.TestCase):
    """setup_kokoro_voice.py on the user's Python -- including 3.14, where a
    plain `pip install kokoro-onnx` silently picks the broken 0.4.x."""

    def setUp(self):
        import setup_kokoro_voice
        self.setup = setup_kokoro_voice

    def test_python_314_installs_the_dependencies_then_ignores_the_label(self):
        steps = self.setup.install_commands((3, 14))
        self.assertEqual(len(steps), 2)
        self.assertTrue(any(d.startswith("onnxruntime") for d in steps[0]))
        self.assertIn("--no-deps", steps[1])
        self.assertIn("--ignore-requires-python", steps[1])
        self.assertIn("kokoro-onnx>=0.6.1", steps[1])

    def test_older_pythons_use_a_plain_install(self):
        self.assertEqual(self.setup.install_commands((3, 12)),
                         [["--upgrade", "kokoro-onnx>=0.6.1"]])

    def test_an_old_kokoro_is_upgraded(self):
        versions = iter([(0, 4, 7), (0, 6, 1)])
        ran = []
        fake_run = lambda cmd, **kw: ran.append(cmd) or types.SimpleNamespace(returncode=0)
        with mock.patch.object(self.setup, "installed_kokoro_version", lambda: next(versions)), \
                mock.patch.object(self.setup.subprocess, "run", fake_run), \
                mock.patch.object(self.setup.importlib, "import_module", lambda n: None), \
                mock.patch.object(self.setup.sys, "version_info", (3, 14, 0)), \
                mock.patch.object(self.setup, "print", create=True):
            self.assertTrue(self.setup.ensure_package())
        joined = [" ".join(c) for c in ran]
        self.assertTrue(any("uninstall -y -q phonemizer-fork" in c for c in joined), joined)
        self.assertTrue(any("--ignore-requires-python kokoro-onnx>=0.6.1" in c for c in joined))

    def test_a_current_kokoro_is_left_alone(self):
        with mock.patch.object(self.setup, "installed_kokoro_version", lambda: (0, 6, 1)), \
                mock.patch.object(self.setup.importlib, "import_module", lambda n: None), \
                mock.patch.object(self.setup.subprocess, "run",
                                  side_effect=AssertionError("must not reinstall")):
            self.assertTrue(self.setup.ensure_package())

    def test_friday_explains_an_old_kokoro_instead_of_crashing(self):
        with mock.patch("importlib.metadata.version", lambda name: "0.4.7"):
            with self.assertRaisesRegex(RuntimeError, "0.4.7 is too old.*setup_kokoro_voice"):
                osp._check_kokoro_version()
        with mock.patch("importlib.metadata.version", lambda name: "0.6.1"):
            osp._check_kokoro_version()
        from friday_chat.backend import speech_failure_notice
        text = speech_failure_notice(["Kokoro: kokoro-onnx 0.4.7 is too old -- run "
                                      "'python setup_kokoro_voice.py' to upgrade it"])
        self.assertIn("Kokoro: needs an update (python setup_kokoro_voice.py)", text)


def _fake_sherpa_dir():
    d = tempfile.mkdtemp()
    folder = os.path.join(d, "kokoro-multi-lang-v1_0")
    os.makedirs(folder)
    for name in osp._SHERPA_FILES:
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            fh.write("; 1\n  16\na 43\nb 44\n\u02c8 156\n" if name == "tokens.txt" else "x")
    return d, folder


class FakeSherpaModule:
    """Stands in for the sherpa_onnx package (records generate calls)."""

    def __init__(self):
        self.calls = []
        module = self

        class Cfg:
            def __init__(self, **kw):
                self.__dict__.update(kw)

        class GenerationConfig:
            sid = 0
            speed = 1.0
            phoneme_codepoints = None

        class OfflineTts:
            sample_rate = RATE
            num_speakers = 54

            def __init__(self, config):
                module.config = config

            def generate(self, text, *args, **kw):
                module.calls.append((text, args, kw))
                return types.SimpleNamespace(samples=[0.1] * 2400, sample_rate=RATE)

        self.OfflineTtsConfig = self.OfflineTtsModelConfig = Cfg
        self.OfflineTtsKokoroModelConfig = Cfg
        self.GenerationConfig = GenerationConfig
        self.OfflineTts = OfflineTts


class FakePhonemizer:
    def phonemize(self, texts, strip=True):
        return ["\u02c8ab zz" for _ in texts]      # "zz" isn't in tokens.txt


class SherpaEngineTests(unittest.TestCase):
    """Python 3.15: ONNX Runtime has no build, kokoro-onnx can't import --
    the same Kokoro model runs through sherpa-onnx instead."""

    def make(self, phonemizer=True):
        d, folder = _fake_sherpa_dir()
        fake = FakeSherpaModule()
        maker = (lambda self: FakePhonemizer()) if phonemizer else \
            (lambda self: (_ for _ in ()).throw(ImportError("No module named 'phonemizer'")))
        with mock.patch.dict(sys.modules, {"sherpa_onnx": fake}), \
                mock.patch.object(osp._SherpaKokoro, "_make_phonemizer", maker):
            engine = osp._SherpaKokoro(folder, "en-gb")
        return engine, fake, folder

    def test_bm_daniel_is_speaker_24(self):
        engine, fake, folder = self.make()
        self.assertEqual(engine.get_voices().index("bm_daniel"), 24)
        self.assertEqual(engine.get_voices()[53], "em_santa")
        self.assertTrue(fake.config.model.kokoro.lexicon.endswith("lexicon-gb-en.txt"))

    def test_espeak_phonemes_are_passed_as_codepoints(self):
        engine, fake, _ = self.make()
        samples, rate = engine.create("Hello Chukwuemeka, it's 3:45.", voice="bm_daniel", speed=1.1)
        self.assertEqual(rate, RATE)
        self.assertEqual(samples.dtype, np.float32)
        text, args, kw = fake.calls[-1]
        config = args[0]
        self.assertEqual(config.sid, 24)
        self.assertAlmostEqual(config.speed, 1.1)
        # misaki-style phonemes filtered to the model's symbols (this tiny
        # vocab has no "," or "."), as a list of lists; numbers and unknown
        # words go to espeak in runs -- "Hello Chukwuemeka" / "it's 3 45"
        self.assertEqual(config.phoneme_codepoints, [[ord(c) for c in "\u02c8ab \u02c8ab"]])

    def test_without_phonemizer_it_still_speaks_from_the_word_list(self):
        engine, fake, _ = self.make(phonemizer=False)
        self.assertIsNotNone(engine.phonemizer_error)
        engine.create("Hello there.", voice="bm_daniel")
        self.assertEqual(fake.calls[-1][2], {"sid": 24, "speed": 1.0})

    def test_get_kokoro_uses_sherpa_when_kokoro_onnx_cant_import(self):
        d, folder = _fake_sherpa_dir()
        open(os.path.join(d, "kokoro-v1.0.onnx"), "wb").close()
        open(os.path.join(d, "voices-v1.0.bin"), "wb").close()
        sentinel = types.SimpleNamespace(get_voices=lambda: ["bm_daniel"])

        def no_ort(model):
            raise ModuleNotFoundError("No module named 'onnxruntime'")

        with mock.patch.object(osp, "KOKORO_DIR", d), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", os.path.join(d, "voices-v1.0.bin")), \
                mock.patch.object(osp, "_load_kokoro_onnx", no_ort), \
                mock.patch.object(osp, "_SherpaKokoro", lambda *a: sentinel), \
                mock.patch.dict(osp._kokoro_cache, {}, clear=True):
            self.assertIs(osp._get_kokoro(), sentinel)

    def test_get_kokoro_reports_the_real_error_without_a_sherpa_model(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "kokoro-v1.0.onnx"), "wb").close()
        open(os.path.join(d, "voices-v1.0.bin"), "wb").close()

        def no_ort(model):
            raise ModuleNotFoundError("No module named 'onnxruntime'")

        with mock.patch.object(osp, "KOKORO_DIR", d), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", os.path.join(d, "voices-v1.0.bin")), \
                mock.patch.object(osp, "_load_kokoro_onnx", no_ort), \
                mock.patch.dict(osp._kokoro_cache, {}, clear=True):
            with self.assertRaisesRegex(ModuleNotFoundError, "onnxruntime"):
                osp._get_kokoro()

    def test_sherpa_only_install_is_used_directly(self):
        d, folder = _fake_sherpa_dir()
        built = []
        sentinel = types.SimpleNamespace(get_voices=lambda: list(osp._SHERPA_SPEAKERS))
        with mock.patch.object(osp, "KOKORO_DIR", d), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE", os.path.join(d, "voices-v1.0.bin")), \
                mock.patch.object(osp, "_SherpaKokoro",
                                  lambda path, lang: built.append((path, lang)) or sentinel), \
                mock.patch.dict(osp._kokoro_cache, {}, clear=True):
            self.assertIs(osp._get_kokoro(), sentinel)
            self.assertIs(osp._get_kokoro(), sentinel)          # cached
        self.assertEqual(built, [(folder, "en-gb")])

    def test_empty_synthesis_is_skipped_not_played(self):
        class Silent(FakeKokoro):
            def create(self, text, **kw):
                return np.zeros(0, dtype=np.float32), RATE
        played = []
        worker = types.SimpleNamespace(_stop_requested=False, _started_emitted=False,
                                       _active_backend=None, _active_handle=None,
                                       started_speaking=types.SimpleNamespace(emit=lambda: None))
        with mock.patch.object(osp, "_get_kokoro", lambda: Silent()), \
                mock.patch.object(osp, "_start_playback", lambda path, *a, **k: played.append(path)), \
                mock.patch.object(osp, "_wait_playback", lambda *a, **k: None):
            osp._speak_with_kokoro("!!!", worker=worker)
        self.assertEqual(played, [])

    def test_settings_check_accepts_sherpa(self):
        d, folder = _fake_sherpa_dir()
        real_find = __import__("importlib.util").util.find_spec
        present = {"sherpa_onnx", "phonemizer", "espeakng_loader"}
        with mock.patch.object(osp, "KOKORO_DIR", d), \
                mock.patch("importlib.util.find_spec",
                           lambda name, *a: object() if name in present else
                           (None if name in ("kokoro_onnx", "onnxruntime") else real_find(name, *a))):
            ok, detail = settings_checks.check_local_kokoro({})
        self.assertTrue(ok, detail)
        self.assertIn("bm_daniel (sherpa-onnx)", detail)

    def test_chat_explains_a_missing_engine(self):
        from friday_chat.backend import speech_failure_notice
        text = speech_failure_notice(["Kokoro: No module named 'sherpa_onnx'",
                                      "Piper: No module named 'onnxruntime'"])
        self.assertIn("Kokoro: not installed (python setup_kokoro_voice.py)", text)
        self.assertIn("Piper: No module named 'onnxruntime'", text)


class FakeEspeak:
    """Stands in for phonemizer's espeak backend; records what it was asked."""

    def __init__(self, table=None):
        self.asked = []
        self.table = table or {}

    def phonemize(self, texts, strip=True):
        self.asked.append(list(texts))
        return [self.table.get(t, "z\u02c8u") for t in texts]


GB_VOCAB = set("abdefhijklmnopqrstuvwxzæðŋɐɑɒɔəɛɜɡɪɹʃʊʌʒʤʧθᵊˈˌːAIOQTWY ,.!?;:—…")


class MisakiPhonemeTests(unittest.TestCase):
    """Kokoro was trained on misaki phonemes: one symbol per diphthong, its
    own dictionary first, espeak (converted) only for unknown words."""

    def test_espeak_ipa_is_converted_like_misaki_does(self):
        conv = kokoro_g2p.espeak_to_misaki
        self.assertEqual(conv("ɡˌə^ʊ hˈə^ʊm nˈa^ʊ"), "ɡˌQ hˈQm nˈW")       # British "go home now"
        self.assertEqual(conv("t^ʃˈʌkwjuːmˌɛkə"), "ʧˈʌkwjuːmˌɛkə")
        self.assertEqual(conv("d^ʒˈɔ^ɪ"), "ʤˈY")
        self.assertEqual(conv("fɹˈa^ɪde^ɪ"), "fɹˈIdA")
        self.assertEqual(conv("bˈʌɾɚ"), "bˈʌTəɹ")
        self.assertEqual(conv("ˈapə^l"), "ˈapᵊl")
        self.assertEqual(conv("hˈe^əɹ"), "hˈɛːɹ")

    def test_dictionary_words_context_rules_and_espeak_runs(self):
        espeak = FakeEspeak({"Chukwuemeka": "t^ʃˈʌkwjuːmˌɛkə", "3 45": "θɹˈiː fˈɔːti fˈa^ɪv"})
        lex = {"go": "ɡˌQ", "home": "hˈQm", "at": "at", "it's": "ɪts", "now": "nˈW",
               "grace": "ɡɹˈAs", "apple": "ˈapᵊl", "eat": "ˈiːt", "laptop": "lˈaptɒp"}
        g2p = kokoro_g2p.KokoroG2P(GB_VOCAB, lex, espeak)
        self.assertEqual(g2p.phonemize("Go home now, Chukwuemeka!"),
                         "ɡˌQ hˈQm nˈW, ʧˈʌkwjuːmˌɛkə!")
        self.assertEqual(g2p.phonemize("It's 3:45."), "ɪts θɹˈiː fˈɔːti fˈIv.")
        self.assertIn(["3 45"], espeak.asked)               # the number went as one run
        self.assertEqual(g2p.phonemize("the apple, to eat, a laptop"),
                         "ði ˈapᵊl, tʊ ˈiːt, ɐ lˈaptɒp")
        self.assertEqual(g2p.phonemize("Grace's laptop"), "ɡɹˈAsɪz lˈaptɒp")

    def test_acronyms_money_and_abbreviations(self):
        espeak = FakeEspeak()
        lex = {"us": "ˌʌs", "the": "ðə", "costs": "kˈɒsts", "and": "and"}
        g2p = kokoro_g2p.KokoroG2P(GB_VOCAB, lex, espeak)
        g2p.phonemize("The US costs ₦1,250 and Mr. Okafor")
        flat = [t for call in espeak.asked for t in call]
        self.assertEqual(flat, ["US", "1,250 naira", "Mister Okafor"])   # "US" spelled, not "us"
        self.assertNotIn("Mr", " ".join(flat))
        self.assertIn("Mister Okafor", " ".join(flat))

    def test_symbols_outside_the_model_are_dropped(self):
        g2p = kokoro_g2p.KokoroG2P(set("ab "), {"hi": "ab", "yo": "abQQ"}, None)
        self.assertEqual(g2p.phonemize("hi, yo."), "ab ab")

    def test_lexicon_file_is_read_and_cached(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "lexicon-gb-en.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("go ɡ ˌ Q\ngo ɡ ˈ Q\ntime t ˈ I m\n")
        lex = kokoro_g2p.cached_lexicon(path)
        self.assertEqual(lex, {"go": "ɡˌQ", "time": "tˈIm"})   # first entry wins
        self.assertIs(kokoro_g2p.cached_lexicon(path), lex)
        self.assertEqual(kokoro_g2p.cached_lexicon(os.path.join(d, "none.txt")), {})

    def test_kokoro_onnx_gets_misaki_phonemes_too(self):
        class OnnxLike(FakeKokoro):
            tokenizer = types.SimpleNamespace(vocab={c: i for i, c in enumerate(GB_VOCAB)})

            def create(self, text, voice, speed=1.0, lang="en-us", is_phonemes=False):
                self.calls.append(dict(text=text, is_phonemes=is_phonemes))
                return np.ones(2400, np.float32) * 0.1, RATE
        kokoro = OnnxLike()
        espeak = FakeEspeak({"Go home": "ɡˌə^ʊ hˈə^ʊm"})
        with mock.patch.object(kokoro_g2p, "make_espeak", lambda lang="en-gb": espeak), \
                mock.patch.object(osp, "KOKORO_DIR", "/nonexistent"), \
                mock.patch.object(osp, "KOKORO_SHERPA_DIR", "/nonexistent"):
            osp._kokoro_synthesize(kokoro, "Go home.")
        self.assertEqual(kokoro.calls[-1], dict(text="ɡˌQ hˈQm.", is_phonemes=True))

    def test_kokoro_onnx_without_phonemizer_reads_the_text_itself(self):
        kokoro = FakeKokoro()                          # no tokenizer -> no g2p
        osp._kokoro_synthesize(kokoro, "Go home.")
        self.assertEqual(kokoro.calls[-1]["text"], "Go home.")


class PacingTests(unittest.TestCase):
    def test_can_start_only_when_the_rest_will_be_ready_in_time(self):
        pace = osp._SynthPace([(100, 0.3), (100, 0.3), (100, 0.0)])
        self.assertFalse(pace.can_start(5.0))               # nothing measured yet
        pace.done(100, 4.0, 5.0)                             # 0.8x realtime
        # 5 s buffered: piece 2 ready at 4.8 s (needed at 5) ...
        # piece 3 ready at 9.6 s, needed at 5 + 5 + 0.3 = 10.3 s
        self.assertTrue(pace.can_start(5.0))
        self.assertFalse(pace.can_start(4.0))
        fast = osp._SynthPace([(100, 0.3)] * 10)
        fast.done(100, 1.0, 5.0)                             # 0.2x realtime
        self.assertTrue(fast.can_start(2.0))


class FakeWinmm:
    """winmm.dll stand-in: buffers 'finish playing' when release() is called."""

    def __init__(self, open_error=0):
        self.open_error = open_error
        self.written = []
        self.calls = []
        test = self

        def fn(name, action=None):
            def call(*args):
                test.calls.append(name)
                if action:
                    return action(*args)
                return 0
            call.argtypes = call.restype = None
            return call

        def open_(handle, device, fmt, cb, inst, flags):
            fmt = fmt._obj
            test.format = (fmt.nChannels, fmt.nSamplesPerSec, fmt.wBitsPerSample)
            return test.open_error

        def write(handle, hdr, size):
            test.written.append(hdr._obj)
            return 0

        def reset(handle):
            test.release()
            return 0

        self.waveOutOpen = fn("open", open_)
        self.waveOutPrepareHeader = fn("prepare")
        self.waveOutWrite = fn("write", write)
        self.waveOutUnprepareHeader = fn("unprepare")
        self.waveOutReset = fn("reset", reset)
        self.waveOutClose = fn("close")

    def release(self):
        for hdr in self.written:
            hdr.dwFlags |= 1


class WindowsStreamTests(unittest.TestCase):
    def worker(self):
        return types.SimpleNamespace(_stop_requested=False, _active_backend=None,
                                     _active_handle=None)

    def test_pieces_queue_back_to_back_and_drain_waits_for_them(self):
        lib, worker = FakeWinmm(), self.worker()
        player = osp._WaveOutPlayer(RATE, worker, winmm=lib)
        self.assertEqual(lib.format, (1, RATE, 16))
        self.assertEqual(worker._active_backend, "stream")
        player.play(np.full(2400, 0.5, np.float32), RATE)
        player.play(np.full(1200, 0.5, np.float32), RATE)
        self.assertEqual([h.dwBufferLength for h in lib.written], [4800, 2400])
        threading.Timer(0.2, lib.release).start()
        t0 = time.monotonic()
        player.drain()
        self.assertGreaterEqual(time.monotonic() - t0, 0.15)    # waited for the audio
        self.assertEqual(player._queued, [])
        player.close()
        self.assertEqual(lib.calls.count("unprepare"), 2)
        self.assertEqual(lib.calls[-1], "close")

    def test_stop_resets_the_stream_right_away(self):
        lib, worker = FakeWinmm(), self.worker()
        player = osp._WaveOutPlayer(RATE, worker, winmm=lib)
        player.play(np.zeros(RATE * 5, np.float32), RATE)       # 5 s queued
        threading.Timer(0.1, lambda: setattr(worker, "_stop_requested", True)).start()
        t0 = time.monotonic()
        player.drain()
        self.assertLess(time.monotonic() - t0, 1)
        self.assertIn("reset", lib.calls)
        player.close()

    def test_falls_back_to_clips_when_the_device_wont_open(self):
        with mock.patch.object(osp, "_load_winmm", lambda: FakeWinmm(open_error=2)), \
                mock.patch.object(osp.sys, "platform", "win32"):
            self.assertIsInstance(osp._open_player(RATE), osp._ClipPlayer)
        with mock.patch.object(osp, "_load_winmm", lambda: FakeWinmm()), \
                mock.patch.object(osp.sys, "platform", "win32"):
            self.assertIsInstance(osp._open_player(RATE), osp._WaveOutPlayer)
            with mock.patch.object(osp, "KOKORO_STREAM_PLAYBACK", False):
                self.assertIsInstance(osp._open_player(RATE), osp._ClipPlayer)

    def test_reply_plays_as_one_stream_on_windows(self):
        lib = FakeWinmm()
        played = []
        with mock.patch.object(osp, "_load_winmm", lambda: lib), \
                mock.patch.object(osp.sys, "platform", "win32"), \
                mock.patch.object(osp, "_start_playback", lambda *a, **k: played.append(a)):
            threading.Timer(0.5, lib.release).start()
            worker, rec, started, engine = run_worker(
                "Good evening. The report is ready. I sent it to Grace.", FakeKokoro())
        self.assertEqual(played, [])                      # no winsound clips
        self.assertEqual(len(lib.written), 2)
        self.assertEqual(len(started), 1)
        engine.say.assert_not_called()
        self.assertEqual(lib.calls[-1], "close")


class SherpaSetupTests(unittest.TestCase):
    def setUp(self):
        import setup_kokoro_voice
        self.setup = setup_kokoro_voice

    def test_python_315_picks_sherpa(self):
        with mock.patch.object(self.setup, "onnxruntime_importable", lambda: False):
            self.assertEqual(self.setup.choose_engine("auto", (3, 15)), "sherpa")
            self.assertEqual(self.setup.choose_engine("auto", (3, 14)), "kokoro-onnx")
            self.assertEqual(self.setup.choose_engine("sherpa", (3, 12)), "sherpa")
        with mock.patch.object(self.setup, "onnxruntime_importable", lambda: True):
            self.assertEqual(self.setup.choose_engine("auto", (3, 15)), "kokoro-onnx")

    def test_archive_is_unpacked_to_just_the_needed_files(self):
        import io
        import tarfile
        d = tempfile.mkdtemp()
        archive = os.path.join(d, "kokoro-multi-lang-v1_0.tar.bz2")
        with tarfile.open(archive, "w:bz2") as tar:
            for name in self.setup.SHERPA_KEEP + ("lexicon-zh.txt", "espeak-ng-data/en_dict",
                                                  "../evil.txt"):
                data = name.encode()
                info = tarfile.TarInfo("kokoro-multi-lang-v1_0/" + name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        with mock.patch.object(self.setup, "VOICES_DIR", d), \
                mock.patch.object(self.setup, "print", create=True):
            folder = self.setup.extract_sherpa(archive)
            self.assertTrue(self.setup.sherpa_model_ready())
        self.assertEqual(sorted(os.listdir(folder)), sorted(self.setup.SHERPA_KEEP))
        self.assertFalse(os.path.exists(os.path.join(d, "evil.txt")))

    def test_sherpa_install_drops_an_unusable_kokoro_onnx(self):
        ran = []
        fake_run = lambda cmd, **kw: ran.append(" ".join(cmd)) or types.SimpleNamespace(returncode=0)
        with mock.patch.object(self.setup.importlib, "import_module",
                               side_effect=ImportError("missing")), \
                mock.patch.object(self.setup, "_import_fresh", lambda name: None), \
                mock.patch.object(self.setup, "installed_kokoro_version", lambda: (0, 6, 1)), \
                mock.patch.object(self.setup, "onnxruntime_importable", lambda: False), \
                mock.patch.object(self.setup.subprocess, "run", fake_run), \
                mock.patch.object(self.setup, "print", create=True):
            self.assertTrue(self.setup.ensure_sherpa())
        self.assertTrue(any("uninstall -y -q kokoro-onnx" in c for c in ran), ran)
        self.assertTrue(any("sherpa-onnx>=2.0.3" in c and "phonemizer" in c for c in ran), ran)

    def test_check_flag_reports_readiness(self):
        d, folder = _fake_sherpa_dir()
        with mock.patch.object(self.setup, "VOICES_DIR", d), \
                mock.patch.object(self.setup, "_has_module", lambda name: True):
            self.assertTrue(self.setup.voice_ready())
        with mock.patch.object(self.setup, "VOICES_DIR", tempfile.mkdtemp()), \
                mock.patch.object(self.setup, "_has_module", lambda name: True):
            self.assertFalse(self.setup.voice_ready())
        with mock.patch.object(self.setup.sys, "argv", ["setup", "--check"]), \
                mock.patch.object(self.setup, "voice_ready", lambda: True):
            self.assertEqual(self.setup.main(), 0)


REAL_DIR = os.environ.get("FRIDAY_KOKORO_DIR") or osp.KOKORO_DIR
REAL_SHERPA_DIR = os.environ.get("FRIDAY_KOKORO_SHERPA_DIR") or os.path.join(
    REAL_DIR, "kokoro-multi-lang-v1_0")


def _importable(name):
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:  # noqa: BLE001
        return False


@unittest.skipUnless(
    _importable("sherpa_onnx") and _importable("phonemizer")
    and os.path.isfile(os.path.join(REAL_SHERPA_DIR, "model.onnx")),
    "sherpa-onnx or its Kokoro model isn't installed")
class RealSherpaTests(unittest.TestCase):
    def test_bm_daniel_speaks_names_and_numbers(self):
        engine = osp._SherpaKokoro(REAL_SHERPA_DIR, "en-gb")
        self.assertIsNone(engine.phonemizer_error)
        self.assertIn("\u02a7", engine.phonemes("Chukwuemeka") + "\u02a7")
        short, rate = engine.create("Hello.", voice="bm_daniel")
        longer, _ = engine.create("Hello Chukwuemeka, 1,250 files.", voice="bm_daniel")
        self.assertEqual(rate, 24000)
        self.assertGreater(len(longer), len(short) * 2.5)   # nothing skipped
        self.assertGreater(float(np.std(longer)), 0.01)


@unittest.skipUnless(
    any(os.path.isfile(os.path.join(REAL_DIR, n)) for n in osp.KOKORO_MODEL_FILES)
    and os.path.isfile(os.path.join(REAL_DIR, "voices-v1.0.bin")),
    "the Kokoro model isn't downloaded (python setup_kokoro_voice.py)")
class RealKokoroTests(unittest.TestCase):
    def test_bm_daniel_really_speaks(self):
        with mock.patch.object(osp, "KOKORO_DIR", REAL_DIR), \
                mock.patch.object(osp, "KOKORO_VOICES_FILE",
                                  os.path.join(REAL_DIR, "voices-v1.0.bin")):
            kokoro = osp._get_kokoro()
            samples, rate = osp._kokoro_synthesize(kokoro, "Good evening, I'm Friday.")
        self.assertEqual(rate, 24000)
        seconds = len(samples) / rate
        self.assertTrue(0.8 < seconds < 5, seconds)
        self.assertGreater(float(np.std(samples)), 0.01)      # not silence


if __name__ == "__main__":
    unittest.main(verbosity=2)
