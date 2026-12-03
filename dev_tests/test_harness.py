"""Follow-up 33: Friday's production harness (harness/ package).

One loop for every model, replacing the separate Gemini (SDK automatic
function calling), Groq/Mistral (_run_tool_loop) and text-tool-bridge
loops. These tests drive the REAL harness against a local HTTP server
that speaks the three wire dialects (OpenAI-compatible chat/completions,
Gemini generateContent, Anthropic messages), with a fake agent_tools
module so no real tool touches the machine.

Covers:
  A. the reported bug: DeepSeek DSML markup in a reply is executed and
     never shown (exact user sample)
  B. native tool calls -- OpenAI-compatible, Groq, Mistral, Gemini (no
     automatic function calling: the request carries declarations and the
     harness sends functionResponse back), Anthropic tool_use
  C. a connection that refuses `tools` drops to text mode automatically
  D. failover mid-task carries completed calls forward (no repeat)
  E. approvals for irreversible tools (request = approval; pending + yes)
  F. budgets (steps) end with an honest close-out
  G. per-tool timeout, no-repeat tools, parallel reads, unknown tools,
     missing required arguments
  H. context compaction, JSONL trace with redaction, Stop
  I. empty replies are nudged, then summarised in the IDE auto-continue
     wording
  J. markup of every dialect never reaches the final text
  K. AIWorker drives the harness (old per-provider loops are gone)
  L. act_script's model calls go through the harness adapters

Run:  QT_QPA_PLATFORM=offscreen python dev_tests/test_harness.py
"""
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="friday-harness-")
os.environ["FRIDAY_TRACE_DIR"] = os.path.join(_TMP, "traces")
os.environ.setdefault("FRIDAY_MEMORY_PATH", os.path.join(_TMP, "mem"))

USER_DSML_SAMPLE = """<｜｜DSML｜｜ calls>
<｜｜DSML｜｜ invoke name="browser_navigate">
<｜｜DSML｜｜ parameter name="url" string="true">https://myanimelist.net/topanime.php?type=airing&limit=10</｜｜DSML｜｜ parameter>
</｜｜DSML｜｜ invoke>
</｜｜DSML｜｜ calls>"""


# ---------------------------------------------------------------------------
# Fake agent_tools
# ---------------------------------------------------------------------------
def _schema(name, props=None, required=None, desc=""):
    return {"type": "function", "function": {
        "name": name, "description": desc or f"The {name} tool.",
        "parameters": {"type": "object", "properties": props or {},
                       "required": required or []}}}


def _make_fake_tools():
    mod = types.ModuleType("agent_tools")
    mod.calls = []
    mod.steps = []
    mod.slow_seconds = 3.0
    mod.lock = threading.Lock()

    def web_search(query):
        return f"results for {query}"

    def read_webpage(url):
        return f"page {url}"

    def browser_navigate(url):
        return f"Opened {url}. Title: Top Airing Anime"

    def browser_read_text(selector=""):
        return "1. Frieren  2. Apothecary Diaries"

    def send_email(to, subject, body):
        return f"Sent to {to}"

    def add_task(text):
        return f"Added task: {text}"

    def slow_tool():
        time.sleep(mod.slow_seconds)
        return "slow done"

    def get_current_datetime():
        return "2026-11-23 10:00"

    def ide_write_file(path, content):
        return f"Wrote {path}"

    def ide_progress_update(message):
        return "shown"

    funcs = [web_search, read_webpage, browser_navigate, browser_read_text,
             send_email, add_task, slow_tool, get_current_datetime,
             ide_write_file, ide_progress_update]
    mod.TOOL_FUNCTIONS = {f.__name__: f for f in funcs}
    mod.IDE_CHAT_TOOL_NAMES = frozenset({"ide_write_file", "ide_progress_update"})
    schemas = [
        _schema("web_search", {"query": {"type": "string"}}, ["query"]),
        _schema("read_webpage", {"url": {"type": "string"}}, ["url"]),
        _schema("browser_navigate", {"url": {"type": "string"}}, ["url"]),
        _schema("browser_read_text", {"selector": {"type": "string"}}),
        _schema("send_email", {"to": {"type": "string"}, "subject": {"type": "string"},
                               "body": {"type": "string"}}, ["to", "subject", "body"]),
        _schema("add_task", {"text": {"type": "string"}}, ["text"]),
        _schema("slow_tool"),
        _schema("get_current_datetime"),
        _schema("generate_image", {"prompt": {"type": "string"}}, ["prompt"]),
    ]
    ide_schemas = [
        _schema("ide_write_file", {"path": {"type": "string"},
                                   "content": {"type": "string"}}, ["path", "content"]),
        _schema("ide_progress_update", {"message": {"type": "string"}}, ["message"]),
    ]
    mod.get_active_tool_schemas = lambda: list(schemas)
    mod.get_ide_chat_tool_schemas = lambda: list(ide_schemas)

    def call_tool(name, arguments, ide_scoped=False):
        args = json.loads(arguments) if isinstance(arguments, str) else dict(arguments or {})
        with mod.lock:
            mod.calls.append((name, args))
        func = mod.TOOL_FUNCTIONS.get(name)
        if func is None:
            return f"Error: unknown tool '{name}'."
        try:
            return str(func(**args))
        except TypeError as exc:
            return f"Error calling {name}: invalid arguments ({exc})"

    mod.call_tool = call_tool

    def report_ide_task_step(kind, label, status="in_progress", detail="", step_id=None):
        mod.steps.append((kind, label))

    mod.report_ide_task_step = report_ide_task_step
    return mod


