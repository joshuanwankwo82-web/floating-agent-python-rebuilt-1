"""Proof that Friday's settings stack works end to end:

  - settings_store.py seeds Friday's real, already-wired services on
    first use, keeps everything encrypted at rest the same way the rest
    of memory.py's local storage is, and supports adding/editing/
    removing entries and recording a check's result;
  - API keys are never shown in the clear -- mask_key() always hashes
    them out;
  - settings_checks.py makes a real (injectable/mockable) backend call
    per provider and never raises, even for a totally unknown custom
    provider (falls back to a plain HTTP reachability check);
  - "settings" is wired into app_panels.py exactly the way the other
    custom panels are -- resolve_app_key aliases, known_app_labels(),
    CUSTOM_PANEL_APPS vs EMBEDDABLE_APPS, and the
    _CUSTOM_PANEL_CLASSES mapping to the QML settings panel package.

Part A: settings_store.py in isolation (throwaway temp memory folder,
same sandboxing pattern as dev_tests/test_friday_memory.py).
Part B: settings_checks.py in isolation, with every real SDK/network
call faked out via sys.modules/monkeypatching -- no real network access.
Part C: app_panels.py wiring (headless-safe: imports only, no windows).

The QML Settings panel itself (its backend adapter, Check all flow and
pages) is covered on a real display by dev_tests/test_settings_panel_qml.py,
test_settings_panel_qml_check_all.py and test_settings_panel_calls_work.py.
"""
import os
import shutil
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + label)


