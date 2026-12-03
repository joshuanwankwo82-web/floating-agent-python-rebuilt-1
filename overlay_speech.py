"""Friday's Listen + Speak infrastructure: everything involved in turning
text into spoken audio, and turning your spoken voice into text, lives
here -- split out of agent_overlay.py (which was growing hard to navigate
at 2500+ lines) purely to make the workspace more manageable, with zero
change in behavior. agent_overlay.py still re-exports every name below
that anything else (including dev_tests/) refers to by name, and
agent_overlay.CircleOverlay is still the one place that actually
constructs and wires these classes together -- this file just holds their
definitions.

Contents:
  - Text-to-speech: a local Piper neural voice (preferred, fully offline)
    with classic Windows SAPI5/OneCore as the fallback -- see
    _speak_with_piper/_speak_with_onecore_voice and SpeechWorker, the
    QThread wrapper CircleOverlay actually uses.
  - Speech-to-text: wake-word detection, the voice cross-check
    confirmation heuristics, and VoiceListenWorker -- the QThread that
    continuously listens via the microphone (SpeechRecognition for
    capture, faster-whisper for local transcription, Google's free Web
    Speech API as an automatic fallback).

None of the module-level tunables defined here (USE_PIPER_VOICE,
WHISPER_*, WAKE_WORDS, CONFIRMATION_*, ...) are ever monkeypatched
directly by name in tests -- only agent_overlay.ENABLE_SPEECH,
agent_overlay.ENABLE_VOICE_MODE, agent_overlay.SpeechWorker, and
agent_overlay.AIWorker are (see dev_tests/). Those four stay resolvable
as live attributes of agent_overlay precisely because: ENABLE_SPEECH/
ENABLE_VOICE_MODE are still defined directly in agent_overlay.py (they
gate *whether* to construct these workers, which only ever happens in
agent_overlay.CircleOverlay, so they never needed to move here at all);
and SpeechWorker (this file) is re-exported into agent_overlay.py via a
plain `from overlay_speech import SpeechWorker`, so patching
`agent_overlay.SpeechWorker` still works exactly as before -- CircleOverlay
constructs it by the bare name `SpeechWorker`, which Python resolves
against agent_overlay's own module namespace at call time, regardless of
which file originally defined the class.
"""

import os
import re
import sys
import threading
import time

import kokoro_g2p

from PySide6.QtCore import QThread, Signal

TTS_RATE = None    # words per minute, e.g. 175; None = system default
TTS_VOLUME = None  # 0.0-1.0; None = system default
TTS_VOICE_NAME = "Ryan"  # e.g. "Zira", "David", "Hazel", "Microsoft Ava"
# ^ Case-insensitive substring match against the installed voice's name.
# None = whatever your OS uses as its default voice. Run list_voices.py
# (in this folder) to see the exact names installed on your machine, then
# paste one in here — you don't need the full name, just enough to be
# unambiguous (e.g. "Zira" matches "Microsoft Zira Desktop").
# Only used when USE_PIPER_VOICE (below) is False, or if the Piper voice
# fails to load for any reason (missing model file, package not
# installed, etc.) — in that case this is the fallback.
# -------------------------------------------------------------------------

# -------------------------------------------------------------------------
# Optional (recommended): a local neural voice via Piper, instead of
# Windows SAPI. Piper (https://github.com/OHF-Voice/piper1-gpl) is a
# free, open-source, fully offline TTS engine -- no Windows voice
# restrictions (unlike Narrator's "Natural" voices, which third-party
# apps can't use at all), no cloud calls once the one-time voice
# download is done, and no API key.
#
# One-time setup:
#   python -m pip install piper-tts
#   python setup_piper_voice.py
# (see that script for picking a different voice than the default)
#
# If the model file below isn't found, or the piper-tts package isn't
# installed, Friday automatically falls back to the classic SAPI5/OneCore
# settings above instead -- speech always still works either way.
USE_PIPER_VOICE = True
PIPER_VOICE_MODEL = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "voices", "en_GB-northern_english_male-medium.onnx")
# -------------------------------------------------------------------------


_piper_voice_cache = {}

# -------------------------------------------------------------------------
# Friday's voice: Kokoro (https://github.com/thewh1teagle/kokoro-onnx) --
# an 82M-parameter neural TTS run locally through ONNX Runtime. Fully
# offline after the one-time model download, no API key, no PyTorch.
# Tried FIRST; Piper, then the classic Windows voice, then the OS's own
# built-in voice are the fallbacks if it isn't set up.
#
# One-time setup (installs whatever this Python needs and downloads the model):
#   python setup_kokoro_voice.py
#
# Two engines run the same Kokoro v1.0 model and voices:
#   * kokoro-onnx (+ ONNX Runtime)   -- Python 3.10 - 3.14
#   * sherpa-onnx (own ONNX Runtime) -- any Python incl. 3.15+, where ONNX
#     Runtime has no build yet. Text is turned into phonemes with espeak
#     (phonemizer + espeakng-loader), exactly like kokoro-onnx does.
# Whichever is installed and downloaded is used (kokoro-onnx first).
#
# Voices (see https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md):
#   bm_daniel  - male, British English   <- Friday
#   bm_george, bm_lewis, bm_fable - other British men; bf_emma, bf_isabella
#   - British women; am_michael, am_adam - American men; af_heart ...
# The first letter is the accent (b = British, a = American) and the
# second the gender, so keep KOKORO_LANG matching it ("en-gb" / "en-us").
USE_KOKORO_VOICE = True
KOKORO_VOICE = "bm_daniel"
KOKORO_LANG = "en-gb"
KOKORO_SPEED = 1.0          # 0.5 - 2.0; 1.0 = the voice's natural pace
# pauses between the pieces of a reply (seconds of silence)
KOKORO_SENTENCE_PAUSE = 0.28   # after . (a little more after ? and !)
KOKORO_CLAUSE_PAUSE = 0.12     # where a very long sentence is split at a comma
KOKORO_LINE_PAUSE = 0.38       # end of a line / list item
KOKORO_PARAGRAPH_PAUSE = 0.5   # blank line between paragraphs
# wait up to this long before speaking so slower PCs can synthesize ahead
# and then talk without stalls (0 = start as soon as the first sentence is ready)
KOKORO_MAX_PREBUFFER = 0.65
# Windows: play the whole reply through one continuous audio stream (no gap
# or click between sentences). False = one winsound clip per sentence.
KOKORO_STREAM_PLAYBACK = True
KOKORO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voices")
# whichever of these is present is used, best quality first
KOKORO_MODEL_FILES = ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx",
                      "kokoro-v1.0.int8.onnx")
KOKORO_VOICES_FILE = os.path.join(KOKORO_DIR, "voices-v1.0.bin")
# the sherpa-onnx build of the same model (setup_kokoro_voice.py picks it
# when ONNX Runtime can't be installed, e.g. on Python 3.15)
# (None = KOKORO_DIR/kokoro-multi-lang-v1_0)
KOKORO_SHERPA_DIR = None
# -------------------------------------------------------------------------

# speaker ids of the sherpa model (its voices.bin is ordered like this:
# alphabetical, with em_santa added last)
_SHERPA_SPEAKERS = (
    "af_alloy", "af_aoede", "af_bella", "af_heart", "af_jessica", "af_kore",
    "af_nicole", "af_nova", "af_river", "af_sarah", "af_sky", "am_adam",
    "am_echo", "am_eric", "am_fenrir", "am_liam", "am_michael", "am_onyx",
    "am_puck", "am_santa", "bf_alice", "bf_emma", "bf_isabella", "bf_lily",
    "bm_daniel", "bm_fable", "bm_george", "bm_lewis", "ef_dora", "em_alex",
    "ff_siwis", "hf_alpha", "hf_beta", "hm_omega", "hm_psi", "if_sara",
    "im_nicola", "jf_alpha", "jf_gongitsune", "jf_nezumi", "jf_tebukuro",
    "jm_kumo", "pf_dora", "pm_alex", "pm_santa", "zf_xiaobei", "zf_xiaoni",
    "zf_xiaoxiao", "zf_xiaoyi", "zm_yunjian", "zm_yunxi", "zm_yunxia",
    "zm_yunyang", "em_santa")
_SHERPA_FILES = ("model.onnx", "voices.bin", "tokens.txt", "lexicon-gb-en.txt",
                 "lexicon-us-en.txt")

_kokoro_cache = {}
_kokoro_load_lock = threading.Lock()
# espeak (Kokoro's phonemizer) keeps global state -- one synthesis at a time
_kokoro_synth_lock = threading.Lock()


def _kokoro_model_path():
    for name in KOKORO_MODEL_FILES:
        path = os.path.join(KOKORO_DIR, name)
        if os.path.isfile(path):
            return path
    return None


def _check_kokoro_version():
    """kokoro-onnx 0.4.x (what a plain pip install picks on Python 3.14)
    can't run the v1.0 model -- say so instead of a cryptic ONNX error."""
    try:
        from importlib.metadata import version
        text = version("kokoro-onnx")
    except Exception:  # noqa: BLE001
        return
    numbers = [int("".join(c for c in p if c.isdigit()) or 0) for p in text.split(".")[:3]]
    if tuple(numbers + [0] * (3 - len(numbers))) < (0, 6, 1):
        raise RuntimeError(f"kokoro-onnx {text} is too old -- run "
                           f"'python setup_kokoro_voice.py' to upgrade it")


def _sherpa_dir():
    return KOKORO_SHERPA_DIR or os.path.join(KOKORO_DIR, "kokoro-multi-lang-v1_0")


def _sherpa_model_ready():
    return all(os.path.isfile(os.path.join(_sherpa_dir(), name))
               for name in _SHERPA_FILES)