FAKE_TOOLS = _make_fake_tools()


# ---------------------------------------------------------------------------
# A scripted model server
# ---------------------------------------------------------------------------
class Script:
    """Per-path queue of responses: (status, json_body) or callables."""

    def __init__(self):
        self.queues = {}
        self.requests = []
        self.lock = threading.Lock()

    def add(self, path_part, *responses):
        self.queues.setdefault(path_part, []).extend(responses)

    def take(self, path, body):
        with self.lock:
            self.requests.append((path, body))
            for part, queue in self.queues.items():
                if part in path and queue:
                    item = queue.pop(0)
                    return item(body) if callable(item) else item
        return 500, {"error": {"message": f"no scripted reply for {path}"}}

    def bodies(self, part):
        return [b for p, b in self.requests if part in p]


SCRIPT = Script()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        body["__headers__"] = {k.lower(): v for k, v in self.headers.items()}
        status, payload = SCRIPT.take(self.path, body)
        if status == "sleep":
            time.sleep(payload)
            status, payload = 200, _oa_text("late")
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


SERVER = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{SERVER.server_address[1]}"


def _oa_text(text):
    return {"choices": [{"message": {"role": "assistant", "content": text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


def _oa_calls(*calls, text=""):
    return {"choices": [{"message": {"role": "assistant", "content": text, "tool_calls": [
        {"id": f"call_{i}", "type": "function",
         "function": {"name": n, "arguments": json.dumps(a)}}
        for i, (n, a) in enumerate(calls)]}, "finish_reason": "tool_calls"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


def _entry(name, kind="generic_http", path="/oa1", model="m-1", **extra):
    e = {"id": name.lower().replace(" ", "-"), "name": name, "check_kind": kind,
         "api_key": f"key-{name}", "model": model, "base_url": BASE + path}
    e.update(extra)
    return e


# ---------------------------------------------------------------------------
class HarnessTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._saved = sys.modules.get("agent_tools")
        sys.modules["agent_tools"] = FAKE_TOOLS
        import harness  # noqa: F401
        from harness import adapters, approval
        cls.adapters = adapters
        adapters.RETRY_BACKOFF_S = 0.01
        approval.clear_pending()

    @classmethod
    def tearDownClass(cls):
        if cls._saved is not None:
            sys.modules["agent_tools"] = cls._saved
        else:
            sys.modules.pop("agent_tools", None)

    def setUp(self):
        SCRIPT.queues.clear()
        SCRIPT.requests.clear()
        FAKE_TOOLS.calls.clear()
        FAKE_TOOLS.steps.clear()
        self.adapters._TEXT_MODE_CACHE.clear()

    def run_h(self, prompt, plan, **kw):
        import harness
        notes = kw.pop("notes", [])
        cfg = harness.RunConfig(system="You are Friday.", prompt=prompt, plan=plan,
                                on_route_note=notes.append, **kw)
        return harness.run(cfg)


class A_DSMLBug(HarnessTestCase):
    def test_user_dsml_sample_executes_and_never_shows(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text("Let me check the current rankings.\n" + USER_DSML_SAMPLE)),
                   (200, _oa_text("Right now the top airing anime on MyAnimeList is "
                                  "Frieren, followed by The Apothecary Diaries.")))
        r = self.run_h("whats the top ranking anime right now", [_entry("DeepSeek")])
        self.assertTrue(r.ok, r.errors)
        self.assertEqual(FAKE_TOOLS.calls[0], ("browser_navigate", {
            "url": "https://myanimelist.net/topanime.php?type=airing&limit=10"}))
        self.assertIn("Frieren", r.text)
        self.assertNotIn("DSML", r.text)
        self.assertNotIn("｜", r.text)
        # the model got the real result back on the next call
        second = SCRIPT.bodies("/oa1")[1]
        tool_msgs = [m for m in second["messages"] if m["role"] == "tool"]
        self.assertIn("Top Airing Anime", tool_msgs[0]["content"])

    def test_dsml_only_reply_with_dangling_fragment(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text('<｜DSML｜function_calls>\n<｜DSML｜invoke name="web_search">\n'
                                  '<｜DSML｜parameter name="query" string="true">top anime '
                                  '</｜DSML｜ 2026</｜DSML｜parameter>\n</｜DSML｜invoke>\n'
                                  '</｜DSML｜function_calls>')),
                   (200, _oa_text("Done.</｜｜DSML｜｜")))
        r = self.run_h("search top anime", [_entry("DeepSeek")])
        self.assertEqual(FAKE_TOOLS.calls, [("web_search", {"query": "top anime 2026"})])
        self.assertEqual(r.text, "Done.")


class B_NativeDialects(HarnessTestCase):
    def test_openai_native_loop(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "anime"}))),
                   (200, _oa_text("Frieren is #1.")))
        r = self.run_h("top anime?", [_entry("OpenRouter")])
        self.assertTrue(r.ok)
        self.assertEqual(r.text, "Frieren is #1.")
        first, second = SCRIPT.bodies("/oa1")
        self.assertIn("tools", first)
        self.assertEqual(first["model"], "m-1")
        self.assertEqual(first["__headers__"]["authorization"], "Bearer key-OpenRouter")
        names = [t["function"]["name"] for t in first["tools"]]
        self.assertIn("web_search", names)
        am = [m for m in second["messages"] if m["role"] == "assistant"][0]
        tm = [m for m in second["messages"] if m["role"] == "tool"][0]
        self.assertEqual(am["tool_calls"][0]["id"], tm["tool_call_id"])
        self.assertEqual(len(am["tool_calls"][0]["id"]), 9)   # Mistral-safe ids
        self.assertEqual(r.answered_by, "OpenRouter")
        self.assertEqual(r.steps, 2)
        self.assertEqual(r.tool_calls, 1)

    def test_groq_and_mistral_use_the_same_loop(self):
        for kind, path in (("groq", "/groq"), ("mistral", "/mis")):
            self.setUp()
            SCRIPT.add(path + "/chat/completions",
                       (200, _oa_calls(("get_current_datetime", {}))),
                       (200, _oa_text("It's 10am.")))
            r = self.run_h("time?", [_entry(kind.title(), kind=kind, path=path)])
            self.assertEqual(r.text, "It's 10am.", kind)
            tm = [m for m in SCRIPT.bodies(path)[1]["messages"] if m["role"] == "tool"][0]
            self.assertEqual(tm.get("name"), "get_current_datetime")

    def test_gemini_manual_function_calling(self):
        def first(body):
            return 200, {"candidates": [{"content": {"role": "model", "parts": [
                {"functionCall": {"name": "web_search", "args": {"query": "anime"}},
                 "thoughtSignature": "sig-1"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3}}
        SCRIPT.add(":generateContent", first, (200, {"candidates": [{"content": {
            "role": "model", "parts": [{"text": "Frieren."}]}, "finishReason": "STOP"}]}))
        r = self.run_h("top anime?", [_entry("Gemini", kind="gemini", path="/gem",
                                              model="models/gemini-2.5-flash",
                                              base_url=BASE + "/generativelanguage/v1beta")])
        self.assertEqual(r.text, "Frieren.")
        reqs = SCRIPT.requests
        self.assertTrue(reqs[0][0].endswith("/models/gemini-2.5-flash:generateContent"))
        b0, b1 = reqs[0][1], reqs[1][1]
        self.assertEqual(b0["__headers__"]["x-goog-api-key"], "key-Gemini")
        decls = b0["tools"][0]["functionDeclarations"]
        dt = [d for d in decls if d["name"] == "get_current_datetime"][0]
        self.assertNotIn("parameters", dt)          # empty object schema dropped
        self.assertEqual(b0["toolConfig"]["functionCallingConfig"]["mode"], "AUTO")
        self.assertIn("systemInstruction", b0)
        model_turn = b1["contents"][1]
        self.assertEqual(model_turn["role"], "model")
        self.assertEqual(model_turn["parts"][0]["thoughtSignature"], "sig-1")
        resp = b1["contents"][2]["parts"][0]["functionResponse"]
        self.assertEqual(resp["name"], "web_search")
        self.assertIn("results for anime", resp["response"]["result"])

    def test_anthropic_tool_use(self):
        SCRIPT.add("/v1/messages",
                   (200, {"content": [{"type": "text", "text": "Checking."},
                                      {"type": "tool_use", "id": "toolu_1", "name": "web_search",
                                       "input": {"query": "anime"}}],
                          "stop_reason": "tool_use",
                          "usage": {"input_tokens": 5, "output_tokens": 5}}),
                   (200, {"content": [{"type": "text", "text": "Frieren."}],
                          "stop_reason": "end_turn"}))
        r = self.run_h("top anime?", [_entry("Claude", path="/anthropic/v1",
                                              api_style="anthropic")])
        self.assertEqual(r.text, "Frieren.")
        b0, b1 = SCRIPT.bodies("/v1/messages")
        self.assertEqual(b0["tools"][0]["name"], "web_search")
        self.assertIn("input_schema", b0["tools"][0])
        self.assertEqual(b0["system"], "You are Friday.")
        last_user = b1["messages"][-1]
        self.assertEqual(last_user["content"][0]["type"], "tool_result")
        self.assertEqual(last_user["content"][0]["tool_use_id"], "toolu_1")


class C_TextModeFallback(HarnessTestCase):
    def test_tools_refused_switches_to_text_mode(self):
        SCRIPT.add("/oa1/chat/completions",
                   (404, {"error": {"message": "No endpoints found that support tool use."}}),
                   (200, _oa_text('<tool_call>{"name": "web_search", "arguments": '
                                  '{"query": "anime"}}</tool_call>')),
                   (200, _oa_text("Frieren.")))
        r = self.run_h("top anime?", [_entry("Free model", model="x:free")])
        self.assertEqual(r.text, "Frieren.")
        b = SCRIPT.bodies("/oa1")
        self.assertIn("tools", b[0])
        self.assertNotIn("tools", b[1])
        self.assertIn("<tool_call>", b[1]["messages"][0]["content"])   # guide in system
        self.assertIn("Tool results", b[2]["messages"][-1]["content"])
        self.assertEqual(FAKE_TOOLS.calls, [("web_search", {"query": "anime"})])
        # remembered for the session
        SCRIPT.add("/oa1/chat/completions", (200, _oa_text("hi")))
        self.run_h("hello", [_entry("Free model", model="x:free")])
        self.assertNotIn("tools", SCRIPT.bodies("/oa1")[-1])


class D_Failover(HarnessTestCase):
    def test_failover_carries_completed_calls_forward(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("add_task", {"text": "buy milk"}))),
                   (401, {"error": {"message": "invalid key"}}))
        SCRIPT.add("/oa2/chat/completions", (200, _oa_text("Added 'buy milk' to your list.")))
        notes = []
        r = self.run_h("add buy milk to my tasks",
                       [_entry("First"), _entry("Second", path="/oa2")], notes=notes)
        self.assertTrue(r.ok)
        self.assertEqual(FAKE_TOOLS.calls, [("add_task", {"text": "buy milk"})])
        second = SCRIPT.bodies("/oa2")[0]
        tool_msgs = [m for m in second["messages"] if m["role"] == "tool"]
        self.assertIn("Added task: buy milk", tool_msgs[0]["content"])
        self.assertEqual(r.answered_by, "Second")
        self.assertTrue(any("switched to Second" in n for n in notes), notes)

    def test_failover_across_dialects(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "x"}))),
                   (500, {"error": {"message": "boom"}}), (500, {}), (500, {}))
        SCRIPT.add(":generateContent", (200, {"candidates": [{"content": {
            "parts": [{"text": "Done via Gemini."}]}}]}))
        r = self.run_h("search x", [_entry("OA"), _entry(
            "Gem", kind="gemini", model="gemini-x",
            base_url=BASE + "/generativelanguage/v1beta")])
        self.assertEqual(r.text, "Done via Gemini.")
        gem = SCRIPT.bodies(":generateContent")[0]
        fc = gem["contents"][1]["parts"][0]
        self.assertEqual(fc["functionCall"]["name"], "web_search")
        self.assertEqual(fc["thoughtSignature"], "skip_thought_signature_validator")
        self.assertEqual(len(FAKE_TOOLS.calls), 1)

    def test_all_fail_reports_every_model(self):
        SCRIPT.add("/oa1/chat/completions", (401, {"error": {"message": "bad"}}))
        SCRIPT.add("/oa2/chat/completions", (402, {"error": {"message": "Insufficient credits"}}))
        r = self.run_h("hi", [_entry("A"), _entry("B", path="/oa2")])
        self.assertFalse(r.ok)
        self.assertEqual([lbl for lbl, _e in r.errors], ["A", "B"])
        self.assertIn("API key", r.errors[0][1])
        self.assertIn("Insufficient credits", r.errors[1][1])

    def test_entry_gate_skips_recently_unreachable(self):
        SCRIPT.add("/oa2/chat/completions", (200, _oa_text("ok")))
        r = self.run_h("hi", [_entry("A"), _entry("B", path="/oa2")],
                       entry_gate=lambda label: "skipped" if label == "A" else None)
        self.assertEqual(r.text, "ok")
        self.assertEqual(SCRIPT.bodies("/oa1"), [])


