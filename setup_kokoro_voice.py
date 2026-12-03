"""One-time setup for Friday's voice: Kokoro TTS, voice bm_daniel
(male, British English) -- fully offline once this has run.

    python setup_kokoro_voice.py            # recommended: full model (~325 MB),
                                            #   best quality AND fastest on a CPU
    python setup_kokoro_voice.py --fp16     # half the download (~165 MB), about as fast
    python setup_kokoro_voice.py --small    # smallest (~115 MB) but ~4x slower on a CPU
    python setup_kokoro_voice.py --no-play  # download only, don't speak a test line
    python setup_kokoro_voice.py --engine sherpa   # force the sherpa-onnx engine
    python setup_kokoro_voice.py --check    # exit code 0 if the voice is ready

What it does:
  1. installs an engine for the Kokoro model -- no PyTorch, no GPU needed:
       * Python 3.10 - 3.14: kokoro-onnx + ONNX Runtime (on 3.14 installed
         the compatible way, see install_commands);
       * Python 3.15+ (ONNX Runtime has no build for it yet), or whenever
         kokoro-onnx can't be installed: sherpa-onnx, which carries its own
         ONNX Runtime, plus espeak (phonemizer + espeakng-loader) so names
         and numbers are pronounced properly;
  2. downloads the Kokoro model + voice pack into the voices/ folder next to
     this file (where overlay_speech.py looks for them);
  3. says a test sentence in Friday's voice.

After that nothing is ever sent anywhere: synthesis runs on your CPU.
To use a different voice change KOKORO_VOICE (and KOKORO_LANG) near the top
of overlay_speech.py -- e.g. "bm_george", "bm_lewis", "bf_emma".
"""
import argparse
import importlib
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
VOICES_DIR = os.path.join(HERE, "voices")
RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
MODELS = {
    "full": ("kokoro-v1.0.onnx", 325_505_369),
    "fp16": ("kokoro-v1.0.fp16.onnx", 163_527_961),
    "small": ("kokoro-v1.0.int8.onnx", 114_119_327),
}
VOICE_PACK = ("voices-v1.0.bin", 28_214_398)
# the same Kokoro v1.0 model packaged for sherpa-onnx (Python 3.15+)
SHERPA_RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
SHERPA_ARCHIVE = ("kokoro-multi-lang-v1_0.tar.bz2", 349_886_476)
SHERPA_DIR_NAME = "kokoro-multi-lang-v1_0"
# what Friday needs from the archive (the rest is Chinese-language data)
SHERPA_KEEP = ("model.onnx", "voices.bin", "tokens.txt", "lexicon-gb-en.txt",
               "lexicon-us-en.txt", "LICENSE", "README.md")
# Kokoro's own pronunciation dictionary (misaki, British English) -- part of
# the sherpa archive; fetched on its own for kokoro-onnx so both engines
# pronounce words the way the model was trained (see kokoro_g2p.py)
LEXICON = ("lexicon-gb-en.txt", 6_366_635)
LEXICON_BASE = "https://huggingface.co/csukuangfj/kokoro-multi-lang-v1_0/resolve/main/"
SHERPA_DEPS = ["sherpa-onnx>=2.0.3", "numpy", "espeakng-loader>=0.2.4",
               "phonemizer>=3.4.0"]
TEST_LINE = ("Hello, I'm Friday. This is my voice now, and it runs entirely "
             "on your computer.")


MIN_KOKORO = (0, 6, 1)
# kokoro-onnx's own dependencies, installed explicitly on Python 3.14+ (see below)
KOKORO_DEPS = ["onnxruntime>=1.20.1", "numpy>=2.0.2", "espeakng-loader>=0.2.4",
               "phonemizer>=3.4.0"]


def _version_tuple(text):
    parts = []
    for piece in str(text).split(".")[:3]:
        digits = "".join(ch for ch in piece if ch.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts + [0] * (3 - len(parts)))


def installed_kokoro_version():
    try:
        from importlib.metadata import version
        return _version_tuple(version("kokoro-onnx"))
    except Exception:  # noqa: BLE001
        return None


