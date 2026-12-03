"""Text -> Kokoro phonemes, the way Kokoro was trained to read them.

Kokoro v1.0 learned English from *misaki* phonemes, not from raw espeak
IPA. The two differ in ways that matter to how natural it sounds:

* misaki writes diphthongs and affricates as one symbol -- "I" (eye),
  "A" (day), "W" (now), "Y" (boy), "Q" (British "go"), "ʤ", "ʧ" -- where
  espeak spells them as two separate vowels ("aɪ", "eɪ", "əʊ" ...). Fed
  the espeak spelling, the model glides between two phonemes it thinks are
  distinct, which is what made Friday sound stilted and foreign.
* misaki's own dictionary (the same words Kokoro was trained on) is
  shipped with the sherpa-onnx model as ``lexicon-gb-en.txt``.

So: every word found in that lexicon gets its dictionary pronunciation;
anything else (names, numbers, acronyms, new words) goes to espeak and is
converted to misaki symbols with misaki's own espeak->misaki table
(misaki/espeak.py, EspeakFallback, British English, Kokoro v1.0).
Punctuation is kept, because Kokoro uses it to phrase the sentence and
pause naturally on its own.

Pure Python (plus phonemizer/espeakng-loader for the fallback); no Qt.
"""
import os
import re
import threading

# --- misaki/espeak.py: espeak IPA -> misaki (en-gb, Kokoro v1.0) ----------
_E2M = sorted({
    "ʔˌn\u0329": "ʔn", "ʔn\u0329": "ʔn", "ʔn": "ʔn", "ʔ": "t",
    "a^ɪ": "I", "a^ʊ": "W",
    "d^ʒ": "ʤ",
    "e": "A", "e^ɪ": "A",
    "r": "ɹ",
    "t^ʃ": "ʧ",
    "x": "k", "ç": "k",
    "ɐ": "ə",
    "ɔ^ɪ": "Y",
    "ə^l": "ᵊl",
    "ɚ": "əɹ",
    "ɬ": "l",
    "ʲ": "", "ʲo": "jo", "ʲə": "jə",
    "\u0303": "",
    # British only
    "e^ə": "ɛː",
    "iə": "ɪə",
    "ə^ʊ": "Q",
}.items(), key=lambda kv: -len(kv[0]))
_SYLLABIC_RE = re.compile(r"(\S)\u0329")


def espeak_to_misaki(ipa, british=True):
    """misaki's EspeakFallback conversion of one espeak IPA string (phonemes
    joined with the tie '^')."""
    for old, new in _E2M:
        ipa = ipa.replace(old, new)
    ipa = _SYLLABIC_RE.sub(r"ᵊ\1", ipa).replace(chr(809), "")
    if not british:
        ipa = ipa.replace("o^ʊ", "O").replace("ɜːɹ", "ɜɹ").replace("ɜː", "ɜɹ")
        ipa = ipa.replace("ɪə", "iə").replace("ː", "")
    ipa = ipa.replace("o", "ɔ")
    ipa = ipa.replace("ɾ", "T")        # Kokoro v1.0 (misaki < 2.0)
    return ipa.replace("^", "")


# --- the words ------------------------------------------------------------
# a full stop after these isn't the end of a sentence
_ABBREVIATIONS = [
    (r"\bMrs\.", "Missus"), (r"\bMr\.", "Mister"), (r"\bMs\.", "Miz"),
    (r"\bDr\.", "Doctor"), (r"\bProf\.", "Professor"), (r"\bSt\.(?= [A-Z])", "Saint"),
    (r"\b[Vv]s\.", "versus"), (r"\be\.g\.,?", "for example,"), (r"\bi\.e\.,?", "that is,"),
    (r"\betc\.(?=\s+[a-z])", "et cetera"), (r"\betc\.", "et cetera."),
    (r"\bapprox\.", "approximately"), (r"\bNo\.(?= ?\d)", "number"),
]
_ABBREVIATIONS = [(re.compile(p), r) for p, r in _ABBREVIATIONS]