class E_Approval(HarnessTestCase):
    def setUp(self):
        super().setUp()
        from harness import approval
        approval.clear_pending()

    EMAIL = ("send_email", {"to": "ada@x.io", "subject": "Hi", "body": "Hello"})

    def test_irreversible_without_request_needs_approval(self):
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(self.EMAIL)),
                   (200, _oa_text("Shall I send that email to ada@x.io?")))
        r = self.run_h("draft a hello note for ada@x.io", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [])
        tm = [m for m in SCRIPT.bodies("/oa1")[1]["messages"] if m["role"] == "tool"][0]
        self.assertIn("Approval needed", tm["content"])
        self.assertIn("Shall I send", r.text)
        # the user says yes on the next turn -> allowed
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(self.EMAIL)),
                   (200, _oa_text("Sent.")))
        r2 = self.run_h("yes, go ahead", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [self.EMAIL])
        self.assertEqual(r2.text, "Sent.")

    def test_explicit_request_is_the_approval(self):
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(self.EMAIL)),
                   (200, _oa_text("Sent.")))
        self.run_h("send an email to ada@x.io saying hello", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [self.EMAIL])

    def test_host_approver_can_decline(self):
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(self.EMAIL)),
                   (200, _oa_text("Okay, not sent.")))
        self.run_h("draft a note", [_entry("A")], approver=lambda t, a: False)
        self.assertEqual(FAKE_TOOLS.calls, [])
        tm = [m for m in SCRIPT.bodies("/oa1")[1]["messages"] if m["role"] == "tool"][0]
        self.assertIn("declined", tm["content"])