class _SherpaKokoro:
    """Kokoro v1.0 through sherpa-onnx, with the same get_voices()/create()
    interface as kokoro_onnx.Kokoro. sherpa-onnx ships its own ONNX Runtime
    (so it installs on Python 3.15+) and has no espeak of its own any more:
    text is phonemized here with phonemizer + espeakng-loader, the same way
    kokoro-onnx does it, so names, numbers and new words are all spoken.
    Without phonemizer it falls back to sherpa's word list, which skips
    words it doesn't know."""

    engine = "sherpa-onnx"

    def __init__(self, model_dir, lang="en-gb", num_threads=None):
        import sherpa_onnx

        def path(name):
            return os.path.join(model_dir, name)

        self.lang = "en-us" if str(lang).lower().replace("_", "-") == "en-us" else "en-gb"
        lexicon = path("lexicon-us-en.txt" if self.lang == "en-us" else "lexicon-gb-en.txt")
        threads = num_threads or max(1, min(4, os.cpu_count() or 2))
        config = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                    model=path("model.onnx"), voices=path("voices.bin"),
                    tokens=path("tokens.txt"), lexicon=lexicon),
                num_threads=threads, provider="cpu"),
            max_num_sentences=1)
        self._sherpa = sherpa_onnx
        self._tts = sherpa_onnx.OfflineTts(config)
        self.sample_rate = self._tts.sample_rate
        self._vocab = set()
        with open(path("tokens.txt"), encoding="utf-8") as handle:
            for line in handle:
                line = line.rstrip("\r\n")
                if line:   # "<symbol> <id>"; the space token's line is " <id>"
                    self._vocab.add(line.rsplit(" ", 1)[0] or " ")
        self._phonemizer = None
        self._g2p = None
        self.phonemizer_error = None
        try:
            self._phonemizer = self._make_phonemizer()
        except Exception as exc:  # noqa: BLE001
            self.phonemizer_error = exc
        else:
            # Kokoro's own pronunciation dictionary first, espeak for the rest
            self._g2p = kokoro_g2p.KokoroG2P(
                self._vocab, kokoro_g2p.cached_lexicon(lexicon), self._phonemizer, self.lang)

    def _make_phonemizer(self):
        return kokoro_g2p.make_espeak(self.lang)

    def get_voices(self):
        return list(_SHERPA_SPEAKERS[:self._tts.num_speakers])

    def phonemes(self, text):
        return self._g2p.phonemize(text)

    def create(self, text, voice=KOKORO_VOICE, speed=1.0, lang=None):
        import numpy as np

        sid = self.get_voices().index(voice)
        if self._g2p is not None:
            phonemes = self.phonemes(text)
            if not phonemes:
                return np.zeros(0, dtype=np.float32), self.sample_rate
            config = self._sherpa.GenerationConfig()
            config.sid = sid
            config.speed = float(speed)
            config.phoneme_codepoints = [[ord(ch) for ch in phonemes]]
            audio = self._tts.generate(text, config)
        else:
            audio = self._tts.generate(text, sid=sid, speed=float(speed))
        return np.asarray(audio.samples, dtype=np.float32), audio.sample_rate


def _load_kokoro_onnx(model):
    try:   # onnxruntime's optimizer warnings aren't for the user
        import onnxruntime
        onnxruntime.set_default_logger_severity(3)
    except Exception:  # noqa: BLE001
        pass
    from kokoro_onnx import Kokoro
    _check_kokoro_version()
    return Kokoro(model, KOKORO_VOICES_FILE)


_kokoro_warmed = False


def warm_kokoro_async():
    """Pre-load the local Kokoro ONNX voice model on a background daemon thread
    when model files are already on disk, eliminating the 1.5-2.5 s cold-start
    lag on the first spoken reply. Safe no-op if Kokoro isn't downloaded."""
    global _kokoro_warmed
    if _kokoro_warmed or not USE_KOKORO_VOICE:
        return
    model = _kokoro_model_path()
    has_files = (model is not None and os.path.isfile(KOKORO_VOICES_FILE)) or _sherpa_model_ready()
    if not has_files:
        return
    _kokoro_warmed = True

    def _bg():
        try:
            _get_kokoro()
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=_bg, name="FridayKokoroWarmup", daemon=True).start()


def _get_kokoro():
    """Lazily load (and cache) the Kokoro model -- with kokoro-onnx if it and
    its files are there, otherwise with sherpa-onnx. Raises if neither
    engine is installed, the model files are missing, or KOKORO_VOICE isn't
    one of its voices -- callers fall back to the next voice."""
    model = _kokoro_model_path()
    onnx_files = model is not None and os.path.isfile(KOKORO_VOICES_FILE)
    sherpa_files = _sherpa_model_ready()
    if not onnx_files and not sherpa_files:
        raise FileNotFoundError(
            f"Kokoro voice model not found in {KOKORO_DIR!r}. Run "
            f"'python setup_kokoro_voice.py' once to download it.")
    with _kokoro_load_lock:
        kokoro = None
        if onnx_files:
            key = (model, KOKORO_VOICES_FILE)
            kokoro = _kokoro_cache.get(key)
            if kokoro is None:
                try:
                    kokoro = _load_kokoro_onnx(model)
                    _kokoro_cache[key] = kokoro
                except (ImportError, RuntimeError):
                    # e.g. no ONNX Runtime for this Python -- use sherpa if
                    # its model is downloaded, else report the real problem
                    if not sherpa_files:
                        raise
        if kokoro is None:
            key = ("sherpa", _sherpa_dir(), KOKORO_LANG)
            kokoro = _kokoro_cache.get(key)
            if kokoro is None:
                kokoro = _SherpaKokoro(_sherpa_dir(), KOKORO_LANG)
                _kokoro_cache[key] = kokoro
    if KOKORO_VOICE not in kokoro.get_voices():
        raise ValueError(f"Kokoro has no voice named {KOKORO_VOICE!r}")
    return kokoro


_SENTENCE_END_RE = re.compile(
    "(?<=[.!?\u2026])\\s+|(?<=[.!?\u2026][\"\u201d\u2019')\\]])\\s+")
_CLAUSE_RE = re.compile("(?<=[,;:])\\s+|\\s+(?=[\u2014\u2013]\\s)|(?<=\\s[\u2014\u2013])\\s+")


def _pause_after(piece):
    end = piece.rstrip("\"\u201d\u2019')]*_ ")[-1:]
    if end in "?!":
        return KOKORO_SENTENCE_PAUSE + 0.05
    if end in ".\u2026":
        return KOKORO_SENTENCE_PAUSE
    if end in ";:":
        return KOKORO_CLAUSE_PAUSE + 0.08
    if end in ",\u2014\u2013":
        return KOKORO_CLAUSE_PAUSE
    return KOKORO_CLAUSE_PAUSE