def pip(*args):
    command = [sys.executable, "-m", "pip", "install", *args]
    print("  > python -m pip install " + " ".join(args))
    return subprocess.run(command).returncode == 0


def install_commands(python_version=None):
    """The pip steps that give a working kokoro-onnx >= 0.6.1 on this Python.

    kokoro-onnx is pure Python, but its package info says "Python < 3.14".
    On 3.14 a plain `pip install kokoro-onnx` therefore silently picks the
    old 0.4.x, which can't run the current model. Everything it depends on
    does ship Python 3.14 builds, so: install those, then kokoro-onnx itself
    with its version label ignored. (Tested on CPython 3.14.)"""
    python_version = python_version or sys.version_info[:2]
    if tuple(python_version) >= (3, 14):
        return [["--upgrade", *KOKORO_DEPS],
                ["--upgrade", "--no-deps", "--ignore-requires-python", "kokoro-onnx>=0.6.1"]]
    return [["--upgrade", "kokoro-onnx>=0.6.1"]]


def ensure_package():
    current = installed_kokoro_version()
    if current is not None and current >= MIN_KOKORO:
        try:
            importlib.import_module("kokoro_onnx")
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"kokoro-onnx is installed but won't import ({exc}) -- reinstalling.")
    elif current is not None:
        print("kokoro-onnx %d.%d.%d is too old for Friday's voice model -- upgrading." % current)
    else:
        print("Installing kokoro-onnx (one time) ...")
    if sys.version_info >= (3, 14):
        print(f"  (Python {sys.version_info[0]}.{sys.version_info[1]}: installing it "
              "the 3.14-compatible way)")
    # the 0.4.x line pulled in "phonemizer-fork", which clashes with "phonemizer"
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "phonemizer-fork"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for args in install_commands():
        if not pip(*args):
            print("pip couldn't install kokoro-onnx. Try these yourself:")
            for step in install_commands():
                print("    python -m pip install " + " ".join(step))
            return False
    importlib.invalidate_caches()
    for name in [m for m in sys.modules if m == "kokoro_onnx" or m.startswith("kokoro_onnx.")]:
        del sys.modules[name]
    try:
        importlib.import_module("kokoro_onnx")
    except Exception as exc:  # noqa: BLE001
        print(f"kokoro-onnx still won't import: {exc}")
        return False
    version = installed_kokoro_version()
    if version is None or version < MIN_KOKORO:
        print("kokoro-onnx is still older than 0.6.1 -- run:")
        for step in install_commands():
            print("    python -m pip install " + " ".join(step))
        return False
    print("  kokoro-onnx %d.%d.%d ready." % version)
    return True


def download(name, size, base=RELEASE):
    target = os.path.join(VOICES_DIR, name)
    if os.path.isfile(target) and os.path.getsize(target) == size:
        print(f"  {name}: already downloaded")
        return target
    part = target + ".part"
    print(f"  {name}: downloading {size / 1_000_000:.0f} MB ...")
    request = urllib.request.Request(base + name,
                                     headers={"User-Agent": "friday-setup"})
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=60) as response, open(part, "wb") as out:
        total = int(response.headers.get("Content-Length") or size)
        done = 0
        last = 0.0
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            out.write(block)
            done += len(block)
            now = time.monotonic()
            if now - last > 0.5 or done == total:
                last = now
                rate = done / max(now - started, 0.001) / 1_000_000
                print(f"\r    {done * 100 // max(total, 1):3d}%  "
                      f"{done / 1_000_000:6.1f} / {total / 1_000_000:.1f} MB  "
                      f"({rate:.1f} MB/s)", end="", flush=True)
    print()
    if os.path.getsize(part) != size:
        os.remove(part)
        raise RuntimeError(f"{name} download was incomplete -- run this again")
    os.replace(part, target)
    return target


def onnxruntime_importable():
    try:
        importlib.import_module("onnxruntime")
        return True
    except Exception:  # noqa: BLE001
        return False