class F_Budget(HarnessTestCase):
    def test_step_budget_closes_out_honestly(self):
        import harness
        for i in range(3):
            SCRIPT.add("/oa1/chat/completions",
                       (200, _oa_calls(("web_search", {"query": f"q{i}"}))))
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text("I searched three times; the comparison is still left.")))
        r = self.run_h("research", [_entry("A")],
                       budget=harness.Budget(max_steps=3))
        self.assertTrue(r.ok)
        self.assertEqual(r.stop_reason, "step")
        self.assertIn("still left", r.text)
        last = SCRIPT.bodies("/oa1")[-1]
        self.assertNotIn("tools", last)                   # tools off for the close-out
        self.assertIn("step limit", last["messages"][-1]["content"])

    def test_close_out_falls_back_to_transcript(self):
        import harness
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "a"}))),
                   (500, {}), (500, {}), (500, {}))
        r = self.run_h("research", [_entry("A")], budget=harness.Budget(max_steps=1))
        self.assertIn("web_search", r.text)
        self.assertIn("continue", r.text)


class G_Tools(HarnessTestCase):
    def test_tool_timeout(self):
        from harness import registry
        registry.TOOL_TIMEOUTS_S["slow_tool"] = 1
        FAKE_TOOLS.slow_seconds = 3
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(("slow_tool", {}))),
                   (200, _oa_text("It timed out.")))
        t0 = time.monotonic()
        r = self.run_h("do the slow thing", [_entry("A")])
        self.assertLess(time.monotonic() - t0, 2.9)
        self.assertEqual(r.results[0].status, "timeout")
        tm = [m for m in SCRIPT.bodies("/oa1")[1]["messages"] if m["role"] == "tool"][0]
        self.assertIn("didn't finish within 1s", tm["content"])

    def test_no_repeat_tools_run_once(self):
        call = ("add_task", {"text": "milk"})
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(call)), (200, _oa_calls(call)),
                   (200, _oa_text("Added.")))
        r = self.run_h("add milk", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [call])
        self.assertEqual(r.results[1].status, "repeat")

    def test_parallel_reads(self):
        calls = [("web_search", {"query": f"q{i}"}) for i in range(3)]
        SCRIPT.add("/oa1/chat/completions", (200, _oa_calls(*calls)),
                   (200, _oa_text("done")))
        r = self.run_h("search", [_entry("A")])
        self.assertEqual(sorted(c[1]["query"] for c in FAKE_TOOLS.calls), ["q0", "q1", "q2"])
        self.assertEqual([x.args["query"] for x in r.results], ["q0", "q1", "q2"])

    def test_unknown_tool_and_missing_args_never_run(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("delete_everything", {}), ("web_search", {}))),
                   (200, _oa_text("Sorry.")))
        r = self.run_h("x", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [])
        self.assertEqual([x.status for x in r.results], ["unknown_tool", "invalid_args"])

    def test_misspelled_tool_name_resolves(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_serch", {"query": "a"}))),
                   (200, _oa_text("ok")))
        self.run_h("search a", [_entry("A")])
        self.assertEqual(FAKE_TOOLS.calls, [("web_search", {"query": "a"})])

    def test_ide_scope_and_thought_narration(self):
        import harness
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("ide_write_file", {"path": "a.py", "content": "x"}),
                                   text="Writing the file now.")),
                   (200, _oa_text("Wrote a.py.")))
        thoughts = []
        r = self.run_h("write a.py", [_entry("A")], ide_scoped=True,
                       on_thought=thoughts.append, budget=harness.Budget.ide())
        self.assertEqual(r.text, "Wrote a.py.")
        self.assertEqual(thoughts, ["Writing the file now."])
        names = [t["function"]["name"] for t in SCRIPT.bodies("/oa1")[0]["tools"]]
        self.assertEqual(sorted(names), ["ide_progress_update", "ide_write_file"])

    def test_exclude_tools_and_summary_mode(self):
        SCRIPT.add("/oa1/chat/completions", (200, _oa_text("hi")))
        self.run_h("x", [_entry("A")], exclude_tools=("generate_image",))
        names = [t["function"]["name"] for t in SCRIPT.bodies("/oa1")[0]["tools"]]
        self.assertNotIn("generate_image", names)
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text('Confirm? <tool_call>{"name":"web_search","arguments":'
                                  '{"query":"a"}}</tool_call>')))
        r = self.run_h("x", [_entry("A")], tools_enabled=False)
        self.assertNotIn("tools", SCRIPT.bodies("/oa1")[-1])
        self.assertEqual(FAKE_TOOLS.calls, [])
        self.assertEqual(r.text, "Confirm?")