def expand_abbreviations(text):
    """"Mr. Okafor" -> "Mister Okafor", so the dot isn't read as a sentence
    end (no pause, no falling tone in the middle of a name)."""
    for pattern, replacement in _ABBREVIATIONS:
        text = pattern.sub(replacement, text)
    return text


_CURRENCIES = {"$": "dollars", "₦": "naira", "£": "pounds", "€": "euros",
               "¥": "yen", "₹": "rupees"}
_CURRENCY_RE = re.compile(r"([$₦£€¥₹])\s?(\d[\d,]*(?:\.\d+)?)(\s?(?:k|m|bn|million|billion|thousand)\b)?",
                          re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d{1,2}):(\d{2})\b")
_TOKEN_RE = re.compile(
    r"(?P<word>[A-Za-z]+(?:['’][A-Za-z]+)*)"
    r"|(?P<num>\d+(?:[.,]\d+)*(?:st|nd|rd|th|s|%)?)"
    r"|(?P<punct>[,.!?;:…—–()\"“”]|\s-\s|--)"
    r"|(?P<other>[^\sA-Za-z\d,.!?;:…—–()\"“”]+)")
_PUNCT_MAP = {"–": "—", " - ": "—", "--": "—", "\"": "", "“": "", "”": "",
              "(": ",", ")": ","}
_SIBILANT_END = ("s", "z", "ʃ", "ʒ", "ʧ", "ʤ")
_VOICELESS_END = ("p", "t", "k", "f", "θ")
_VOWELS = set("aeiouAEIOU")


def _normalize(text):
    """Spell out the things espeak reads wrongly or awkwardly."""
    def money(m):
        sym, amount, scale = m.group(1), m.group(2), (m.group(3) or "").strip()
        scale = {"k": "thousand", "m": "million", "bn": "billion"}.get(scale.lower(), scale)
        return " ".join(p for p in (amount, scale, _CURRENCIES[sym]) if p)
    text = expand_abbreviations(text)
    text = _CURRENCY_RE.sub(money, text)
    text = _TIME_RE.sub(lambda m: m.group(1) + (" " + m.group(2) if m.group(2) != "00"
                                                  else " o'clock"), text)
    text = text.replace("&", " and ").replace("’", "'")
    text = re.sub(r"(?<=\w)/(?=\w)", " or ", text)
    return text


def load_lexicon(path):
    """lexicon-gb-en.txt: "word p h o n e m e s" per line -> {word: str}."""
    lexicon = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            parts = line.split()
            if len(parts) > 1 and parts[0] not in lexicon:
                lexicon[parts[0]] = "".join(parts[1:])
    return lexicon


_lexicon_cache = {}
_lexicon_lock = threading.Lock()


def cached_lexicon(path):
    if not path or not os.path.isfile(path):
        return {}
    with _lexicon_lock:
        lexicon = _lexicon_cache.get(path)
        if lexicon is None:
            lexicon = _lexicon_cache[path] = load_lexicon(path)
        return lexicon


def make_espeak(lang="en-gb"):
    """phonemizer's espeak backend, set up the way misaki uses it."""
    import espeakng_loader
    from phonemizer.backend import EspeakBackend
    from phonemizer.backend.espeak.wrapper import EspeakWrapper

    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    return EspeakBackend(lang, preserve_punctuation=True, with_stress=True, tie="^")