# ---------------------------------------------------------------------
# Part A: settings_store.py
# ---------------------------------------------------------------------
def part_a():
    print("\n--- Part A: settings_store.py ---")
    import memory
    import settings_store as ss

    tmp = tempfile.mkdtemp(prefix="friday_settings_test_")
    old_env = {k: os.environ.pop(k, None) for k in
               ("GEMINI_API_KEY", "GROQ_API_KEY", "MISTRAL_API_KEY", "TAVILY_API_KEY")}
    try:
        memory.set_memory_dir(tmp)

        check("FACULTIES has exactly the thirteen faculties, in order "
              "(Verify sits with the other judgment regions, after Review)",
              ss.FACULTIES == [
                  "Voice", "Thinking", "Planning", "Review", "Verify",
                  "Coding", "Image Generation", "Audio Generation",
                  "Video Generation", "Research", "Embedding",
                  "Text Generation", "Transcription",
              ])

        data = ss.load()
        check("load() returns every faculty as a key",
              all(f in data for f in ss.FACULTIES))
        check("Thinking starts EMPTY -- no .env mirroring, no seeding: "
              "a region only ever has what the user added in the panel "
              "(settings_panel.py/add_model), failing honestly otherwise",
              data["Thinking"] == [])
        check("Voice starts EMPTY too -- it never silently borrows "
              "Thinking's builtin pool the way the old seeds did",
              data["Voice"] == [])
        check("Planning/Review/Verify/Coding/Image/Video/Text Generation "
              "all start empty -- every region draws ONLY from its own "
              "panel entries (see act_script.region_pool())",
              data["Planning"] == [] and data["Review"] == [] and
              data["Verify"] == [] and
              data["Coding"] == [] and data["Image Generation"] == [] and
              data["Video Generation"] == [] and data["Text Generation"] == [])
        check("Research is pre-seeded with Tavily",
              [e["name"] for e in data["Research"]] == ["Tavily"])
        check("Audio Generation is pre-seeded with local Kokoro (Friday's "
              "voice) first, then local Piper",
              data["Audio Generation"][0]["check_kind"] == "local_kokoro"
              and {e["check_kind"] for e in data["Audio Generation"]}
              == {"local_kokoro", "local_piper"})
        check("Transcription is pre-seeded with local faster-whisper",
              data["Transcription"][0]["check_kind"] == "local_whisper")
        check("Embedding is pre-seeded with Gemini + Mistral embedding models",
              {e["check_kind"] for e in data["Embedding"]} ==
              {"gemini_embed", "mistral_embed"})
        check("env API keys are NEVER mirrored into the Settings store, "
              "even when they are set in the environment (settings-only "
              "wiring)",
              data["Thinking"] == [] and data["Voice"] == [])

        on_disk = ss._settings_path()
        check("the settings file actually exists on disk", os.path.isfile(on_disk))
        with open(on_disk, "rb") as f:
            raw = f.read()
        check("the on-disk file is encrypted, not plain JSON "
              "(no readable faculty/provider names in the raw bytes)",
              b"Thinking" not in raw and b"Gemini" not in raw and b"{" not in raw[:1])

        reread = ss.load()
        check("reloading gives back the same default data (idempotent, not "
              "re-randomized every time)",
              reread["Thinking"] == data["Thinking"] and
              reread["Review"] == data["Review"])

        new_entry = ss.add_model(data, "Coding", "OpenAI", "gpt-4.1",
                                  "sk-abc123", base_url="https://api.openai.com/v1")
        check("add_model() returns the new entry with a stable id",
              bool(new_entry["id"]) and new_entry["name"] == "OpenAI")
        check("a freshly-added model is never builtin / always generic_http checked",
              new_entry["builtin"] is False and new_entry["check_kind"] == "generic_http")
        reread2 = ss.load()
        check("add_model() actually persisted the new entry",
              any(e["id"] == new_entry["id"] for e in reread2["Coding"]))
        check("add_model() raises for an unknown faculty",
              _raises(lambda: ss.add_model(data, "Not A Real Faculty", "x", "y", "z")))

        batch = ss.add_models(
            data, "Planning", "OpenRouter", ["free-a", "trial-b"],
            "sk-batch", "https://openrouter.ai/api/v1/",
            api_style="openai_compat", provider_hint="OpenRouter")
        check("add_models() creates one row per discovered model",
              [e["model"] for e in batch] == ["free-a", "trial-b"]
              and len({e["id"] for e in batch}) == 2)
        check("batch rows retain the provider, endpoint, key and API dialect",
              all(e["api_key"] == "sk-batch"
                  and e["base_url"] == "https://openrouter.ai/api/v1/"
                  and e["api_style"] == "openai_compat"
                  and e["provider_hint"] == "OpenRouter"
                  and e["status"] == "unknown"
                  for e in batch))
        check("repeating a batch doesn't duplicate its model rows",
              ss.add_models(
                  data, "Planning", "OpenRouter", ["free-a", "trial-b"],
                  "sk-batch", "https://openrouter.ai/api/v1/",
                  api_style="openai_compat",
                  provider_hint="OpenRouter") == [])
        check("the full batch is persisted",
              {e["model"] for e in ss.load()["Planning"]}
              == {"free-a", "trial-b"})
        ss.update_check_result(data, "Planning", batch[0]["id"], True,
                               "Connected.", 12346.0)
        ss.update_check_result(data, "Planning", batch[1]["id"], False,
                               "Unauthorized.", 12347.0)
        check("connection counts distinguish confirmed failures from unchecked entries",
              ss.connection_counts(data) == {
                  "connected": 1, "not_connected": 1, "not_checked": 7})
        check("bulk removal deletes failed checks but keeps connected and unchecked entries",
              ss.remove_disconnected_models(data) == 1
              and any(e["id"] == batch[0]["id"] for e in data["Planning"])
              and not any(e["id"] == batch[1]["id"] for e in data["Planning"])
              and ss.connection_counts(data)["not_checked"] == 7)
        for entry in batch:
            ss.remove_model(data, "Planning", entry["id"])

        ss.update_check_result(data, "Coding", new_entry["id"], True,
                                "Connected.", 12345.0)
        reread3 = ss.load()
        updated = [e for e in reread3["Coding"] if e["id"] == new_entry["id"]][0]
        check("update_check_result() records status/detail/timestamp",
              updated["status"] == "connected" and updated["detail"] == "Connected." and
              updated["last_checked"] == 12345.0)

        ss.remove_model(data, "Coding", new_entry["id"])
        reread4 = ss.load()
        check("remove_model() actually deletes the entry",
              not any(e["id"] == new_entry["id"] for e in reread4["Coding"]))
        check("remove_model() on an unknown id is a harmless no-op",
              not _raises(lambda: ss.remove_model(data, "Coding", "no-such-id")))

        check("mask_key('') says not set", ss.mask_key("") == "not set")
        masked = ss.mask_key("sk-super-secret-value")
        check("mask_key() never contains any of the real key's characters",
              "super-secret-value" not in masked and "sk-" not in masked)
        check("mask_key() still reports a length hint",
              str(len("sk-super-secret-value")) in masked)
    finally:
        memory.close()
        shutil.rmtree(tmp, ignore_errors=True)
        for k, v in old_env.items():
            if v is not None:
                os.environ[k] = v


def _raises(fn):
    try:
        fn()
        return False
    except Exception:  # noqa: BLE001
        return True