class H_ContextTraceStop(HarnessTestCase):
    def test_context_is_compacted(self):
        import harness
        big = "y" * 5000
        FAKE_TOOLS.TOOL_FUNCTIONS["read_webpage"] = lambda url: big
        try:
            for i in range(6):
                SCRIPT.add("/oa1/chat/completions",
                           (200, _oa_calls(("read_webpage", {"url": f"u{i}"}))))
            SCRIPT.add("/oa1/chat/completions", (200, _oa_text("summary")))
            r = self.run_h("read", [_entry("A")],
                           budget=harness.Budget(context_chars=12_000))
        finally:
            FAKE_TOOLS.TOOL_FUNCTIONS["read_webpage"] = lambda url: f"page {url}"
        self.assertEqual(r.text, "summary")
        last = SCRIPT.bodies("/oa1")[-1]
        total = sum(len(json.dumps(m)) for m in last["messages"])
        self.assertLess(total, 20_000)
        joined = json.dumps(last["messages"])
        self.assertIn("Earlier in this task", joined)
        with open(r.trace_path, encoding="utf-8") as fh:
            events = [json.loads(line)["event"] for line in fh]
        self.assertIn("compaction", events)

    def test_trace_events_and_redaction(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "a", "api_key": "sk-secret"}))),
                   (200, _oa_text("ok")))
        r = self.run_h("x", [_entry("A")])
        self.assertTrue(os.path.isfile(r.trace_path))
        with open(r.trace_path, encoding="utf-8") as fh:
            raw = fh.read()
        rows = [json.loads(line) for line in raw.splitlines()]
        kinds = [x["event"] for x in rows]
        for k in ("run_start", "model_call", "tool_call", "run_end"):
            self.assertIn(k, kinds)
        self.assertNotIn("sk-secret", raw)
        self.assertNotIn("You are Friday", raw)     # prompts are not stored

    def test_stop_mid_run(self):
        flag = {"stop": False}

        def first(body):
            flag["stop"] = True
            return 200, _oa_calls(("web_search", {"query": "a"}))
        SCRIPT.add("/oa1/chat/completions", first)
        r = self.run_h("x", [_entry("A")], stop_check=lambda: flag["stop"])
        self.assertTrue(r.stopped)
        self.assertEqual(FAKE_TOOLS.calls, [])
        self.assertEqual(len(SCRIPT.bodies("/oa1")), 1)

    def test_stop_interrupts_a_slow_model_call(self):
        SCRIPT.add("/oa1/chat/completions", ("sleep", 3))
        t0 = time.monotonic()
        started = time.monotonic()
        r = self.run_h("x", [_entry("A")],
                       stop_check=lambda: time.monotonic() - started > 0.5)
        self.assertTrue(r.stopped)
        self.assertLess(time.monotonic() - t0, 2.5)