def choose_engine(requested="auto", python_version=None):
    """kokoro-onnx where ONNX Runtime exists (Python <= 3.14), else sherpa."""
    if requested in ("kokoro-onnx", "sherpa"):
        return requested
    python_version = tuple(python_version or sys.version_info[:2])
    if python_version >= (3, 15) and not onnxruntime_importable():
        return "sherpa"
    return "kokoro-onnx"


def _import_fresh(name):
    importlib.invalidate_caches()
    for loaded in [m for m in sys.modules if m == name or m.startswith(name + ".")]:
        del sys.modules[loaded]
    return importlib.import_module(name)


def _drop_unusable_kokoro_onnx():
    """kokoro-onnx without ONNX Runtime can never run, and pip would print a
    scary "requires onnxruntime" conflict on every install -- remove it."""
    if installed_kokoro_version() is not None and not onnxruntime_importable():
        print("  removing kokoro-onnx (it can't run without ONNX Runtime on this Python)")
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "kokoro-onnx"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def ensure_sherpa():
    """sherpa-onnx (with its own ONNX Runtime) + espeak for phonemes."""
    missing = []
    for module in ("sherpa_onnx", "phonemizer", "espeakng_loader", "numpy"):
        try:
            importlib.import_module(module)
        except Exception:  # noqa: BLE001
            missing.append(module)
    if not missing:
        _drop_unusable_kokoro_onnx()
        return True
    print(f"Installing sherpa-onnx for Kokoro (one time, Python "
          f"{sys.version_info[0]}.{sys.version_info[1]}) ...")
    _drop_unusable_kokoro_onnx()
    if not pip("--upgrade", *SHERPA_DEPS):
        print("pip couldn't install sherpa-onnx. Try this yourself:")
        print("    python -m pip install --upgrade " + " ".join(SHERPA_DEPS))
        return False
    for module in ("sherpa_onnx", "phonemizer", "espeakng_loader"):
        try:
            _import_fresh(module)
        except Exception as exc:  # noqa: BLE001
            print(f"{module} still won't import: {exc}")
            return False
    print("  sherpa-onnx ready.")
    return True


def sherpa_model_ready():
    folder = os.path.join(VOICES_DIR, SHERPA_DIR_NAME)
    return all(os.path.isfile(os.path.join(folder, name)) for name in SHERPA_KEEP[:5])


def extract_sherpa(archive):
    """Unpack just the files Friday uses into voices/kokoro-multi-lang-v1_0."""
    target = os.path.join(VOICES_DIR, SHERPA_DIR_NAME)
    staging = target + ".part"
    shutil.rmtree(staging, ignore_errors=True)
    os.makedirs(staging)
    print(f"  unpacking {os.path.basename(archive)} ...")
    with tarfile.open(archive, "r:bz2") as tar:
        for member in tar:
            name = member.name.split("/", 1)[-1]
            if not member.isfile() or "/" in name or name not in SHERPA_KEEP:
                continue
            source = tar.extractfile(member)
            with source, open(os.path.join(staging, name), "wb") as out:
                shutil.copyfileobj(source, out, 1 << 20)
    missing = [n for n in SHERPA_KEEP[:5] if not os.path.isfile(os.path.join(staging, n))]
    if missing:
        shutil.rmtree(staging, ignore_errors=True)
        raise RuntimeError(f"the archive is missing {', '.join(missing)}")
    shutil.rmtree(target, ignore_errors=True)
    os.replace(staging, target)
    return target


def download_sherpa():
    if sherpa_model_ready():
        print(f"  {SHERPA_DIR_NAME}: already downloaded")
        return
    archive = download(*SHERPA_ARCHIVE, base=SHERPA_RELEASE)
    extract_sherpa(archive)
    os.remove(archive)
    print(f"  {SHERPA_DIR_NAME}: ready")


def _has_module(name):
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:  # noqa: BLE001
        return False