def _split_long(sentence, limit):
    """A sentence longer than `limit`: split at the clause boundary (; : -- ,)
    nearest its middle, as often as needed. Never mid-clause unless one
    clause alone is too long for the model (~400 characters)."""
    if len(sentence) <= limit:
        return [sentence]
    best = None
    for m in _CLAUSE_RE.finditer(sentence):
        cut = m.start()
        if 12 <= cut <= len(sentence) - 12:
            score = abs(cut - len(sentence) / 2) - (25 if sentence[cut - 1] in ";:" else 0)
            if best is None or score < best[0]:
                best = (score, m.start(), m.end())
    if best is None:
        if len(sentence) <= 400:
            return [sentence]
        cut = sentence.rfind(" ", 0, len(sentence) // 2 + 40)
        if cut <= 0:
            return [sentence]
        best = (0, cut, cut + 1)
    return (_split_long(sentence[:best[1]].strip(), limit)
            + _split_long(sentence[best[2]:].strip(), limit))


def _kokoro_pieces(text, first_max=110, max_chars=220, merge_below=24):
    """Split a reply into the pieces synthesized one at a time, each with the
    silence that follows it: [(text, pause_seconds)].

    One sentence per piece (Kokoro phrases a sentence best on its own, and
    the pause between sentences is then ours to set -- short and even,
    instead of whatever gap synthesis happened to leave). Very short
    sentences ("Sure.") ride along with the next one; very long ones are
    split at a comma; the first piece is kept short so Friday starts
    talking quickly. The last piece gets no trailing pause."""
    text = kokoro_g2p.expand_abbreviations((text or "").replace("\r", ""))
    pieces = []
    paragraphs = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    for p_index, paragraph in enumerate(paragraphs):
        lines = [ln.strip() for ln in paragraph.split("\n") if ln.strip()]
        for l_index, line in enumerate(lines):
            sentences = [x.strip() for x in _SENTENCE_END_RE.split(line) if x.strip()]
            merged = []
            for sentence in sentences:
                if merged and len(merged[-1]) < merge_below \
                        and len(merged[-1]) + 1 + len(sentence) <= max_chars:
                    merged[-1] = f"{merged[-1]} {sentence}"
                else:
                    merged.append(sentence)
            line_pieces = []
            for sentence in merged:
                limit = first_max if not pieces and not line_pieces else max_chars
                parts = _split_long(sentence, limit)
                if limit == first_max and len(parts) > 1:
                    # only the opening clause needs to be short
                    parts = [parts[0]] + _split_long(sentence[len(parts[0]):].strip(), max_chars)
                line_pieces += [[part, _pause_after(part)] for part in parts]
            if line_pieces:
                last_line = l_index == len(lines) - 1
                end_pause = KOKORO_PARAGRAPH_PAUSE if last_line else KOKORO_LINE_PAUSE
                line_pieces[-1][1] = max(line_pieces[-1][1], end_pause)
            pieces += line_pieces
    if pieces:
        pieces[-1][1] = 0.0
    return [(t, round(p, 3)) for t, p in pieces]


def _kokoro_chunks(text):
    """Just the texts of _kokoro_pieces()."""
    return [piece for piece, _ in _kokoro_pieces(text)]


def _kokoro_g2p_for(kokoro):
    """kokoro-onnx phonemizes with raw espeak IPA, which isn't how Kokoro was
    trained; give it Friday's misaki-style phonemes instead (see kokoro_g2p).
    None when not possible -- kokoro-onnx then phonemizes by itself."""
    cached = getattr(kokoro, "_friday_g2p", None)
    if cached is not None:
        return cached or None
    g2p = False
    vocab = getattr(getattr(kokoro, "tokenizer", None), "vocab", None)
    if isinstance(vocab, dict) and vocab:
        try:
            lexicon = {}
            name = "lexicon-us-en.txt" if KOKORO_LANG == "en-us" else "lexicon-gb-en.txt"
            for folder in (KOKORO_DIR, _sherpa_dir()):
                if os.path.isfile(os.path.join(folder, name)):
                    lexicon = kokoro_g2p.cached_lexicon(os.path.join(folder, name))
                    break
            g2p = kokoro_g2p.KokoroG2P(vocab.keys(), lexicon,
                                       kokoro_g2p.make_espeak(KOKORO_LANG), KOKORO_LANG)
        except Exception:  # noqa: BLE001
            g2p = False
    try:
        kokoro._friday_g2p = g2p
    except Exception:  # noqa: BLE001
        pass
    return g2p or None


def _kokoro_synthesize(kokoro, text, volume=None):
    import numpy as np

    with _kokoro_synth_lock:
        g2p = _kokoro_g2p_for(kokoro)
        phonemes = None
        if g2p is not None:
            try:
                phonemes = g2p.phonemize(text)
            except Exception:  # noqa: BLE001
                phonemes = None
        if phonemes is not None:
            if not phonemes:
                return np.zeros(0, dtype=np.float32), 24000
            samples, sample_rate = kokoro.create(
                phonemes, voice=KOKORO_VOICE, speed=KOKORO_SPEED, lang=KOKORO_LANG,
                is_phonemes=True)
        else:
            samples, sample_rate = kokoro.create(
                text, voice=KOKORO_VOICE, speed=KOKORO_SPEED, lang=KOKORO_LANG)
    if volume is not None:
        samples = samples * max(0.0, min(1.0, volume))
    return samples, sample_rate


def _trim_silence(samples, sample_rate, lead=0.015, tail=0.05):
    """Cut the model's silence off both ends of a clip (it pads each one
    with ~0.05 s before and ~0.13 s after), keeping a breath of margin and
    a 4 ms fade so the edges never click. The pause between pieces is then
    exactly the one _kokoro_pieces chose."""
    import numpy as np

    samples = np.asarray(samples, dtype=np.float32)
    if not len(samples):
        return samples
    level = np.abs(samples)
    loud = np.flatnonzero(level > max(0.004, float(level.max()) * 0.02))
    if not len(loud):
        return samples[:0]
    start = max(0, int(loud[0]) - int(lead * sample_rate))
    end = min(len(samples), int(loud[-1]) + 1 + int(tail * sample_rate))
    clip = samples[start:end].copy()
    fade = min(len(clip) // 2, int(0.004 * sample_rate))
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        clip[:fade] *= ramp
        clip[-fade:] *= ramp[::-1]
    return clip


def _write_wav(samples, sample_rate):
    import tempfile
    import wave

    import numpy as np

    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    fd, path = tempfile.mkstemp(prefix="friday_voice_", suffix=".wav")
    os.close(fd)
    with wave.open(path, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(int(sample_rate))
        wav_file.writeframes(pcm.tobytes())
    return path


def _audio_player_command(path):
    import shutil
    if sys.platform == "darwin" and shutil.which("afplay"):
        return ["afplay", path]
    for exe, args in (("paplay", []), ("aplay", ["-q"]), ("pw-play", []),
                      ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
        found = shutil.which(exe)
        if found:
            return [found, *args, path]
    raise RuntimeError("no audio player found (paplay/aplay/ffplay)")


def _start_playback(path, worker=None):
    """Start playing a WAV file without blocking; returns a handle for
    _wait_playback. SpeechWorker.request_stop() can cut it short."""
    if sys.platform == "win32":
        import winsound
        if worker is not None:
            worker._active_backend = "winsound"
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
        return None
    import subprocess
    proc = subprocess.Popen(_audio_player_command(path), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if worker is not None:
        worker._active_backend = "process"
        worker._active_handle = proc
    return proc


def _wait_playback(handle, deadline, worker=None):
    """Wait for a clip started by _start_playback to finish (or a stop)."""
    while True:
        if worker is not None and worker._stop_requested:
            if handle is not None and handle.poll() is None:
                handle.kill()
            return
        if handle is not None:
            if handle.poll() is not None:
                return
        elif time.monotonic() >= deadline:
            return
        time.sleep(0.03)


def _speak_with_kokoro(text, volume=None, worker=None):
    """Speak `text` in Friday's Kokoro voice (see _speak_ops_with_kokoro)."""
    _speak_ops_with_kokoro([("speak", text, volume)], worker)


class _ClipPlayer:
    """Plays each piece as its own WAV file, one after another -- afplay /
    paplay / aplay, or winsound on Windows when the continuous stream
    can't be opened. play() returns when the piece has finished."""

    streaming = False

    def __init__(self, worker=None):
        self.worker = worker

    def play(self, samples, sample_rate):
        path = _write_wav(samples, sample_rate)
        try:
            handle = _start_playback(path, self.worker)
            seconds = len(samples) / float(sample_rate or 24000)
            _wait_playback(handle, time.monotonic() + seconds + 0.02, self.worker)
        finally:
            _remove_quietly(path)

    def drain(self):
        pass

    def stop(self):
        pass

    def close(self):
        pass


def _load_winmm():
    import ctypes
    return ctypes.WinDLL("winmm")


class _WaveOutPlayer:
    """Windows: one continuous waveOut stream for the whole reply. Each
    piece is queued straight behind the one playing, so sentences follow
    each other with exactly the pause chosen -- no per-file start-up
    delay, no gap, no click (which is what winsound clips gave).
    Pure ctypes (winmm.dll ships with every Windows)."""

    streaming = True
    WHDR_DONE = 0x1

    def __init__(self, sample_rate, worker=None, winmm=None):
        import ctypes

        WORD, DWORD = ctypes.c_ushort, ctypes.c_uint32

        class WAVEFORMATEX(ctypes.Structure):
            _pack_ = 1                       # as in mmreg.h (18 bytes)
            _fields_ = [("wFormatTag", WORD), ("nChannels", WORD),
                        ("nSamplesPerSec", DWORD), ("nAvgBytesPerSec", DWORD),
                        ("nBlockAlign", WORD), ("wBitsPerSample", WORD),
                        ("cbSize", WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", DWORD),
                        ("dwBytesRecorded", DWORD), ("dwUser", ctypes.c_size_t),
                        ("dwFlags", DWORD), ("dwLoops", DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

        self._ct = ctypes
        self._HDR = WAVEHDR
        self.worker = worker
        self.sample_rate = int(sample_rate)
        lib = winmm or _load_winmm()
        hdr_p = ctypes.POINTER(WAVEHDR)
        lib.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint,
                                    ctypes.POINTER(WAVEFORMATEX), ctypes.c_size_t,
                                    ctypes.c_size_t, DWORD]
        for name in ("waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader"):
            getattr(lib, name).argtypes = [ctypes.c_void_p, hdr_p, ctypes.c_uint]
        for name in ("waveOutReset", "waveOutClose"):
            getattr(lib, name).argtypes = [ctypes.c_void_p]
        for name in ("waveOutOpen", "waveOutPrepareHeader", "waveOutWrite",
                     "waveOutUnprepareHeader", "waveOutReset", "waveOutClose"):
            getattr(lib, name).restype = ctypes.c_uint
        self._lib = lib
        fmt = WAVEFORMATEX(1, 1, self.sample_rate, self.sample_rate * 2, 2, 16, 0)
        self._handle = ctypes.c_void_p()
        err = lib.waveOutOpen(ctypes.byref(self._handle), 0xFFFFFFFF,   # WAVE_MAPPER
                              ctypes.byref(fmt), 0, 0, 0)               # CALLBACK_NULL
        if err:
            raise OSError(f"waveOutOpen failed (MMRESULT {err})")
        self._queued = []          # (header, buffer) -- kept alive until done
        self._closed = False
        if worker is not None:
            # request_stop() only flags; the playing thread resets the stream
            worker._active_backend = "stream"
            worker._active_handle = None

    def play(self, samples, sample_rate):
        import numpy as np

        if int(sample_rate) != self.sample_rate:
            raise ValueError("sample rate changed mid-reply")
        pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        if not pcm:
            return
        buf = self._ct.create_string_buffer(pcm, len(pcm))
        hdr = self._HDR()
        hdr.lpData = self._ct.cast(buf, self._ct.c_void_p)
        hdr.dwBufferLength = len(pcm)
        size = self._ct.sizeof(hdr)
        if self._lib.waveOutPrepareHeader(self._handle, self._ct.byref(hdr), size):
            raise OSError("waveOutPrepareHeader failed")
        self._queued.append((hdr, buf))
        if self._lib.waveOutWrite(self._handle, self._ct.byref(hdr), size):
            raise OSError("waveOutWrite failed")
        self._reap()

    def _reap(self):
        keep = []
        for hdr, buf in self._queued:
            if hdr.dwFlags & self.WHDR_DONE:
                self._lib.waveOutUnprepareHeader(self._handle, self._ct.byref(hdr),
                                                 self._ct.sizeof(hdr))
            else:
                keep.append((hdr, buf))
        self._queued = keep

    def drain(self):
        """Wait for everything queued to finish playing (or a stop)."""
        while self._queued:
            if self.worker is not None and self.worker._stop_requested:
                self.stop()
                return
            self._reap()
            if self._queued:
                time.sleep(0.02)

    def stop(self):
        if not self._closed:
            self._lib.waveOutReset(self._handle)      # marks every buffer done
            self._reap()

    def close(self):
        if self._closed:
            return
        try:
            if self._queued:
                self.stop()
        finally:
            self._closed = True
            self._lib.waveOutClose(self._handle)


def _open_player(sample_rate, worker=None):
    if sys.platform == "win32" and KOKORO_STREAM_PLAYBACK:
        try:
            return _WaveOutPlayer(sample_rate, worker)
        except Exception:  # noqa: BLE001  -- no device / odd driver: clips
            pass
    return _ClipPlayer(worker)


class _SynthPace:
    """How fast this PC synthesizes, measured on the pieces done so far --
    used to decide when playback can start and then run without stalls."""

    def __init__(self, upcoming):
        self.lock = threading.Lock()
        self.upcoming = list(upcoming)     # [(chars, pause)] not synthesized yet
        self.chars = self.synth = self.audio = 0.0

    def done(self, chars, synth_seconds, audio_seconds):
        with self.lock:
            if self.upcoming:
                self.upcoming.pop(0)
            self.chars += max(1, chars)
            self.synth += synth_seconds
            self.audio += audio_seconds

    def skip(self):
        with self.lock:
            if self.upcoming:
                self.upcoming.pop(0)

    def can_start(self, buffered_seconds):
        """True if, starting playback now, every later piece should be ready
        before the audio ahead of it runs out (with a 20% safety margin)."""
        with self.lock:
            if not self.chars:
                return False
            synth_per_char = 1.2 * self.synth / self.chars
            audio_per_char = self.audio / self.chars
            ready_at, needed_at = 0.0, buffered_seconds
            for chars, pause in self.upcoming:
                ready_at += chars * synth_per_char
                if ready_at > needed_at:
                    return False
                needed_at += chars * audio_per_char + pause
            return True


def _speak_ops_with_kokoro(ops, worker=None):
    """Speak a reply in Friday's Kokoro voice. `ops` is a list of
    ("speak", text, volume) and ("pause", seconds).

    A helper thread synthesizes the reply piece by piece (about a sentence
    each, see _kokoro_pieces) ahead of playback. Each piece is trimmed of
    the model's own padding and followed by a short, even pause, so the
    reply flows like one continuous read. Playback starts once enough is
    buffered for this PC's speed (at most KOKORO_MAX_PREBUFFER seconds
    after the first piece is ready), so a slower CPU doesn't stall at every
    full stop. On Windows the pieces go into one continuous audio stream.
    Raises (before any audio played) if Kokoro can't be used."""
    import queue
    from collections import deque

    import numpy as np

    kokoro = _get_kokoro()
    plan = []
    for op in ops:
        if op[0] == "pause":
            plan.append(("pause", float(op[1])))
        else:
            plan += [("speak", text, op[2], pause) for text, pause in _kokoro_pieces(op[1])]
    # a "speak" op's last piece has no pause of its own; if more speech
    # follows straight on (no cue pause between), give it its normal one
    for i, item in enumerate(plan[:-1]):
        if item[0] == "speak" and not item[3] and plan[i + 1][0] == "speak":
            plan[i] = item[:3] + (_pause_after(item[1]),)
    pace = _SynthPace((len(item[1]), item[3]) for item in plan if item[0] == "speak")
    clips = queue.Queue(maxsize=64)
    halt = threading.Event()

    def stopped():
        return halt.is_set() or (worker is not None and worker._stop_requested)

    def put(item):
        while not stopped():
            try:
                clips.put(item, timeout=0.1)
                return True
            except queue.Full:
                continue
        return False

    def produce():
        try:
            for item in plan:
                if stopped():
                    return
                if item[0] == "pause":
                    if not put(("pause", item[1])):
                        return
                    continue
                _, text, volume, pause = item
                t0 = time.monotonic()
                samples, sample_rate = _kokoro_synthesize(kokoro, text, volume)
                samples = _trim_silence(samples, sample_rate or 24000)
                if not len(samples):      # e.g. only punctuation/emoji
                    pace.skip()
                    continue
                seconds = len(samples) / float(sample_rate or 24000)
                pace.done(len(text), time.monotonic() - t0, seconds)
                if not put(("clip", samples, int(sample_rate or 24000), pause)):
                    return
        except Exception as exc:  # noqa: BLE001
            put(("error", exc))
        finally:
            put(None)

    producer = threading.Thread(target=produce, name="friday-kokoro", daemon=True)
    producer.start()
    player = None
    pending = deque()
    error = None
    finished = False
    first_ready = None
    playing = False

    def buffered():
        return sum(len(it[1]) / it[2] + it[3] for it in pending if it[0] == "clip")

    try:
        while True:
            if worker is not None and worker._stop_requested:
                return
            try:
                # don't sit on the queue while there's audio ready to play
                item = clips.get_nowait() if pending and playing else clips.get(timeout=0.05)
            except queue.Empty:
                item = False
            if item is None:
                finished = True
            elif item is not False:
                if item[0] == "error":
                    error, finished = item[1], True
                else:
                    pending.append(item)

            if not playing:
                while pending and pending[0][0] == "pause":
                    pending.popleft()          # no silence before the first word
                if not pending:
                    if finished:
                        break
                    continue
                if first_ready is None:
                    first_ready = time.monotonic()
                if not (finished or pace.can_start(buffered())
                        or time.monotonic() - first_ready >= KOKORO_MAX_PREBUFFER):
                    continue
                playing = True

            while pending:
                if worker is not None and worker._stop_requested:
                    return
                kind, *rest = pending.popleft()
                if kind == "pause":
                    if player is not None and player.streaming:
                        player.play(np.zeros(int(rest[0] * player.sample_rate),
                                             dtype=np.float32), player.sample_rate)
                    elif worker is None:
                        time.sleep(rest[0])
                    else:
                        _interruptible_sleep(worker, rest[0])
                    continue
                samples, sample_rate, pause = rest
                if pause > 0:
                    samples = np.concatenate(
                        [samples, np.zeros(int(pause * sample_rate), dtype=np.float32)])
                if player is None:
                    player = _open_player(sample_rate, worker)
                if worker is not None and not getattr(worker, "_started_emitted", False):
                    worker._started_emitted = True
                    worker.started_speaking.emit()
                player.play(samples, sample_rate)
                if not player.streaming:
                    break                      # collect what arrived meanwhile
            if finished and not pending:
                break
        if player is not None:
            player.drain()
        if error is not None:
            raise error
    finally:
        halt.set()
        if player is not None:
            try:
                player.close()
            except Exception:  # noqa: BLE001
                pass
        producer.join(timeout=5)


def _remove_quietly(path):
    for _ in range(5):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except OSError:          # Windows: still held by the player a moment
            time.sleep(0.05)


def _get_piper_voice(model_path):
    """Lazily load (and cache) a Piper neural voice model. Raises if the
    piper-tts package isn't installed or the model file is missing --
    callers should catch and fall back to the classic SAPI path."""
    voice = _piper_voice_cache.get(model_path)
    if voice is not None:
        return voice
    if not os.path.isfile(model_path):
        raise FileNotFoundError(
            f"Piper voice model not found at {model_path!r}. Run "
            f"'python setup_piper_voice.py' once to download it, or set "
            f"USE_PIPER_VOICE = False to use a classic Windows voice "
            f"instead.")
    from piper import PiperVoice
    voice = PiperVoice.load(model_path)
    _piper_voice_cache[model_path] = voice
    return voice


def _speak_with_piper(text, model_path, rate=None, volume=None, worker=None):
    """Synthesize `text` with a local Piper neural voice and play it back
    -- fully offline, bypassing Windows SAPI/Narrator entirely (so it
    isn't subject to the restrictions that keep "Natural" voices locked
    to Narrator). Raises on any failure; caller is expected to catch and
    fall back to the classic voice path.

    Playback is started *asynchronously* and then waited out in a
    pollable loop (rather than one blocking call) specifically so it can
    actually be interrupted: a cross-thread winsound.PlaySound(None,
    SND_PURGE) call reliably stops asynchronous playback, but does not
    reliably stop a synchronous/blocking PlaySound() call made on another
    thread -- so a blocking call here would make
    SpeechWorker.request_stop() a no-op in practice.

    If `worker` (the owning SpeechWorker) is given, its `started_speaking`
    signal is emitted right before audio playback actually begins (after
    the voice model has loaded and the text has been synthesized, which
    can take a noticeable beat) -- this is what the circle's "talking"
    animation is synced to, instead of starting the instant the reply
    text arrives. Its `_stop_requested` flag is also checked, both before
    playback starts (skips it entirely if already cancelled) and while
    waiting for it to finish (cuts it short).
    """
    import tempfile
    import wave

    voice = _get_piper_voice(model_path)

    syn_config = None
    try:
        from piper import SynthesisConfig
        if volume is not None or rate is not None:
            kwargs = {}
            if volume is not None:
                kwargs["volume"] = max(0.0, min(1.0, volume))
            if rate is not None:
                # Piper's length_scale is inverse-speed (>1 slower, <1
                # faster), unlike SAPI's words-per-minute -- this is a
                # rough mapping around a ~175 wpm baseline at scale 1.0.
                kwargs["length_scale"] = max(
                    0.3, min(3.0, 175.0 / max(rate, 1)))
            syn_config = SynthesisConfig(**kwargs)
    except ImportError:
        syn_config = None

    out_path = os.path.join(tempfile.gettempdir(), "friday_piper_tts.wav")
    with wave.open(out_path, "wb") as wav_file:
        if syn_config is not None:
            voice.synthesize_wav(text, wav_file, syn_config=syn_config)
        else:
            voice.synthesize_wav(text, wav_file)

    if worker is not None and worker._stop_requested:
        return  # interrupted before playback even started -- nothing to play

    # Read the clip's own duration back from the file we just wrote, so
    # async playback (below) can be waited out for the right amount of
    # time instead of guessing.
    clip_seconds = None
    try:
        with wave.open(out_path, "rb") as rf:
            clip_seconds = rf.getnframes() / float(rf.getframerate() or 22050)
    except Exception:  # noqa: BLE001
        clip_seconds = None

    # Guarded so a reply split into several cue-separated segments (see
    # _parse_speech_cues) still only ever fires this once, on whichever
    # segment actually starts producing audio first -- not once per
    # segment.
    if worker is not None and not getattr(worker, "_started_emitted", False):
        worker._started_emitted = True
        worker.started_speaking.emit()

    if sys.platform == "win32":
        import winsound
        if worker is not None:
            # Tags this worker as currently playing through winsound, so
            # SpeechWorker.request_stop() (called from the UI thread when
            # the circle is clicked) knows winsound.PlaySound(None,
            # SND_PURGE) is the right way to cut this specific playback
            # short -- that call is safe cross-thread (plain Win32 API,
            # not raw COM), unlike the SAPI backends below.
            worker._active_backend = "winsound"
        if clip_seconds is not None:
            winsound.PlaySound(
                out_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elapsed = 0.0
            step = 0.05
            target = clip_seconds + 0.2  # small buffer for the tail end
            while elapsed < target:
                if worker is not None and worker._stop_requested:
                    break
                time.sleep(step)
                elapsed += step
        else:
            # Couldn't read the clip's own duration back for some reason
            # -- fall back to a plain blocking call rather than guessing
            # (not interruptible in this fallback case, but still speaks).
            winsound.PlaySound(out_path, winsound.SND_FILENAME)
    # On non-Windows dev/test environments there's no stdlib blocking
    # playback API to rely on -- the WAV is still written successfully,
    # which is enough for tests to verify the synthesis path works.



def _find_onecore_voice_token(name_substring):
    """Look up a Windows 10/11 "Natural"/neural voice (e.g. a voice pack
    like "Microsoft Ryan (Natural)") by a case-insensitive substring of
    its name.

    These newer voices live under a different registry category
    (Speech_OneCore) than the classic "Desktop" SAPI5 voices (plain
    Speech) that pyttsx3's getProperty("voices") looks at -- so they're
    completely invisible to pyttsx3 (and to list_voices.py's classic
    listing) even though Narrator/Windows' own voice picker sees them
    fine. Returns a raw SAPI token object if a match is found (which can
    be assigned straight to an SpVoice.Voice property), or None if it's
    missing, this isn't Windows, or pywin32 isn't installed.
    """
    import win32com.client
    wanted = name_substring.lower()
    # Per-machine voices are the common case; per-user is checked too in
    # case a voice pack installed itself there instead (observed with
    # some Store-delivered voice packages).
    for category_id in (
        r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices",
        r"HKEY_CURRENT_USER\SOFTWARE\Microsoft\Speech_OneCore\Voices",
    ):
        try:
            cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
            cat.SetId(category_id, False)
            tokens = cat.EnumerateTokens()
        except Exception:  # noqa: BLE001
            continue
        for i in range(tokens.Count):
            token = tokens.Item(i)
            name = ""
            try:
                name = token.GetAttribute("Name")
            except Exception:  # noqa: BLE001
                pass
            if not name:
                try:
                    name = token.GetDescription()
                except Exception:  # noqa: BLE001
                    continue
            if wanted in (name or "").lower():
                return token
    return None



def _speak_with_onecore_voice(text, token, rate=None, volume=None, worker=None):
    """Speak `text` through a raw SAPI SpVoice pointed at a OneCore
    voice `token` (see _find_onecore_voice_token) -- bypassing pyttsx3
    entirely, since its own voice picker can't address these tokens.

    Speaks asynchronously and polls for completion, instead of one
    blocking Speak() call, so an interruption request (`worker`'s
    `_stop_requested` flag, set from the UI thread when the circle is
    clicked mid-reply) can be noticed and acted on from right here, on
    this same thread -- the SAPI COM voice object this function creates
    isn't safe to reach into from a different thread, so the actual stop
    deliberately happens in this polling loop rather than in
    SpeechWorker.request_stop() itself. Still effectively synchronous
    from the caller's point of view: this call doesn't return until
    speech finishes naturally or is cut short.
    """
    import win32com.client
    raw_voice = win32com.client.Dispatch("SAPI.SpVoice")
    raw_voice.Voice = token
    if rate is not None:
        # SAPI's native Rate is -10 (slowest) .. 10 (fastest), not words
        # per minute -- this is a rough linear approximation around a
        # ~200 wpm baseline at Rate 0, good enough for "a bit faster/
        # slower", not an exact wpm match.
        raw_voice.Rate = max(-10, min(10, round((rate - 200) / 15)))
    if volume is not None:
        raw_voice.Volume = max(0, min(100, round(volume * 100)))

    SVSF_ASYNC = 1
    SVSF_PURGE_BEFORE_SPEAK = 2
    SPRS_IS_SPEAKING = 2

    raw_voice.Speak(text, SVSF_ASYNC)
    # Guarded the same way as _speak_with_piper's equivalent emit above --
    # see that comment.
    if worker is not None and not getattr(worker, "_started_emitted", False):
        worker._started_emitted = True
        worker.started_speaking.emit()
    while True:
        if worker is not None and worker._stop_requested:
            try:
                raw_voice.Speak("", SVSF_PURGE_BEFORE_SPEAK)
            except Exception:  # noqa: BLE001
                pass
            break
        try:
            running = raw_voice.Status.RunningState
        except Exception:  # noqa: BLE001
            break  # can't check anymore -- assume it's done rather than loop forever
        if running != SPRS_IS_SPEAKING:
            break
        time.sleep(0.05)


# -------------------------------------------------------------------------
# Speech-delivery cues: speech_delivery.md tells the LLM it may write a
# small set of bracket "stage direction" cues (`[pause]`, `[sighs]`,
# `[whispers]`, ...) to make replies sound more human. Neither Piper nor
# classic SAPI/pyttsx3 can actually perform a sigh, a chuckle, or a true
# mid-sentence prosody change -- there's no feature for that, and reading
# the bracket text aloud as literal words would sound broken -- so every
# recognized cue is converted here into the nearest honest mechanical
# equivalent instead: a real timed beat of silence (sized to the cue),
# and, for `[whispers]`/`[voice softens]` specifically, a temporary volume
# drop on the words that immediately follow it. The cue text itself is
# never spoken and never shown anywhere (see _strip_cues_for_display for
# anywhere the reply is actually displayed, e.g. the IDE's chat panel).
#
# (seconds, volume_scale_for_the_text_right_after | None)
_KNOWN_SPEECH_CUES = {
    "pause": (0.35, None),
    "brief pause": (0.2, None),
    "long pause": (0.75, None),
    "inhales": (0.25, None),
    "deep breath": (0.5, None),
    "exhales": (0.25, None),
    "sighs": (0.4, None),
    "soft sigh": (0.3, None),
    "hmm": (0.15, None),
    "chuckles": (0.3, None),
    "laughs softly": (0.35, None),
    "clears throat": (0.3, None),
    "whispers": (0.1, 0.55),
    "voice softens": (0.1, 0.7),
    "voice trembles": (0.15, None),
}
_DEFAULT_UNKNOWN_CUE = (0.2, None)  # any other short bracket "[...]" tag

# A short, word-like bracket tag not immediately followed by "(" -- the
# lookahead avoids ever matching a markdown link like "[text](url)".
_CUE_TAG_RE = re.compile(r"\[([a-zA-Z][a-zA-Z '\-]{0,40})\](?!\()")

# Pause-family cues are the only ones that still imply something useful
# when a reply is *displayed* as text rather than spoken (see
# _strip_cues_for_display) -- an ellipsis reads naturally in their place;
# every other cue is simply dropped from displayed text.
_PAUSE_DISPLAY_TAGS = {"pause", "brief pause", "long pause"}


def _parse_speech_cues(text):
    """Splits raw reply text (which may contain the bracket cues
    speech_delivery.md tells the LLM it can use) into an ordered list of
    ops for SpeechWorker to actually perform:
      {"type": "speak", "text": str, "volume_scale": float}
      {"type": "pause", "seconds": float}
    Empty/whitespace-only spoken chunks are dropped. Unrecognized cues
    still produce a short generic pause rather than being read aloud --
    better to under-react to an unexpected tag than to ever speak one
    literally.
    """
    ops = []
    pos = 0
    pending_volume_scale = 1.0
    for m in _CUE_TAG_RE.finditer(text):
        chunk = text[pos:m.start()]
        if chunk.strip():
            ops.append({"type": "speak", "text": chunk.strip(),
                        "volume_scale": pending_volume_scale})
            pending_volume_scale = 1.0  # only carries into the next chunk
        tag = re.sub(r"\s+", " ", m.group(1).strip().lower())
        pause_s, vol_scale = _KNOWN_SPEECH_CUES.get(tag, _DEFAULT_UNKNOWN_CUE)
        if pause_s:
            ops.append({"type": "pause", "seconds": pause_s})
        if vol_scale is not None:
            pending_volume_scale = vol_scale
        pos = m.end()
    tail = text[pos:]
    if tail.strip():
        ops.append({"type": "speak", "text": tail.strip(),
                    "volume_scale": pending_volume_scale})
    return ops


def _strip_cues_for_display(text):
    """Returns `text` with every bracket speech-delivery cue removed --
    for anywhere a reply is actually shown as readable text (the IDE's
    "Friday AI Chat" panel, or the floating circle's own fallback
    "how long would this take to read" estimate) rather than spoken.
    Pause-family cues become a plain ellipsis, so a beat is still implied
    visually; everything else is simply dropped. The exact same cue text
    is parsed again, separately, for real timed pauses + volume ducking
    when a reply is spoken aloud instead -- see _parse_speech_cues.
    """
    def _sub(m):
        tag = re.sub(r"\s+", " ", m.group(1).strip().lower())
        return "\u2026" if tag in _PAUSE_DISPLAY_TAGS else ""

    cleaned = _CUE_TAG_RE.sub(_sub, text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+([.,!?;:])", r"\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _interruptible_sleep(worker, seconds):
    """time.sleep(seconds), but checked in small steps against
    `worker._stop_requested` so a mid-reply interruption (clicking the
    circle while Friday is talking) can actually cut a cue-pause short
    instead of silently finishing it out."""
    step = 0.05
    elapsed = 0.0
    while elapsed < seconds:
        if worker is not None and worker._stop_requested:
            return
        time.sleep(min(step, seconds - elapsed))
        elapsed += step

# Last resort when Piper and pyttsx3 both can't speak: the voice the OS
# itself ships (Windows: System.Speech through PowerShell, which needs no
# pip packages; macOS: `say`; Linux: spd-say / espeak-ng / espeak).
SYSTEM_VOICE_FALLBACK = True


def _system_voice_command(text_path):
    import shutil
    if sys.platform == "win32":
        voice = (TTS_VOICE_NAME or "").replace("'", "''")
        rate = ""
        if TTS_RATE is not None:
            # SAPI's Rate is -10..10 around ~175 wpm
            rate = f"$s.Rate = {max(-10, min(10, int(round((TTS_RATE - 175) / 15))))}; "
        volume = ""
        if TTS_VOLUME is not None:
            volume = f"$s.Volume = {max(0, min(100, int(TTS_VOLUME * 100)))}; "
        path = text_path.replace("'", "''")
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$want = '{voice}'; "
            "if ($want) { $v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and "
            "$_.VoiceInfo.Name -like ('*' + $want + '*') } | Select-Object -First 1; "
            "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) } }; "
            + rate + volume +
            f"$s.Speak([IO.File]::ReadAllText('{path}', [Text.Encoding]::UTF8))")
        exe = shutil.which("powershell") or shutil.which("pwsh") or "powershell"
        return [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-Command", script]
    if sys.platform == "darwin" and shutil.which("say"):
        return ["say", "-f", text_path]
    for exe, args in (("spd-say", ["-w"]), ("espeak-ng", ["-f"]), ("espeak", ["-f"])):
        found = shutil.which(exe)
        if found:
            if exe == "spd-say":
                with open(text_path, encoding="utf-8") as fh:
                    return [found, *args, fh.read()]
            return [found, *args, text_path]
    raise RuntimeError("no built-in system voice was found")


def _speak_with_system_voice(text, worker=None):
    """Speak `text` with the OS's own voice in a child process; blocks until
    it finishes. Interruptible: SpeechWorker.request_stop() kills the
    process. Raises if the voice couldn't be started or it failed."""
    import subprocess
    import tempfile

    fd, text_path = tempfile.mkstemp(prefix="friday_say_", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        command = _system_voice_command(text_path)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        if worker is not None and worker._stop_requested:
            return
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                creationflags=flags)
        if worker is not None:
            worker._active_backend = "process"
            worker._active_handle = proc

        def mark_started():
            if worker is not None and not getattr(worker, "_started_emitted", False):
                worker._started_emitted = True
                worker.started_speaking.emit()

        began = time.monotonic()
        while proc.poll() is None:
            if worker is not None and worker._stop_requested:
                proc.kill()
                break
            # still running after a moment = the voice really is speaking
            # (a missing voice/assembly fails straight away instead)
            if time.monotonic() - began > 0.6:
                mark_started()
            time.sleep(0.05)
        stopped = worker is not None and worker._stop_requested
        err = b""
        try:
            err = proc.stderr.read() if proc.stderr else b""
        except Exception:  # noqa: BLE001
            pass
        if proc.wait() != 0 and not stopped:
            message = err.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(message[-1] if message else f"exit code {proc.returncode}")
        if not stopped:
            mark_started()   # a short sentence can finish inside 0.6 s
    finally:
        try:
            os.remove(text_path)
        except OSError:
            pass


class SpeechWorker(QThread):
    """Speaks text aloud with the OS's default voice, off the UI thread.

    The text may contain speech_delivery.md's bracket cues (`[pause]`,
    `[sighs]`, `[whispers]`, ...) -- see _parse_speech_cues, which this
    splits the reply into before any backend below ever sees it, so cue
    tags are never themselves spoken as literal words.
    """

    finished_speaking = Signal()
    started_speaking = Signal()

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self._text = text
        self._stop_requested = False
        # Set the instant the first segment of this reply actually starts
        # producing audio, so a reply split into several cue-separated
        # segments still only ever fires started_speaking once (the UI's
        # "talking" animation cares about the reply as a whole, not about
        # each individual segment between pauses).
        self._started_emitted = False
        # Which backend is actively playing audio right now, if any --
        # set just before playback starts in whichever branch below ends
        # up speaking, and read by request_stop() (called from the UI
        # thread) to decide how to interrupt it. "sapi_onecore" doesn't
        # use this -- it stops itself cooperatively from its own polling
        # loop instead, since its COM object isn't safe to touch here.
        self._active_backend = None  # "winsound" | "pyttsx3" | "process" | "stream" | None
        self._active_handle = None   # the pyttsx3 engine / the process
        # Why each voice backend that was tried didn't speak, e.g.
        # ["Piper: voice model not found ...", "pyttsx3: No module ..."] --
        # so a caller (the Chat's "Read aloud") can say *why* instead of
        # failing silently.
        self.errors = []

    def request_stop(self):
        """Ask whatever this worker is currently speaking through to stop
        immediately. Called from the UI thread (clicking the circle
        mid-RESPONDING) -- never blocks, never raises. If the active
        backend can't be stopped for some reason, the worker thread is
        simply left to keep running in the background and finish (or
        fail) on its own; the UI has already moved on regardless, since
        nothing waits on this thread.
        """
        self._stop_requested = True
        backend = self._active_backend
        handle = self._active_handle
        try:
            if backend == "winsound":
                import winsound
                # Plain Win32 API, not raw COM -- safe to call cross-thread.
                # Stops whatever winsound is currently playing right now.
                winsound.PlaySound(None, winsound.SND_PURGE)
            elif backend == "pyttsx3" and handle is not None:
                handle.stop()
            elif backend == "process" and handle is not None:
                # the built-in system voice runs in a child process --
                # ending it ends the speech right away
                if handle.poll() is None:
                    handle.kill()
            # "sapi_onecore": nothing to do here -- see
            # _speak_with_onecore_voice, which polls _stop_requested on
            # its own thread instead.
        except Exception:  # noqa: BLE001
            pass

    def _effective_volume(self, base_volume, segment):
        """Combines the configured TTS_VOLUME (or a backend's own default
        of effectively 1.0 when that's None) with a segment's
        volume_scale (see _parse_speech_cues -- only [whispers]/
        [voice softens] ever set this to anything but 1.0). Returns None
        -- meaning "leave the backend's own default alone" -- only when
        there's truly nothing to apply, so a normal reply with no
        whisper cues behaves exactly as before this feature existed.
        """
        scale = segment.get("volume_scale", 1.0)
        if scale == 1.0 and base_volume is None:
            return None
        return max(0.0, min(1.0, (base_volume if base_volume is not None else 1.0) * scale))

    def _speak_segments_piper(self, segments):
        """Speaks every "speak" op through Piper, honoring "pause" ops as
        real timed silence in between. Raises only if the very first
        spoken segment fails -- at that point nothing has been said yet,
        so it's still safe for the caller to fall back to the classic
        Windows voice for the whole reply. A failure on a *later* segment
        (after Piper has already spoken something) instead just stops
        here rather than risking the reply being spoken twice via a
        fallback.
        """
        said_something = False
        for seg in segments:
            if self._stop_requested:
                return
            if seg["type"] == "pause":
                _interruptible_sleep(self, seg["seconds"])
                continue
            text = seg["text"]
            if not text:
                continue
            volume = self._effective_volume(TTS_VOLUME, seg)
            try:
                _speak_with_piper(
                    text, PIPER_VOICE_MODEL,
                    rate=TTS_RATE, volume=volume, worker=self)
                said_something = True
            except Exception:
                if not said_something:
                    raise  # nothing played yet -- safe to fall back entirely
                return  # already spoke part of this reply -- stop, don't duplicate

    def _note_error(self, backend, exc):
        detail = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        self.errors.append(f"{backend}: {detail}")

    def _speak_segments_kokoro(self, segments):
        """The whole cue-segmented reply in Friday's Kokoro voice, as one
        continuous stream (pauses included) -- see _speak_ops_with_kokoro."""
        ops = []
        for seg in segments:
            if seg["type"] == "pause":
                ops.append(("pause", seg["seconds"]))
            elif seg["text"]:
                ops.append(("speak", seg["text"], self._effective_volume(TTS_VOLUME, seg)))
        try:
            _speak_ops_with_kokoro(ops, worker=self)
        except Exception:
            if not self._started_emitted:
                raise           # nothing played yet -- safe to fall back
            # already spoke part of this reply: stop rather than repeat it

    def run(self):
        try:
            self._run_backends()
            if (not self._started_emitted and not self._stop_requested
                    and SYSTEM_VOICE_FALLBACK):
                # Neither Piper nor pyttsx3 produced a sound (not installed,
                # model missing, a COM/driver error...). Every OS ships a
                # voice of its own -- use it rather than staying silent.
                text = " ".join(seg["text"] for seg in _parse_speech_cues(self._text)
                                if seg["type"] == "speak" and seg["text"]).strip()
                if text:
                    try:
                        _speak_with_system_voice(text, worker=self)
                    except Exception as exc:  # noqa: BLE001
                        self._note_error("System voice", exc)
        except Exception as exc:  # noqa: BLE001
            self._note_error("Speech", exc)
        finally:
            if self.errors and not self._started_emitted:
                print("[speech] nothing was spoken: " + " | ".join(self.errors),
                      file=sys.stderr, flush=True)
            self.finished_speaking.emit()

    def _run_backends(self):
        com_initialized = False
        try:
            if self._stop_requested:
                return

            segments = _parse_speech_cues(self._text)
            if not segments:
                return

            if USE_KOKORO_VOICE:
                kokoro_ready = False
                try:
                    _get_kokoro()  # pre-flight: package, model files, voice name
                    kokoro_ready = True
                except Exception as exc:  # noqa: BLE001
                    self._note_error("Kokoro", exc)
                if kokoro_ready:
                    try:
                        self._speak_segments_kokoro(segments)
                    except Exception as exc:  # noqa: BLE001
                        self._note_error("Kokoro", exc)
                    if self._started_emitted or self._stop_requested:
                        return
                    # Kokoro loaded but never played -- try the next voice.

            if USE_PIPER_VOICE:
                piper_ready = False
                try:
                    _get_piper_voice(PIPER_VOICE_MODEL)  # pre-flight only
                    piper_ready = True
                except Exception as exc:  # noqa: BLE001
                    self._note_error("Piper", exc)
                    piper_ready = False
                if piper_ready:
                    try:
                        self._speak_segments_piper(segments)
                    except Exception as exc:  # noqa: BLE001
                        # _speak_segments_piper only raises when nothing
                        # was said yet -- so falling back below can't
                        # repeat anything.
                        self._note_error("Piper", exc)
                    if self._started_emitted or self._stop_requested:
                        return
                    # Piper loaded but never produced audio: fall through
                    # to the classic Windows voice instead of going silent.

            if self._stop_requested:
                return

            # SAPI5 (Windows TTS) relies on COM, which needs to be
            # initialized on whichever thread uses it. pywin32 (pulled in
            # automatically by pyttsx3 on Windows) provides this.
            try:
                import pythoncom
                pythoncom.CoInitialize()
                com_initialized = True
            except ImportError:
                pass  # not on Windows / pywin32 not available — fine elsewhere

            import pyttsx3

            engine = pyttsx3.init()
            if TTS_RATE is not None:
                engine.setProperty("rate", TTS_RATE)
            if TTS_VOLUME is not None:
                engine.setProperty("volume", TTS_VOLUME)
            onecore_token = None
            if TTS_VOICE_NAME:
                wanted = TTS_VOICE_NAME.lower()
                matched_classic = False
                for voice in engine.getProperty("voices"):
                    if wanted in (voice.name or "").lower():
                        engine.setProperty("voice", voice.id)
                        matched_classic = True
                        break
                if not matched_classic:
                    # Not one of the classic "Desktop" voices pyttsx3 can
                    # see -- it might still be a newer Windows "Natural"
                    # voice pack (e.g. "Microsoft Ryan (Natural)"), which
                    # lives in a registry spot pyttsx3 never looks at.
                    try:
                        onecore_token = _find_onecore_voice_token(
                            TTS_VOICE_NAME)
                    except Exception:  # noqa: BLE001
                        onecore_token = None
                # If neither matches, silently keep the system default
                # rather than erroring out — speech still works either way.

            if self._stop_requested:
                return

            base_volume = TTS_VOLUME

            if onecore_token is not None:
                said_something = False
                fell_back = False
                try:
                    for seg in segments:
                        if self._stop_requested:
                            return
                        if seg["type"] == "pause":
                            _interruptible_sleep(self, seg["seconds"])
                            continue
                        text = seg["text"]
                        if not text:
                            continue
                        volume = self._effective_volume(base_volume, seg)
                        _speak_with_onecore_voice(
                            text, onecore_token,
                            rate=TTS_RATE, volume=volume, worker=self)
                        said_something = True
                except Exception:  # noqa: BLE001
                    fell_back = True
                if fell_back and not said_something and not self._stop_requested:
                    # Nothing was said yet via the OneCore voice -- safe to
                    # fall back to whatever pyttsx3 already has configured,
                    # for the whole reply, same as before this feature.
                    self._active_backend = "pyttsx3"
                    self._active_handle = engine
                    for seg in segments:
                        if self._stop_requested:
                            break
                        if seg["type"] == "pause":
                            _interruptible_sleep(self, seg["seconds"])
                            continue
                        text = seg["text"]
                        if not text:
                            continue
                        if not self._started_emitted:
                            self._started_emitted = True
                            self.started_speaking.emit()
                        engine.say(text)
                        engine.runAndWait()
            else:
                self._active_backend = "pyttsx3"
                self._active_handle = engine
                default_volume = engine.getProperty("volume")
                for seg in segments:
                    if self._stop_requested:
                        break
                    if seg["type"] == "pause":
                        _interruptible_sleep(self, seg["seconds"])
                        continue
                    text = seg["text"]
                    if not text:
                        continue
                    scale = seg.get("volume_scale", 1.0)
                    if scale != 1.0:
                        try:
                            engine.setProperty(
                                "volume",
                                max(0.0, min(1.0, (default_volume or 1.0) * scale)))
                        except Exception:  # noqa: BLE001
                            pass
                    if not self._started_emitted:
                        self._started_emitted = True
                        self.started_speaking.emit()
                    engine.say(text)
                    engine.runAndWait()
                    if scale != 1.0:
                        try:
                            engine.setProperty("volume", default_volume)
                        except Exception:  # noqa: BLE001
                            pass
            engine.stop()
        except Exception as exc:  # noqa: BLE001
            # If this TTS isn't available, note why -- run() then tries the
            # OS's own voice; the text reply is already shown regardless.
            self._note_error("pyttsx3", exc)
        finally:
            if com_initialized:
                try:
                    import pythoncom
                    pythoncom.CoUninitialize()
                except Exception:
                    pass


# -------------------------------------------------------------------------
# Voice input: wake word + speech-to-text ("listen" stage, replaces typing
# as the default way in). Microphone capture (recording when you start/stop
# talking, ambient-noise calibration) is still handled by the
# SpeechRecognition package — it's good at that part and needs no changes.
# The actual transcription step runs locally through `faster-whisper` (a
# fast CTranslate2 build of OpenAI's Whisper model) so hearing you doesn't
# depend on an internet connection or a cloud service. If faster-whisper
# isn't installed, or its one-time model download never completed (no
# internet the first time Friday ran), transcription quietly falls back to
# the free, keyless Google Web Speech API instead — voice input still
# works, just back to needing a connection. Say the wake word, then either
# the whole request in one breath ("Friday, what's the weather?") or pause
# after it and answer once Friday acknowledges you.
# -------------------------------------------------------------------------
ENABLE_VOICE_MODE = True  # set False to go back to click-to-type-only, no mic used at all

# faster-whisper model settings. "small.en" trades a little speed for
# meaningfully better accuracy than "base.en" on real conversational
# speech (names, longer sentences, accents) -- still comfortably fast on
# a plain CPU for short spoken commands. Every size downloads once (to
# the standard Hugging Face cache folder) the first time Friday starts
# listening, then loads from disk after that. If replies ever feel
# sluggish to start on an older machine, drop back to "base.en" or
# "tiny.en"; if you want even higher accuracy and don't mind a slower
# first-token latency, "medium.en" is the next step up.
WHISPER_MODEL_SIZE = "small.en"
WHISPER_COMPUTE_TYPE = "int8"   # fast on CPU; use "float16"/"int8_float16" if you have a GPU
WHISPER_DEVICE = "cpu"
WHISPER_BEAM_SIZE = 3           # Faster than the default five-beam search while
                                 # retaining useful accuracy for conversational input.
WHISPER_INITIAL_PROMPT = (
    "The assistant's name is Friday. The wake phrase is Friday."
)

# Common ways speech recognition mishears "Friday" — add more here if
# you notice it missing yours. Matched as a substring against the
# lowercased, punctuation-stripped transcript.
WAKE_WORDS = [
    "friday", "fry day", "fri day", "fridays",
    "hey friday", "hey fry day",
]

# Played (spoken) once the wake word is heard with nothing said after it,
# while the circle shows it's actively listening for the actual request.
WAKE_ACK_PHRASES = [
    "Sir?", "Yes, sir?", "I'm listening.", "Go ahead.", "At your service.",
    "Yes?", "Right here.",
]

# Say something containing one of these (after the wake word) to bring the
# typed text box back up instead of speaking your request.
TEXT_CHAT_TRIGGER_PHRASES = [
    "bring up text chat", "bring up the text chat", "show text chat",
    "open text chat", "open the text box", "open text box",
    "switch to typing", "switch to text", "text mode", "let me type",
    "bring up the keyboard",
]

COMMAND_CAPTURE_TIMEOUT_MS = 8000  # how long to wait for the actual request after the wake-word ack

# How long a silence has to last before SpeechRecognition decides you've
# finished talking and stops recording. SpeechRecognition's own default
# (0.8s) is tuned for short commands and cuts people off mid-sentence on
# any normal thinking/breathing pause -- raised here so a pause doesn't
# get mistaken for the end of what you're saying.
WAKE_PAUSE_THRESHOLD_SECONDS = 0.8
COMMAND_PAUSE_THRESHOLD_SECONDS = 1.5
PAUSE_THRESHOLD_SECONDS = COMMAND_PAUSE_THRESHOLD_SECONDS

# Hard ceiling on how long a single utterance can be recorded, regardless
# of pauses -- generous enough for a full sentence or two without letting
# a stuck/open mic record forever.
PHRASE_TIME_LIMIT_SECONDS = 20


def _normalize_for_wake_check(text):
    """Lowercases and strips punctuation, collapsing whitespace, so wake
    word / trigger-phrase matching is forgiving about exact wording."""
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _extract_wake_command(text):
    """Checks normalized `text` for the wake word. Returns (True, trailing)
    if found, where `trailing` is whatever was said right after it in the
    same breath (may be ""); returns (False, "") if the wake word wasn't
    said at all."""
    normalized = _normalize_for_wake_check(text)
    # Longest phrases first, so e.g. "friday" matches fully instead of "friday"
    # matching its first two characters and leaving "01 ..." as "trailing".
    for phrase in sorted(WAKE_WORDS, key=len, reverse=True):
        idx = normalized.find(phrase)
        if idx != -1:
            return True, normalized[idx + len(phrase):].strip()
    return False, ""


# -------------------------------------------------------------------------
# Voice cross-check confirmation: speech-to-text is never perfect, and a
# misheard word in a long or consequential request (vs. a quick question)
# is a lot more costly to act on by mistake. Any spoken request that trips
# either trigger below gets summarized back as a short yes/no question
# first ("...is that right?") instead of being acted on immediately —
# typed input skips this entirely, since there's no transcription risk to
# guard against there. See AIWorker(summarize_only=True) for how the
# summary itself gets generated, and _handle_voice_command/
# _on_confirmation_reply in CircleOverlay for the actual flow.
# -------------------------------------------------------------------------

# Any spoken request at least this many words long triggers the
# cross-check, regardless of what it's asking for.
CONFIRMATION_WORD_THRESHOLD = 14

# Any of these appearing (as a whole word) triggers the cross-check too,
# even in a short request — these usually mean "go DO something" rather
# than "tell me something", and an acted-on mistake is costlier than an
# answered-wrong one.
CONFIRMATION_ACTION_VERBS = [
    "create", "build", "make", "write", "generate", "implement", "add",
    "install", "run", "execute", "open", "edit", "modify", "update",
    "refactor", "fix", "rename", "move", "delete", "remove", "change",
    "setup", "set up", "configure", "save", "replace", "convert", "deploy",
]

# Phrases that count as confirming Friday's summary was correct, checked as
# whole words/phrases against the normalized reply.
CONFIRMATION_AFFIRMATIVE_PHRASES = [
    "yes", "yeah", "yep", "yup", "correct", "thats right", "thats it",
    "right", "sure", "go ahead", "do it", "confirmed", "affirmative",
    "exactly", "ok", "okay", "please do", "sounds right", "thats correct",
]


def _needs_confirmation(text):
    """True if a spoken request should be summarized back for a yes/no
    before Friday acts on it -- see the constants above for the two
    triggers (long, or action-sounding). Never called for typed input."""
    normalized = _normalize_for_wake_check(text)
    if not normalized:
        return False
    if len(normalized.split()) >= CONFIRMATION_WORD_THRESHOLD:
        return True
    return any(
        re.search(rf"\b{re.escape(verb)}\b", normalized)
        for verb in CONFIRMATION_ACTION_VERBS
    )


def _is_affirmative(text):
    """True if a short spoken reply counts as confirming Friday's summary
    was correct. Anything else (a plain "no", a correction, silence,
    an unrelated new request) is treated as "not confirmed" -- see
    _on_confirmation_reply, which asks the user to just restate it."""
    normalized = _normalize_for_wake_check(text)
    if not normalized:
        return False
    return any(
        re.search(rf"\b{re.escape(phrase)}\b", normalized)
        for phrase in CONFIRMATION_AFFIRMATIVE_PHRASES
    )


# The user-turn prompt swapped in for AIWorker(summarize_only=True) calls
# -- deliberately phrased as a meta-instruction so the model paraphrases
# the request back as a question instead of acting on it. SYSTEM_PROMPT
# (personality.md) is still used as the system instruction underneath
# this, so the confirmation question still sounds like Friday.
CONFIRMATION_SUMMARY_INSTRUCTION = (
    "The user just said this to you by voice, transcribed by "
    "speech-to-text (so it may contain mistranscribed words): "
    "\"{command}\"\n\n"
    "Do NOT perform this request and do NOT call any tools. Instead, "
    "reply with ONLY a single short, natural, spoken-style confirmation "
    "question that restates in your own words what you understood the "
    "request to be, so the user can confirm you heard it correctly "
    "before you act on it. One sentence. No preamble, no tool calls, no "
    "extra commentary -- just the confirmation question itself."
)


def _load_whisper_model():
    """Loads the local faster-whisper model once, up front. Returns the
    model, or None if faster-whisper isn't installed, or its one-time
    download/load fails for any reason (e.g. no internet the very first
    time Friday ever listens) -- callers treat None as "fall back to the
    cloud API", not as a fatal error, so voice input still works either
    way."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    try:
        return WhisperModel(WHISPER_MODEL_SIZE, device=WHISPER_DEVICE,
                            compute_type=WHISPER_COMPUTE_TYPE)
    except Exception:
        return None


def _transcribe_locally(whisper_model, audio):
    """Runs one SpeechRecognition AudioData clip through the local
    faster-whisper model and returns the transcribed text (which may
    legitimately be "" for a clip with no real speech in it). Returns
    None -- not "" -- if local transcription itself isn't usable right
    now (model never loaded, or this specific clip errored), which
    callers use as the signal to fall back to the cloud API instead.
    A plain float32 PCM array is handed to faster-whisper directly
    (skipping its optional ffmpeg-based decoder entirely), so no extra
    system dependency beyond faster-whisper itself is needed."""
    if whisper_model is None:
        return None
    try:
        import numpy as np
        raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _info = whisper_model.transcribe(
            samples, language="en", beam_size=WHISPER_BEAM_SIZE,
            initial_prompt=WHISPER_INITIAL_PROMPT,
            condition_on_previous_text=False)
        return "".join(segment.text for segment in segments).strip()
    except Exception:
        return None


class VoiceListenWorker(QThread):
    """Continuously captures one spoken phrase at a time from the default
    microphone and reports back whatever it understood, off the UI thread,
    until stopped. Deliberately knows nothing about wake words or
    commands -- CircleOverlay decides what any given phrase means; this is
    just a "listen once, report the text" loop that keeps going forever
    (staying quiet whenever paused, e.g. while Friday itself is talking, so it
    never picks up its own voice). Transcription itself runs locally via
    faster-whisper, loaded once up front here, with the free Google Web
    Speech API as an automatic fallback if that's ever unavailable."""

    heard = Signal(str)            # non-empty recognized text
    mic_unavailable = Signal(str)  # friendly reason; the loop exits after this

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_requested = False
        self._paused = True  # CircleOverlay calls resume() once it's ready
        self._command_capture = False

    def stop(self):
        self._stop_requested = True

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def set_command_capture(self, active):
        """Use a longer end-of-phrase pause while waiting for a full request."""
        self._command_capture = bool(active)

    def run(self):
        # PyAudio (needed internally by SpeechRecognition's Microphone) has
        # no prebuilt wheel for brand-new CPython versions for a while
        # after each release (e.g. none exist for 3.14 as of this writing —
        # pip tries to compile it from source and fails without Visual C++
        # build tools). PyAudioWPatch is a maintained fork that does publish
        # wheels for newer Pythons sooner; if the real "pyaudio" isn't
        # importable but the fork is, register it under the "pyaudio" name
        # *before* importing speech_recognition, so speech_recognition's own
        # `import pyaudio` (it doesn't know about the fork) transparently
        # picks it up instead. Harmless no-op if real PyAudio is present.
        if "pyaudio" not in sys.modules:
            try:
                import pyaudio  # noqa: F401
            except ImportError:
                try:
                    import pyaudiowpatch
                    sys.modules["pyaudio"] = pyaudiowpatch
                except ImportError:
                    pass  # neither available — the except below reports it

        try:
            import speech_recognition as sr
        except ImportError:
            self.mic_unavailable.emit(
                "Voice mode needs the SpeechRecognition package (and "
                "PyAudio, or PyAudioWPatch on very new Python versions "
                "where PyAudio has no installable wheel yet) — run: "
                "python -m pip install -r requirements.txt"
            )
            return

        try:
            recognizer = sr.Recognizer()
            recognizer.dynamic_energy_threshold = True
            recognizer.pause_threshold = WAKE_PAUSE_THRESHOLD_SECONDS
            mic = sr.Microphone()
            with mic as source:
                recognizer.adjust_for_ambient_noise(source, duration=1)
        except Exception as exc:
            self.mic_unavailable.emit(
                f"Couldn't access a microphone ({exc}) — voice mode is "
                "disabled; click the circle to type instead."
            )
            return

        # Loaded in the background, off this thread, so wake-word listening
        # (below) starts responding immediately instead of sitting blocked
        # for however long the first-time model download/load takes (can be
        # a noticeable delay the very first time a given model size is used,
        # or whenever it changes -- faster-whisper has to fetch a brand new
        # file from scratch). `whisper_holder["model"]` starts as None, so
        # every utterance transparently uses the cloud fallback below until
        # loading finishes, then switches over to local transcription with
        # no restart and no interruption to the listen loop.
        whisper_holder = {"model": None}

        def _load_whisper_in_background():
            whisper_holder["model"] = _load_whisper_model()

        threading.Thread(target=_load_whisper_in_background, daemon=True).start()

        # Consecutive raw-socket failure streak on the cloud-fallback
        # recognizer -- backs the listener off briefly while the network/
        # firewall/proxy keeps resetting the call (see the OSError branch
        # below), so an outage produces quiet retries rather than a crash
        # or a hot error loop. Reset to 0 by any successful transcription.
        cloud_fail_streak = 0

        while not self._stop_requested:
            if self._paused:
                self.msleep(120)
                continue
            try:
                recognizer.pause_threshold = (
                    COMMAND_PAUSE_THRESHOLD_SECONDS
                    if self._command_capture
                    else WAKE_PAUSE_THRESHOLD_SECONDS
                )
                with mic as source:
                    audio = recognizer.listen(
                        source, timeout=3, phrase_time_limit=PHRASE_TIME_LIMIT_SECONDS
                    )
            except sr.WaitTimeoutError:
                continue  # nobody spoke in the last few seconds — keep looping
            except Exception:
                self.msleep(200)
                continue  # transient mic hiccup — keep trying

            if self._paused or self._stop_requested:
                continue  # dropped while we were capturing (e.g. Friday started talking)

            text = _transcribe_locally(whisper_holder["model"], audio)
            if text is None:
                # Local transcription unavailable/failed for this clip —
                # fall back to the free cloud API so voice input still
                # works (just needs a connection this time).
                try:
                    text = recognizer.recognize_google(audio)
                    cloud_fail_streak = 0
                except (sr.UnknownValueError, sr.RequestError):
                    continue  # couldn't transcribe / network hiccup — ignore and keep listening
                except OSError:
                    # Raw socket-level failures (ConnectionResetError,
                    # BrokenPipeError, connect timeouts) escape urllib as
                    # bare OSErrors, NOT as sr.RequestError -- the library
                    # only wraps responses it could actually finish reading.
                    # This exact leak used to kill the whole listener
                    # thread via an uncaught "QThread::run() override"
                    # crash whenever the network/firewall/proxy reset the
                    # fallback call mid-flight (seen live as WinError
                    # 10054 while following a redirect). Swallow it: the
                    # local model or a later retry will land instead, and
                    # a short growing backoff keeps a persistent outage
                    # from hot-looping the endpoint. Voice input simply
                    # stays unavailable for those clips.
                    cloud_fail_streak += 1
                    self.msleep(min(1000 * cloud_fail_streak, 8000))
                    continue

            if text and text.strip():
                self.heard.emit(text.strip())