class I_EmptyReplies(HarnessTestCase):
    def test_empty_reply_is_nudged(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "a"}))),
                   (200, _oa_text("")), (200, _oa_text("Here's what I found.")))
        r = self.run_h("search a", [_entry("A")])
        self.assertEqual(r.text, "Here's what I found.")
        self.assertIn("completely empty", SCRIPT.bodies("/oa1")[2]["messages"][-1]["content"])

    def test_still_empty_uses_auto_continue_wording(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_calls(("web_search", {"query": "a"}))),
                   (200, _oa_text("")), (200, _oa_text("")), (200, _oa_text("")))
        r = self.run_h("search a", [_entry("A")])
        self.assertTrue(r.text.startswith("(My closing reply came back empty"), r.text)
        self.assertIn("web_search", r.text)

    def test_announced_action_without_call_is_pushed_once(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text("Let me search that for you.")),
                   (200, _oa_calls(("web_search", {"query": "anime"}))),
                   (200, _oa_text("Frieren.")))
        r = self.run_h("search the top anime", [_entry("A")])
        self.assertEqual(r.text, "Frieren.")
        self.assertEqual(FAKE_TOOLS.calls, [("web_search", {"query": "anime"})])


class J_NoMarkupEver(HarnessTestCase):
    REPLIES = [
        USER_DSML_SAMPLE.replace("browser_navigate", "web_search").replace(
            '"url"', '"query"').replace(
            "https://myanimelist.net/topanime.php?type=airing&amp;limit=10", "a").replace(
            "https://myanimelist.net/topanime.php?type=airing&limit=10", "a"),
        '<tool_call>{"name": "web_search", "arguments": {"query": "a"}}</tool_call>',
        "<tool_call>web_search<arg_key>query</arg_key><arg_value>a</arg_value></tool_call>",
        "<tool_call>\n<function=web_search>\n<parameter=query>\na\n</parameter>\n</function>\n</tool_call>",
        '<|tool_calls_section_begin|><|tool_call_begin|>functions.web_search:0'
        '<|tool_call_argument_begin|>{"query": "a"}<|tool_call_end|><|tool_calls_section_end|>',
        '<｜tool▁calls▁begin｜><｜tool▁call▁begin｜>function<｜tool▁sep｜>web_search\n'
        '```json\n{"query": "a"}\n```<｜tool▁call▁end｜><｜tool▁calls▁end｜>',
        '[TOOL_CALLS][{"name": "web_search", "arguments": {"query": "a"}}]',
        '<|start|>assistant<|channel|>commentary to=functions.web_search <|constrain|>json'
        '<|message|>{"query": "a"}<|call|>',
        '<|python_tag|>{"name": "web_search", "parameters": {"query": "a"}}<|eom_id|>',
        '[[web_search(query="a")]]',
    ]

    def test_every_dialect_executes_and_is_hidden(self):
        from harness import markup
        for reply in self.REPLIES:
            self.setUp()
            SCRIPT.add("/oa1/chat/completions", (200, _oa_text("One sec.\n" + reply)),
                       (200, _oa_text("Done.")))
            r = self.run_h("search a", [_entry("A")])
            self.assertEqual(FAKE_TOOLS.calls, [("web_search", {"query": "a"})], reply)
            self.assertEqual(r.text, "Done.", reply)
            self.assertFalse(markup.has_markup(r.text))

    def test_final_answer_markup_stripped(self):
        SCRIPT.add("/oa1/chat/completions",
                   (200, _oa_text("All done.\n</｜｜DSML｜｜ calls>\n<|tool_call_end|>")))
        r = self.run_h("hi", [_entry("A")])
        self.assertEqual(r.text, "All done.")

    def test_code_samples_are_untouched(self):
        text = "Use this:\n```html\n<div class=\"a\">x</div>\n```\nand `a < b`."
        SCRIPT.add("/oa1/chat/completions", (200, _oa_text(text)))
        r = self.run_h("show html", [_entry("A")])
        self.assertEqual(r.text, text)