def voice_ready():
    """True if either engine is installed with its model downloaded (what
    RUN_FRIDAY.bat asks via --check before deciding to run this setup)."""
    version = installed_kokoro_version()
    onnx_ready = (version is not None and version >= MIN_KOKORO
                  and _has_module("onnxruntime")
                  and os.path.isfile(os.path.join(VOICES_DIR, VOICE_PACK[0]))
                  and any(os.path.isfile(os.path.join(VOICES_DIR, n)) for n, _ in MODELS.values()))
    sherpa_ready = (sherpa_model_ready() and _has_module("sherpa_onnx")
                    and _has_module("phonemizer") and _has_module("espeakng_loader"))
    return onnx_ready or sherpa_ready


def remove_other_models(keep):
    """Kokoro uses the best model present -- drop older picks so the new
    choice is the one used."""
    for name, _ in MODELS.values():
        path = os.path.join(VOICES_DIR, name)
        if name != keep and os.path.isfile(path):
            os.remove(path)
            print(f"  removed {name} (switching to {keep})")


def say_test_line():
    sys.path.insert(0, HERE)
    import overlay_speech as speech
    speech._kokoro_cache.clear()

    class Worker:          # the minimal bits _speak_with_kokoro uses
        _stop_requested = False
        _started_emitted = False
        _active_backend = None
        _active_handle = None

        class started_speaking:
            @staticmethod
            def emit():
                print(f"  Speaking with {speech.KOKORO_VOICE} ...")

    started = time.monotonic()
    speech._speak_with_kokoro(TEST_LINE, worker=Worker())
    print(f"  Done ({time.monotonic() - started:.1f} s).")


def main():
    try:   # keep our lines in order with pip's output
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:  # noqa: BLE001
        pass
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--small", action="store_true",
                      help="int8 model, ~115 MB -- smallest, but about 4x slower on a CPU")
    size.add_argument("--fp16", action="store_true",
                      help="half precision, ~165 MB -- about as fast as the full model")
    parser.add_argument("--no-play", action="store_true", help="skip the test sentence")
    parser.add_argument("--engine", choices=("auto", "kokoro-onnx", "sherpa"), default="auto",
                        help="auto (default): kokoro-onnx on Python <= 3.14, "
                             "sherpa-onnx on 3.15+")
    parser.add_argument("--check", action="store_true",
                        help="only report: exit 0 if Friday's voice is ready, 1 if not")
    args = parser.parse_args()
    if args.check:
        return 0 if voice_ready() else 1

    engine = choose_engine(args.engine)
    if engine == "sherpa" and args.engine == "auto":
        print(f"Python {sys.version_info[0]}.{sys.version_info[1]}: ONNX Runtime (needed by "
              "kokoro-onnx) has no build for it yet, so Friday's Kokoro voice will run "
              "on sherpa-onnx instead -- same model, same bm_daniel voice.")
    if engine == "kokoro-onnx" and not ensure_package():
        if args.engine != "auto":
            return 1
        print("Using sherpa-onnx instead (same Kokoro model and voices).")
        engine = "sherpa"
    if engine == "sherpa" and not ensure_sherpa():
        return 1
    os.makedirs(VOICES_DIR, exist_ok=True)
    model_name, model_size = MODELS["small" if args.small else "fp16" if args.fp16 else "full"]
    print(f"Downloading Friday's voice into {VOICES_DIR}")
    try:
        if engine == "sherpa":
            if args.small or args.fp16:
                print("  (--small/--fp16 apply to kokoro-onnx; sherpa uses the full model)")
            download_sherpa()
        else:
            download(model_name, model_size)
            download(*VOICE_PACK)
            try:
                download(*LEXICON, base=LEXICON_BASE)
            except Exception as exc:  # noqa: BLE001  -- optional, espeak covers it
                print(f"  (pronunciation dictionary skipped: {exc})")
    except Exception as exc:  # noqa: BLE001
        print(f"\nDownload failed: {exc}")
        print("Check your internet connection and run this again -- it resumes "
              "from scratch safely.")
        return 1
    if engine != "sherpa":
        remove_other_models(model_name)
    print("Kokoro is installed. Friday will speak with it from now on "
          "(restart Friday if it's running).")
    if not args.no_play:
        try:
            say_test_line()
        except Exception as exc:  # noqa: BLE001
            print(f"  The files are in place, but the test sentence failed: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