class KokoroG2P:
    """Turn English text into the phoneme string Kokoro expects.

    `vocab`   -- the model's phoneme symbols (anything else is dropped)
    `lexicon` -- {lowercase word: phonemes}, misaki style (may be empty)
    `espeak`  -- a phonemizer backend (``.phonemize([texts], strip=True)``)
                 for words the lexicon doesn't have; None = lexicon only
    """

    def __init__(self, vocab, lexicon=None, espeak=None, lang="en-gb"):
        self.vocab = set(vocab)
        self.lexicon = lexicon or {}
        self.espeak = espeak
        self.british = lang != "en-us"
        self._lock = threading.Lock()   # espeak keeps global state

    # -- dictionary words ---------------------------------------------------
    def _lookup(self, word, next_word):
        low = word.lower()
        # misaki's context rules for the commonest little words
        if low == "a" and word != "A" or (word == "A" and next_word):
            return "ɐ"
        if low == "the":
            return "ði" if next_word[:1] in _VOWELS else "ðə"
        if low == "an":
            return "ən"
        if low == "to" and next_word:
            return "tʊ" if next_word[:1] in _VOWELS else "tə"
        if len(word) > 1 and word.isupper() and low not in ("ok", "i'm", "i'll", "i've", "i'd"):
            if low in self.lexicon and len(word) > 4:
                return self.lexicon[low]
            return None                     # an acronym -- espeak spells it
        if low in self.lexicon:
            return self.lexicon[low]
        for suffix in ("'s", "s'"):
            stem = low[:-2]
            if low.endswith(suffix) and stem in self.lexicon:
                base = self.lexicon[stem]
                if suffix == "s'":
                    return base
                if base.endswith(_SIBILANT_END):
                    return base + "ɪz"
                return base + ("s" if base.endswith(_VOICELESS_END) else "z")
        return None

    def _espeak_many(self, texts):
        if not texts:
            return []
        if self.espeak is None:
            return [""] * len(texts)
        with self._lock:
            raw = self.espeak.phonemize(list(texts), strip=True)
        return [espeak_to_misaki(r, self.british).strip() for r in raw]

    def phonemize(self, text):
        tokens = []          # [kind, value] ; kind = "ph" | "esp" | "punct"
        words = []
        for m in _TOKEN_RE.finditer(_normalize(text)):
            kind = m.lastgroup
            value = m.group(kind)
            if kind == "punct":
                value = _PUNCT_MAP.get(value, value)
                if value:
                    tokens.append(["punct", value])
            elif kind == "word":
                words.append((len(tokens), value))
                tokens.append(["word", value])
            elif kind == "num":
                tokens.append(["esp", value])
            elif kind == "other":
                if any(ch.isalnum() or ch in "+=@#%" for ch in value):
                    tokens.append(["esp", value])
        for index, word in words:
            # later tokens are still raw text here, so the next word reads as written
            following = tokens[index + 1] if index + 1 < len(tokens) else ["punct", ""]
            nxt = following[1].lower() if following[0] in ("word", "esp") else ""
            phonemes = self._lookup(word, nxt)
            tokens[index] = ["ph", phonemes] if phonemes is not None else ["esp", word]

        # consecutive espeak words go together (so numbers read as numbers)
        runs, groups = [], []
        i = 0
        while i < len(tokens):
            if tokens[i][0] == "esp":
                j = i
                while j < len(tokens) and tokens[j][0] == "esp":
                    j += 1
                runs.append((i, j))
                groups.append(" ".join(t[1] for t in tokens[i:j]))
                i = j
            else:
                i += 1
        for (i, j), phonemes in zip(runs, self._espeak_many(groups)):
            tokens[i] = ["ph", phonemes]
            for k in range(i + 1, j):
                tokens[k] = ["ph", ""]

        out = ""
        for kind, value in tokens:
            if not value:
                continue
            if kind != "punct":
                out += value + " "
                continue
            out = out.rstrip()
            if not out:
                continue                       # nothing to punctuate yet
            if value == "\u2014":
                out = out.rstrip(",") + " \u2014 "
            elif out[-1] in ",\u2014":
                out = out.rstrip(",\u2014 ") + value + " "    # ", ." -> "."
            elif out[-1] in ".!?;:\u2026" and value == ",":
                out += " "
            else:
                out += value + " "
        out = "".join(ch for ch in out if ch in self.vocab or ch == " ")
        return re.sub(r"\s+", " ", out).strip(" ,\u2014")