class K_AIWorkerUsesHarness(unittest.TestCase):
    def test_old_loops_are_gone_and_worker_runs_the_harness(self):
        import agent_overlay as ao
        for gone in ("_try_gemini_with", "_try_groq_with", "_try_mistral_with",
                     "_run_tool_loop", "_try_voice_extras", "_attempt_settings_entry",
                     "_rescue_text_calls", "_run_settings_plan"):
            self.assertFalse(hasattr(ao.AIWorker, gone), gone)
        for gone in ("_run_text_tool_entry", "_execute_text_calls", "_text_tool_followup"):
            self.assertFalse(hasattr(ao, gone), gone)
        with open(os.path.join(ROOT, "agent_overlay.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("automatic function calling: the SDK", src)
        self.assertNotIn("client.chat.completions.create", src)
        self.assertNotIn("client.models.generate_content", src)

    def test_worker_config(self):
        import agent_overlay as ao
        from unittest import mock
        entry = _entry("A")
        w = ao.AIWorker("hello", chat_surface=True)
        with mock.patch.object(ao.AIWorker, "_harness_plan", return_value=[entry]):
            cfg = w._harness_config()
        self.assertEqual(cfg.plan, [entry])
        self.assertIn("generate_image", cfg.exclude_tools)
        self.assertTrue(cfg.tools_enabled)
        self.assertEqual(cfg.budget.max_steps, 12)
        w2 = ao.AIWorker("x", summarize_only=True)
        with mock.patch.object(ao.AIWorker, "_harness_plan", return_value=[entry]):
            self.assertFalse(w2._harness_config().tools_enabled)
        w3 = ao.AIWorker("x", ide_scoped=True)
        with mock.patch.object(ao.AIWorker, "_harness_plan", return_value=[entry]):
            c3 = w3._harness_config()
        self.assertEqual(c3.budget.max_steps, 40)
        self.assertIsNotNone(c3.on_thought)

    def test_worker_emits_harness_result(self):
        import agent_overlay as ao
        import harness
        from unittest import mock
        w = ao.AIWorker("hello")
        got = []
        w.succeeded.connect(got.append)
        with mock.patch.object(ao.AIWorker, "_run_harness",
                               return_value=harness.RunResult(ok=True, text="Hi!",
                                                              answered_by="A")), \
                mock.patch("act_script.region_pool", return_value=[_entry("A")]), \
                mock.patch.object(ao.AIWorker, "_load_memory_context"), \
                mock.patch.object(ao.AIWorker, "_load_environment_context"):
            w._run_turn()
        self.assertEqual(got, ["Hi!"])
        self.assertEqual(w.answered_by, "A")
        failed = []
        w.failed.connect(failed.append)
        with mock.patch.object(ao.AIWorker, "_run_harness", return_value=harness.RunResult(
                ok=False, errors=[("A", "🔑 A: API key problem"), ("B", "⏳ B rate limit hit.")])), \
                mock.patch("act_script.region_pool", return_value=[_entry("A")]), \
                mock.patch.object(ao.AIWorker, "_load_memory_context"), \
                mock.patch.object(ao.AIWorker, "_load_environment_context"):
            w._run_turn()
        self.assertIn("API key problem", failed[-1])
        self.assertIn("Also tried B", failed[-1])


class L_ActScriptCallsUseAdapters(HarnessTestCase):
    def test_dispatch_goes_through_harness_adapter(self):
        import act_script
        SCRIPT.add("/oa1/chat/completions", (200, _oa_text("plan text")))
        out = act_script._DISPATCH["generic_http"](_entry("A"), "sys", "user", "m-1")
        self.assertEqual(out, "plan text")
        body = SCRIPT.bodies("/oa1")[0]
        self.assertNotIn("tools", body)
        SCRIPT.add("/oa1/chat/completions", (402, {"error": {"message": "Insufficient credits"}}))
        with self.assertRaises(RuntimeError) as ctx:
            act_script._DISPATCH["groq"](_entry("A", kind="groq", path="/oa1"), "s", "u", "m")
        self.assertIn("HTTP 402", str(ctx.exception))
        self.assertIn("Insufficient credits", str(ctx.exception))


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication(sys.argv)
    unittest.main(verbosity=1)