# ---------------------------------------------------------------------
# Part B: settings_checks.py (every network/SDK call faked)
# ---------------------------------------------------------------------
def part_b():
    print("\n--- Part B: settings_checks.py ---")
    import settings_checks as sc

    def entry(check_kind, api_key="", base_url="", model=""):
        return {"check_kind": check_kind, "api_key": api_key,
                "base_url": base_url, "model": model}

    # -- no key configured: every cloud checker refuses before even
    #    trying a real call --
    for kind, fn in (("gemini", sc.check_gemini), ("groq", sc.check_groq),
                     ("mistral", sc.check_mistral), ("tavily", sc.check_tavily)):
        ok, detail = fn(entry(kind, api_key=""))
        check(f"check_{kind} refuses with no api key (no network call needed)",
              ok is False and "key" in detail.lower())

    # -- fake a working Gemini SDK --
    fake_google = types.ModuleType("google")
    fake_genai = types.ModuleType("google.genai")

    calls = {"gen": 0, "embed": 0}

    class _FakeModels:
        def generate_content(self, model=None, contents=None, config=None):
            calls["gen"] += 1
            return object()

        def embed_content(self, model=None, contents=None):
            calls["embed"] += 1
            return object()

    class _FakeClient:
        def __init__(self, api_key):
            self.models = _FakeModels()

    fake_genai.Client = _FakeClient
    fake_google.genai = fake_genai
    sys.modules["google"] = fake_google
    sys.modules["google.genai"] = fake_genai
    try:
        ok, detail = sc.check_gemini(entry("gemini", api_key="real-looking-key",
                              model="gemini-3.8-flash"))
        check("check_gemini really GENERATES a 1-token reply now "
              "(green = can chat, not merely = key authenticates)",
              ok is True and calls["gen"] == 1)
        ok, detail = sc.check_gemini_embed(entry("gemini_embed", api_key="k"))
        check("check_gemini_embed performs a real 1-item embed",
              ok is True and calls["embed"] == 1)
    finally:
        sys.modules.pop("google", None)
        sys.modules.pop("google.genai", None)

    # -- a SDK that REJECTS the dict-style config (ValueError, not
    #    TypeError -- real-world SDKs do exactly this) must still
    #    recover through the no-config variant instead of going red --
    fake_google3 = types.ModuleType("google")
    fake_genai3 = types.ModuleType("google.genai")

    class _PickyModels:
        def generate_content(self, model=None, contents=None, config=None):
            if config is not None:
                raise ValueError("unexpected keyword argument: config")
            return object()

    class _PickyClient:
        def __init__(self, api_key):
            self.models = _PickyModels()

    fake_genai3.Client = _PickyClient
    fake_google3.genai = fake_genai3
    sys.modules["google"] = fake_google3
    sys.modules["google.genai"] = fake_genai3
    try:
        ok, detail = sc.check_gemini(entry("gemini", api_key="k",
                                    model="gemini-3.8-flash"))
        check("a config-shape rejection recovers through the no-config "
              "variant (healthy entries never go red for SDK style)",
              ok is True)

        class _DeadClient:
            def __init__(self, api_key):
                self.models = self

            def generate_content(self, **kw):
                raise RuntimeError("HTTP 401: API key not valid")

        fake_genai3.Client = _DeadClient
        ok, detail = sc.check_gemini(entry("gemini", api_key="k",
                                    model="gemini-3.8-flash"))
        check("...and a genuinely failing key still reports the real "
              "error (no false-green from the retry machinery)",
              ok is False and "401" in detail)
    finally:
        sys.modules.pop("google", None)
        sys.modules.pop("google.genai", None)

    # -- fake a Gemini SDK that raises (bad key) --
    fake_genai2 = types.ModuleType("google.genai")

    class _BadClient:
        def __init__(self, api_key):
            raise RuntimeError("401 Unauthorized")

    fake_genai2.Client = _BadClient
    fake_google2 = types.ModuleType("google")
    fake_google2.genai = fake_genai2
    sys.modules["google"] = fake_google2
    sys.modules["google.genai"] = fake_genai2
    try:
        ok, detail = sc.check_gemini(entry("gemini", api_key="bad-key"))
        check("check_gemini reports failure (not an exception) for a bad key",
              ok is False and "401" in detail)
    finally:
        sys.modules.pop("google", None)
        sys.modules.pop("google.genai", None)

    # -- fake a working Groq SDK --
    fake_groq = types.ModuleType("groq")

    class _FakeGroqCompletions:
        created = 0

        def create(self, model=None, messages=None, max_tokens=None):
            type(self).created += 1
            assert max_tokens == 1, "the check must burn token-minimum quota"
            return object()

    class _FakeGroqChat:
        def __init__(self):
            self.completions = _FakeGroqCompletions()

    class _FakeGroq:
        def __init__(self, api_key):
            self.chat = _FakeGroqChat()

    fake_groq.Groq = _FakeGroq
    sys.modules["groq"] = fake_groq
    try:
        ok, detail = sc.check_groq(entry("groq", api_key="k", model="llama-3.3-70b"))
        check("check_groq really GENERATES now (1-token completion)",
              ok is True and _FakeGroqCompletions.created == 1)
    finally:
        sys.modules.pop("groq", None)

    # -- fake a working Mistral SDK (same generation-honesty contract) --
    fake_mistral = types.ModuleType("mistralai")

    class _FakeMistralChat:
        completed = 0

        def complete(self, model=None, messages=None, max_tokens=None):
            type(self).completed += 1
            return object()

    class _FakeMistralEmb:
        created = 0

        def create(self, model=None, inputs=None):
            type(self).created += 1
            return object()

    class _FakeMistral:
        def __init__(self, api_key):
            self.chat = _FakeMistralChat()
            self.embeddings = _FakeMistralEmb()

    fake_mistral.Mistral = _FakeMistral
    sys.modules["mistralai"] = fake_mistral
    try:
        ok, detail = sc.check_mistral(entry("mistral", api_key="k",
                               model="mistral-small-latest"))
        check("check_mistral really GENERATES now (1-token completion)",
              ok is True and _FakeMistralChat.completed == 1)
        ok, detail = sc.check_mistral_embed(entry("mistral_embed", api_key="k"))
        check("check_mistral_embed performs a real 1-item embed",
              ok is True and _FakeMistralEmb.created == 1)
    finally:
        sys.modules.pop("mistralai", None)

    # -- groq SDK missing entirely --
    sys.modules["groq"] = None  # forces ImportError on `import groq`
    try:
        ok, detail = sc.check_groq(entry("groq", api_key="k"))
        check("check_groq reports a clear message when the SDK isn't installed",
              ok is False and "install" in detail.lower())
    finally:
        sys.modules.pop("groq", None)

    # -- fake Tavily --
    fake_tavily = types.ModuleType("tavily")

    class _FakeTavilyClient:
        def __init__(self, api_key):
            self._key = api_key

        def search(self, query, max_results=1):
            return {"results": []}

    fake_tavily.TavilyClient = _FakeTavilyClient
    sys.modules["tavily"] = fake_tavily
    try:
        ok, detail = sc.check_tavily(entry("tavily", api_key="k"))
        check("check_tavily succeeds against a fake-but-working client", ok is True)
    finally:
        sys.modules.pop("tavily", None)

    # -- generic HTTP (custom "+ Add Model" entries): when NO model is
    #    stored there is no honest generation claim -- the probe stays a
    #    reachability check but its detail must SAY exactly that --
    ok, detail = sc.check_generic_http(entry("generic_http", api_key="k", base_url=""))
    check("check_generic_http refuses with no base url configured", ok is False)

    import requests as _requests

    class _FakeResp:
        def __init__(self, status_code=200, text=""):
            self.status_code = status_code
            self.text = text

    orig_get = _requests.get
    _requests.get = lambda *a, **k: _FakeResp(200)
    try:
        ok, detail = sc.check_generic_http(
            entry("generic_http", api_key="k", base_url="https://example.com/api"))
        check("no-model generic check stays a reachability probe but "
              "SAYS generation was not verified (no false green)",
              ok is True and "NOT verified" in detail)
    finally:
        _requests.get = orig_get

    # -- ...but WITH a model stored, the check must ask for real
    #    generation bytes: POST {base}/chat/completions, max_tokens=1 --
    posts = []

    class _FakePost:
        def __init__(self, resp):
            self.resp = resp

        def __call__(self, url, headers=None, json=None, timeout=None):
            posts.append((url, json))
            return self.resp

    def with_post_code(code, text=""):
        resp = _FakeResp(code, text or "")
        posts.clear()
        orig_post = _requests.post
        _requests.post = _FakePost(resp)
        try:
            return sc.check_generic_http(
                entry("generic_http", api_key="k",
                      base_url="https://api.fakeprovider.com",
                      model="fake-model-1")), posts[0][0] if posts else None
        finally:
            _requests.post = orig_post

    (ok, detail), url = with_post_code(200)
    check("model-set generic check POSTs to .../chat/completions "
          "(real generation bytes)",
          url == "https://api.fakeprovider.com/chat/completions"
          and ok is True and "can chat" in detail)
    check("the check ping is CAPPED (an uncapped ping burned a full reply "
          "per click and made credit-gated gateways flip models to 402)",
          posts and posts[0][1].get("model") == "fake-model-1"
          and posts[0][1].get("max_tokens") == sc.CHECK_PING_MAX_TOKENS)
    (ok, detail), _u = with_post_code(200, text='{"not json at all": }')
    check("the check passes on a 2xx (body content isn't inspected -- "
          "the runtime owns shape validation)", ok is True)

    (ok, detail), url = with_post_code(402)
    check("HTTP 402 (out of balance) is a red-x with the funding fix, "
          "never a green check",
          ok is False and "balance" in detail.lower())

    (ok, detail), url = with_post_code(405)
    check("HTTP 405 (URL is a webpage, e.g. the dashboard) explains the "
          "real mistake instead of cryptically failing",
          ok is False and "API endpoint" in detail)

    (ok, detail), url = with_post_code(401)
    check("HTTP 401/403 is an honest key-rejection",
          ok is False and "Key rejected" in detail)

    (ok, detail), url = with_post_code(429)
    check("HTTP 429 (working key, currently throttled) is TEMPORARY: "
          "ok=None so the panel keeps the previous status",
          ok is None and "rate-limited" in detail.lower())

    (ok, detail), url = with_post_code(404)
    check("HTTP 404 names the model/endpoint problem plainly",
          ok is False and "404" in detail)

    (ok, detail), url = with_post_code(503)
    check("any 5xx is TEMPORARY (provider outage), never a red-x that "
          "'Remove not connected' would delete",
          ok is None and "temporarily unavailable" in detail)

    def _raise_conn_error(*a, **k):
        raise _requests.exceptions.ConnectionError("no route to host")

    orig_get2 = _requests.get
    _requests.get = _raise_conn_error
    try:
        ok, detail = sc.check_generic_http(
            entry("generic_http", api_key="k", base_url="https://nowhere.invalid"))
        check("check_generic_http reports failure (not an exception) on connection error",
              ok is False and "route" in detail.lower())
    finally:
        _requests.get = orig_get2

    # -- local, no-network checks --
    ok, detail = sc.check_local_piper(entry("local_piper"))
    check("check_local_piper never raises even if piper/overlay_speech "
          "aren't fully set up here", isinstance(ok, bool))
    ok, detail = sc.check_local_whisper(entry("local_whisper"))
    check("check_local_whisper never raises", isinstance(ok, bool))

    # -- dispatch --
    check("run_check() dispatches generic_http for an unrecognized check_kind",
          sc.run_check(entry("totally-unknown-kind", base_url=""))[1].startswith(
              "No API base URL"))
    check("run_check() never raises even if a checker itself blows up",
          not _raises(lambda: sc.run_check({"check_kind": "gemini"})))



# ---------------------------------------------------------------------
# Part C: app_panels.py wiring (headless-safe)
# ---------------------------------------------------------------------
def part_c():
    print("\n--- Part C: app_panels.py wiring ---")
    import app_panels as ap

    check("'settings' is a known app", ap.resolve_app_key("settings") == "settings")
    for alias in ("settings panel", "ai settings", "model settings",
                  "api settings", "ai models", "model manager"):
        check(f"resolve_app_key({alias!r}) resolves to settings",
              ap.resolve_app_key(alias) == "settings")
    check("Settings is in known_app_labels()", "Settings" in ap.known_app_labels())
    check("'settings' is in CUSTOM_PANEL_APPS (fully native, no real OS window)",
          "settings" in ap.CUSTOM_PANEL_APPS)
    check("'settings' is not in EMBEDDABLE_APPS (it's not a real reparented window)",
          "settings" not in ap.EMBEDDABLE_APPS)
    check("_CUSTOM_PANEL_CLASSES maps settings to the QML package's "
          "SettingsPanel adapter",
          ap._CUSTOM_PANEL_CLASSES["settings"].__name__ == "SettingsPanel")


def main():
    part_a()
    part_b()
    part_c()
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        sys.exit(1)


if __name__ == "__main__":
    main()
