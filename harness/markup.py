"""Text-level tool-call markup: every dialect a model may WRITE into its
reply instead of (or as well as) using native function calling.

The harness runs every model reply through `extract_calls()`:

* calls written as text are parsed and handed to the same tool desk as
  native calls (so they really run), and
* the markup is removed from what the user sees -- tool syntax never
  reaches the chat, whichever dialect the model picked.

Dialects recognised (all tolerant of a mid-stream cut at the end):

  1. <tool_call>{"name": ..., "arguments": {...}}</tool_call>   (Hermes/Qwen)
  2. <tool_call>name<arg_key>k</arg_key><arg_value>v</arg_value></tool_call> (GLM)
  3. <tool_call><function=name><parameter=k>v</parameter></function></tool_call>
     and bare <function=name>...</function>                  (Qwen3-Coder, Llama)
  4. <|tool_call_begin|> ... pipe tokens, incl. Kimi-K2's
     functions.name:0<|tool_call_argument_begin|>{...}
  5. DeepSeek DSML: <｜DSML｜function_calls> / <｜DSML｜invoke name=...> /
     <｜DSML｜parameter name=... string="true">v</｜DSML｜parameter>, with
     ASCII or fullwidth bars, single or doubled (<｜｜DSML｜｜ calls>)
  6. DeepSeek V3/R1 tokens: <｜tool▁calls▁begin｜><｜tool▁call▁begin｜>
     function<｜tool▁sep｜>name ```json {...}``` <｜tool▁call▁end｜>
  7. Mistral [TOOL_CALLS][{...}] / [TOOL_CALLS]name[ARGS]{...}
  8. gpt-oss harmony: to=functions.name ... <|message|>{...}<|call|>
  9. Llama <|python_tag|>{"name": ..., "parameters": {...}}
 10. improvised: [[name(args)]], ```tool_code fences, a line that is only
     a call to a REAL tool (exact tool names only for these).
"""
import json
import re

_TEXT_TOOL_CALL_RE = re.compile(
    r"<tool_call>(?P<body>.*?)</tool_call>", re.DOTALL | re.IGNORECASE)
_ARG_PAIR_RE = re.compile(
    r"<arg_key>\s*(?P<k>.*?)\s*</arg_key>\s*"
    r"<arg_value>\s*(?P<v>.*?)\s*</arg_value>",
    re.DOTALL | re.IGNORECASE)
_FN_CALL_RE = re.compile(
    r"^(?P<name>[A-Za-z_][\w.]*)\s*\((?P<args>.*)\)\s*$", re.DOTALL)
_BARE_NAME_RE = re.compile(r"^[A-Za-z_][\w.]*$")

# --- dialect 6: improvised call styles (live 2026-11 Chat reply to "sign
# into github and create a repo named adams project":
#     [[browser_login(site="github.com")]]
#     [[open_app("browser")]]
# copied from the Chat panel's own [[generate_image: ...]] line -- shown
# raw, nothing ran). Recognized: [[name(args)]] / [[name]], fenced
# ```tool_code / ```tool_call blocks (Gemma/Gemini style, incl.
# print(default_api.name(...))), and a line that is nothing but a call
# to a REAL tool. Only exact tool names count for these, so prose like
# [[Home]] or a mention inside a sentence never executes.
_BRACKET_CALL_RE = re.compile(
    r"`?\[\[\s*(?P<body>[A-Za-z_][\w.]*\s*(?:\(.*?\))?)\s*\]\]`?", re.DOTALL)
_TOOL_FENCE_RE = re.compile(
    r"```[ \t]*(?:tool_code|tool_calls?|tools?|function_calls?)[ \t]*\n(?P<body>.*?)```",
    re.DOTALL | re.IGNORECASE)
_CALL_LINE_RE = re.compile(
    r"^[ \t]*`?(?P<body>(?:print\()?[A-Za-z_][\w.]*\(.*\)\)?)`?[ \t]*$", re.MULTILINE)


def _parse_call_expr(text):
    """'browser_login(site="github.com")' / 'open_app("browser")' /
    'print(default_api.web_search(query="x"))' -> (name, args) using
    Python's own parser, so quotes, commas and nesting are read right.
    Positional values ride in args["__positional__"] and are mapped onto
    the tool's real parameters by _remap_tool_args. None when it isn't a
    clean call with literal arguments (never guessed)."""
    import ast
    try:
        node = ast.parse((text or "").strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "print" and len(node.args) == 1
            and isinstance(node.args[0], ast.Call)):
        node = node.args[0]
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Attribute):
        name = func.attr                       # default_api.web_search
    elif isinstance(func, ast.Name):
        name = func.id
    else:
        return None
    try:
        positional = [ast.literal_eval(a) for a in node.args]
        args = {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords
                if kw.arg}
    except (ValueError, SyntaxError, TypeError):
        return None
    if positional:
        args["__positional__"] = positional
    return name, args


def _known_tool(name):
    try:
        import agent_tools
        return name in agent_tools.TOOL_FUNCTIONS
    except Exception:  # noqa: BLE001
        return False

# --- dialect 5: the pipe-delimited family (live screenshot: a build
# request answered in <|tool_call_begin|><|tool_call|>NAME
# <|tool_call_arg|>{json}<|tool_call_end|> tokens, which then rendered
# raw into the chat and executed NOTHING). Segments may sit inside a
# <|tool_calls_section_begin|> wrapper, arrive bare, or dangle
# unterminated on a mid-stream cut -- all three are recognized.
_PIPE_SEGMENT_RE = re.compile(
    r"<\|tool_call\|>\s*(?P<name>[A-Za-z_][\w.\-]*)"
    r"(?:\s*<\|tool_call_arg\|>\s*(?P<args>.*?))?"
    r"(?=<\|tool_call\|>|<\|tool_calls?_section_(?:begin|end)\|>"
    r"|<\|tool_call_begin\|>|<\|tool_call_end\|>|$)",
    re.DOTALL | re.IGNORECASE)
_PIPE_CONTROL_TOKENS_RE = re.compile(
    r"<\|tool_calls_section_(?:begin|end)\|>|<\|tool_call_(?:begin|end)\|>"
    r"|<\|tool_call_arg(?:ument_begin)?\|>", re.IGNORECASE)
# Kimi-K2: functions.NAME:0<|tool_call_argument_begin|>{json}
_KIMI_ARG_TOKEN = "<|tool_call_argument_begin|>"

# A pipe begin/end BLOCK whose body skipped the inner <|tool_call|>
# token and carries direct JSON/Hermes text instead; the block body is
# handed to the same body-parser the XML dialect uses.
_PIPE_BLOCK_RE = re.compile(
    r"<\|tool_call_begin\|>(?P<body>.*?)(?:<\|tool_call_end\|>|$)",
    re.DOTALL | re.IGNORECASE)


def _parse_pipe_segment(match):
    """One <|tool_call|> segment -> (name, args), or None when the args
    JSON is broken -- we never invent arguments for a call we cannot
    read (no-fabrication law); the segment simply isn't executed."""
    name = (match.group("name") or "").strip()
    if not _BARE_NAME_RE.match(name):
        return None
    raw = (match.group("args") or "").strip()
    if not raw:
        return name, {}
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
        except Exception:  # noqa: BLE001
            return None
        return (name, data) if isinstance(data, dict) else None
    kwargs = {m.group("k").strip(): _coerce_tool_value(m.group("v"))
              for m in _KWARG_RE.finditer(raw)}
    return name, kwargs
_KWARG_RE = re.compile(
    r"(?P<k>[A-Za-z_][\w]*)\s*=\s*(?P<v>.*?)(?:,\s*(?=[A-Za-z_][\w]*\s*=)|$)",
    re.DOTALL)


def _coerce_tool_value(v):
    """Best-effort typing for values that travel as text: 'true'/123/
    quoted strings become real bool/int/str, JSON lists/dicts parse.
    Anything else stays the string it arrived as -- tools are tolerant."""
    v = (v or "").strip()
    if not v:
        return v
    head = v[0]
    if (head in "[{\"" or v.lower() in ("true", "false", "null")
            or head.isdigit() or (head in "+-" and len(v) > 1
                                  and v[1].isdigit())):
        try:
            return json.loads(v)
        except Exception:  # noqa: BLE001
            return v
    return v

def _parse_tool_call_body(body):
    """One <tool_call> ... </tool_call> body -> (name, args), any dialect.
    Returns None when the body carries no recognizable tool call at
    all, so the caller never fabricates a call from prose."""
    body = (body or "").strip()
    if not body:
        return None
    if _KIMI_ARG_TOKEN in body.lower():
        head, _sep, raw = body.partition(_KIMI_ARG_TOKEN)
        if not _sep:   # case-insensitive fallback
            idx = body.lower().index(_KIMI_ARG_TOKEN)
            head, raw = body[:idx], body[idx + len(_KIMI_ARG_TOKEN):]
        name = re.sub(r"^functions\.", "", head.strip())
        name = re.sub(r":\d+$", "", name)
        args = _json_object(raw)
        if _BARE_NAME_RE.match(name) and args is not None:
            return name, args
        return None
    fx = _FUNCTION_TAG_RE.search(body)
    if fx:
        return _parse_function_tag(fx)
    pair = _ARG_PAIR_RE.search(body)
    if pair:
        head = body[:pair.start()].strip()
        if _BARE_NAME_RE.match(head):
            args = {k.strip(): _coerce_tool_value(v)
                    for k, v in _ARG_PAIR_RE.findall(body)}
            return head, args
    if body.startswith("{"):
        try:
            data = json.loads(body)
            name = str(data.get("name") or "").strip()
            args = data.get("arguments") or data.get("args") or {}
            if isinstance(name, str) and _BARE_NAME_RE.match(name) \
                    and isinstance(args, dict):
                return name, args
        except Exception:  # noqa: BLE001
            pass
    fn = _FN_CALL_RE.match(body)
    if fn and _BARE_NAME_RE.match(fn.group("name")):
        exact = _parse_call_expr(body)
        if exact is not None:
            return exact
        kwargs = {m.group("k").strip(): _coerce_tool_value(m.group("v"))
                  for m in _KWARG_RE.finditer(fn.group("args"))}
        return fn.group("name"), kwargs
    if _BARE_NAME_RE.match(body):
        return body, {}
    return None


def _extract_text_tool_calls_legacy(text):
    """All recognizable <tool_call> blocks in a reply -> (calls,
    visible_text). The markup is STRIPPED from what the user sees --
    visible_text keeps the model's real prose and never leaks the
    pseudo-XML. An unterminated trailing tag (a mid-stream cutoff)
    is still parsed and still stripped when it parses cleanly."""
    text = text or ""
    calls = []
    # Dialect 5 first: <|...|> control tokens are unambiguous tool
    # syntax, so every trace leaves the visible text whether or not a
    # segment ended up executable. The user never sees a pipe token.
    for m in _PIPE_SEGMENT_RE.finditer(text):
        parsed = _parse_pipe_segment(m)
        if parsed:
            calls.append(parsed)
    visible = _PIPE_SEGMENT_RE.sub("", text)

    def _pipe_block_sub(m):
        parsed = _parse_tool_call_body(m.group("body"))
        if parsed:
            calls.append(parsed)
            return ""
        return m.group("body") or ""   # unparseable stays as evidence

    visible = _PIPE_BLOCK_RE.sub(_pipe_block_sub, visible)
    visible = _PIPE_CONTROL_TOKENS_RE.sub("", visible)
    for m in _TEXT_TOOL_CALL_RE.finditer(visible):
        parsed = _parse_tool_call_body(m.group("body"))
        if parsed:
            calls.append(parsed)
    visible = _TEXT_TOOL_CALL_RE.sub("", visible)
    idx = visible.lower().find("<tool_call>")
    if idx != -1:
        parsed = _parse_tool_call_body(visible[idx + len("<tool_call>"):])
        if parsed:
            calls.append(parsed)
        visible = visible[:idx]

    # Dialect 6 (improvised styles): exact tool names only.
    def _improvised(body):
        body = (body or "").strip()
        parsed = _parse_call_expr(body) if "(" in body else (
            (body, {}) if _BARE_NAME_RE.match(body) else None)
        if parsed and _known_tool(parsed[0]):
            return parsed
        return None

    def _fence_sub(m):
        found = []
        for line in (m.group("body") or "").splitlines():
            if line.strip():
                parsed = _improvised(line)
                if parsed is None:
                    return m.group(0)       # not purely tool calls: leave it
                found.append(parsed)
        calls.extend(found)
        return ""

    visible = _TOOL_FENCE_RE.sub(_fence_sub, visible)

    def _bracket_sub(m):
        parsed = _improvised(m.group("body"))
        if parsed is None:
            return m.group(0)
        calls.append(parsed)
        return ""

    visible = _BRACKET_CALL_RE.sub(_bracket_sub, visible)
    if "```" not in visible:                # never inside a code sample
        visible = _CALL_LINE_RE.sub(_bracket_sub, visible)
    visible = re.sub(r"\n{3,}", "\n\n", visible)
    return calls, visible.strip()


def _resolve_text_tool_name(name, ide_scoped):
    """Model-invented spellings -> real tool ids. Exact match first,
    then the ide_ prefix default (IDE chat), then a single close match
    among the allowed ids -- strict enough that 'delete_everything'
    can never resolve onto anything existing. Returns None when no
    match is defensible, and refuses anything outside the IDE-chat
    whitelist in ide_scoped mode, the same rule call_tool enforces."""
    import agent_tools
    allowed = set(agent_tools.IDE_CHAT_TOOL_NAMES) if ide_scoped \
        else set(agent_tools.TOOL_FUNCTIONS)
    if name in allowed:
        return name
    if ide_scoped and ("ide_" + name) in allowed:
        return "ide_" + name
    import difflib
    close = difflib.get_close_matches(name, sorted(allowed), n=1, cutoff=0.78)
    return close[0] if close else None


def _remap_tool_args(name, args):
    """Free models alias parameter names ('name' instead of 'path')
    constantly. When a tool takes exactly ONE parameter and the model
    passed exactly one value under a different key, ride it onto the
    real parameter; anything else passes through untouched (a wrong
    key on a multi-arg tool is the model's problem to retry, fed back
    as the tool's own TypeError message)."""
    import agent_tools
    if isinstance(args, dict) and "__positional__" in args:
        args = dict(args)
        values = list(args.pop("__positional__") or [])
        func = agent_tools.TOOL_FUNCTIONS.get(name)
        if func is not None and values:
            import inspect
            try:
                params = [p for p in inspect.signature(func).parameters
                          if p not in args]
            except Exception:  # noqa: BLE001
                params = []
            for pname, value in zip(params, values):
                args[pname] = value
        return _remap_one_misnamed(name, args)
    if not isinstance(args, dict) or len(args) != 1:
        return _remap_one_misnamed(name, args)
    func = agent_tools.TOOL_FUNCTIONS.get(name)
    if func is None:
        return args
    import inspect
    try:
        params = [n for n, p in inspect.signature(func).parameters.items()
                  if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD)]
    except Exception:  # noqa: BLE001
        return args
    if len(params) != 1 or params[0] in args:
        return args
    (only_value,) = args.values()
    return {params[0]: only_value}


def _text_tool_guide(ide_scoped, chat_images=False):
    """The text-mode tool contract for the tools that are on right now
    (the harness's adapters append it for connections without native
    function calling). The Chat panel keeps its own image line, so
    generate_image is left out there."""
    try:
        from . import adapters, registry
        return adapters.tool_guide(registry.active_specs(
            ide_scoped, ("generate_image",) if chat_images else ()))
    except Exception:  # noqa: BLE001
        return ""


def _remap_one_misnamed(name, args):
    """browser_fill(selector=..., value=...) when the parameter is `text`:
    with exactly ONE key the tool doesn't know and exactly ONE required
    parameter still missing, the value can only mean that parameter.
    Anything less clear-cut passes through untouched."""
    import agent_tools
    func = agent_tools.TOOL_FUNCTIONS.get(name)
    if func is None or not isinstance(args, dict) or not args:
        return args
    import inspect
    try:
        sig = inspect.signature(func).parameters
    except Exception:  # noqa: BLE001
        return args
    if any(p.kind == p.VAR_KEYWORD for p in sig.values()):
        return args
    unknown = [k for k in args if k not in sig]
    missing = [n for n, p in sig.items() if n not in args
               and p.default is inspect.Parameter.empty
               and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
    if len(unknown) == 1 and len(missing) == 1:
        args = dict(args)
        args[missing[0]] = args.pop(unknown[0])
    return args



# =========================================================================
# Dialects added with the production harness (Follow-up 33)
# =========================================================================

def _json_object(raw):
    """A JSON object from model text (optionally fenced); None when it
    isn't one -- arguments are never invented for an unreadable call."""
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        # a trailing token or prose after the object: take the first {...}
        depth, start = 0, raw.find("{")
        if start < 0:
            return None
        for i in range(start, len(raw)):
            if raw[i] == "{":
                depth += 1
            elif raw[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(raw[start:i + 1])
                    except Exception:  # noqa: BLE001
                        return None
                    break
        else:
            return None
    return data if isinstance(data, dict) else None


# --- Qwen3-Coder / Llama XML-ish: <function=name><parameter=k>v</parameter>
_FUNCTION_TAG_RE = re.compile(
    r"<function\s*=\s*(?P<name>[A-Za-z_][\w.\-]*)\s*>(?P<body>.*?)(?:</function>|$)",
    re.DOTALL | re.IGNORECASE)
_PARAMETER_TAG_RE = re.compile(
    r"<parameter\s*=\s*(?P<k>[A-Za-z_][\w\-]*)\s*>(?P<v>.*?)"
    r"(?:</parameter>|(?=<parameter\s*=)|(?=</function>)|$)",
    re.DOTALL | re.IGNORECASE)


def _parse_function_tag(match):
    name = match.group("name").strip()
    body = match.group("body") or ""
    params = list(_PARAMETER_TAG_RE.finditer(body))
    if params:
        return name, {m.group("k"): _coerce_tool_value(m.group("v").strip("\n"))
                      for m in params}
    args = _json_object(body)
    return (name, args) if args is not None else None


# --- DeepSeek DSML -------------------------------------------------------
# Live 2026-11 Chat reply to "whats the top ranking anime right now":
#   <｜｜DSML｜｜ calls>
#   <｜｜DSML｜｜ invoke name="browser_navigate">
#   <｜｜DSML｜｜ parameter name="url" string="true">https://...</｜｜DSML｜｜ parameter>
#   </｜｜DSML｜｜ invoke>
#   </｜｜DSML｜｜ calls>
# rendered raw and nothing ran. The official spelling is
# <｜DSML｜function_calls>; bars may be ASCII | or fullwidth ｜ (U+FF5C),
# single or doubled, with stray spaces.
_BAR = r"[|\uFF5C\u2502\u01C0]"
_DSML = rf"{_BAR}{{1,3}}\s*DSML\s*{_BAR}{{1,3}}\s*"
_DSML_CALLS_RE = re.compile(
    rf"<\s*{_DSML}(?:function_?)?calls\s*>(?P<body>.*?)"
    rf"(?:<\s*/\s*{_DSML}(?:function_?)?calls\s*>|$)",
    re.DOTALL | re.IGNORECASE)
_DSML_INVOKE_RE = re.compile(
    rf"<\s*{_DSML}invoke\s+name\s*=\s*[\"'](?P<name>[^\"']+)[\"']\s*>(?P<body>.*?)"
    rf"(?:<\s*/\s*{_DSML}invoke\s*>|(?=<\s*{_DSML}invoke\b)|$)",
    re.DOTALL | re.IGNORECASE)
_DSML_PARAM_RE = re.compile(
    rf"<\s*{_DSML}parameter\s+name\s*=\s*[\"'](?P<k>[^\"']+)[\"']"
    rf"(?:\s+string\s*=\s*[\"'](?P<s>true|false)[\"'])?\s*>(?P<v>.*?)"
    rf"(?:<\s*/\s*{_DSML}parameter\s*>|(?=<\s*{_DSML}parameter\b)"
    rf"|(?=<\s*/\s*{_DSML}invoke\b)|$)",
    re.DOTALL | re.IGNORECASE)
# any remaining DSML tag or fragment ("</｜｜DSML｜｜" left dangling)
_DSML_ANY_TAG_RE = re.compile(
    rf"<\s*/?\s*{_DSML}(?:(?:function_?)?calls|invoke|parameter)\b[^<>\n]*>?"
    rf"|<\s*/?\s*{_DSML}>?", re.IGNORECASE)


def _dsml_value(raw, is_string):
    v = _DSML_ANY_TAG_RE.sub("", raw or "")
    v = v.strip("\n").strip()
    if is_string == "true":
        return v
    if is_string == "false":
        try:
            return json.loads(v)
        except Exception:  # noqa: BLE001
            return _coerce_tool_value(v)
    return _coerce_tool_value(v)


def _parse_dsml_invoke(match):
    name = match.group("name").strip()
    if not _BARE_NAME_RE.match(name):
        return None
    args = {}
    for p in _DSML_PARAM_RE.finditer(match.group("body") or ""):
        args[p.group("k").strip()] = _dsml_value(p.group("v"), p.group("s"))
    return name, args


def _extract_dsml(text, calls):
    if "dsml" not in text.lower():
        return text

    def _invokes(body):
        for inv in _DSML_INVOKE_RE.finditer(body or ""):
            parsed = _parse_dsml_invoke(inv)
            if parsed:
                calls.append(parsed)

    def _block(m):
        _invokes(m.group("body"))
        return ""

    text = _DSML_CALLS_RE.sub(_block, text)
    # bare invokes outside a calls wrapper
    text = _DSML_INVOKE_RE.sub(lambda m: (_invokes(m.group(0)) or ""), text)
    return _DSML_ANY_TAG_RE.sub("", text)


# --- DeepSeek V3 / R1 special tokens ------------------------------------
_DS_TOK = r"<\s*[|\uFF5C]\s*{}\s*[|\uFF5C]\s*>"
_DS_WORD_SEP = r"[\u2581 ]"   # DeepSeek tokens use ▁; <|tool_call_begin|> (ASCII _) is the pipe dialect


def _ds(word):
    return _DS_TOK.format(word.replace(" ", _DS_WORD_SEP))


_DS_CALL_RE = re.compile(
    _ds("tool call begin") + r"(?P<body>.*?)(?:" + _ds("tool call end") + r"|(?="
    + _ds("tool call begin") + r")|$)", re.DOTALL | re.IGNORECASE)
_DS_ANY_TOKEN_RE = re.compile(
    r"<\s*[|\uFF5C]\s*(?:tool|end" + _DS_WORD_SEP + r"of" + _DS_WORD_SEP
    + r"sentence)[^<>]{0,40}?[|\uFF5C]\s*>", re.IGNORECASE)
_DS_SEP_RE = re.compile(_ds("tool sep"), re.IGNORECASE)


def _extract_deepseek_tokens(text, calls):
    if not re.search(r"tool" + _DS_WORD_SEP + r"call", text, re.IGNORECASE):
        return text

    def _one(m):
        body = m.group("body") or ""
        parts = _DS_SEP_RE.split(body, maxsplit=1)
        if len(parts) == 2:
            left, right = parts[0].strip(), parts[1].strip()
            if left.lower() in ("function", "functions", ""):
                first, _nl, rest = right.partition("\n")
                name, raw = first.strip(), rest
            else:
                name, raw = left, right
            name = re.sub(r"^functions\.", "", name)
            args = _json_object(raw)
            if _BARE_NAME_RE.match(name) and args is not None:
                calls.append((name, args))
        return ""

    text = _DS_CALL_RE.sub(_one, text)
    return _DS_ANY_TOKEN_RE.sub("", text)


# --- Mistral [TOOL_CALLS] -------------------------------------------------
_MISTRAL_TC_RE = re.compile(r"\[TOOL_CALLS\]\s*(?P<rest>.*)", re.DOTALL)


def _extract_mistral(text, calls):
    m = _MISTRAL_TC_RE.search(text)
    if not m:
        return text
    rest = m.group("rest").strip()
    if rest.startswith("["):
        try:
            data = json.loads(rest[: rest.rindex("]") + 1])
            for item in data if isinstance(data, list) else []:
                name = str(item.get("name") or "").strip()
                args = item.get("arguments") or item.get("parameters") or {}
                if isinstance(args, str):
                    args = _json_object(args) or {}
                if _BARE_NAME_RE.match(name) and isinstance(args, dict):
                    calls.append((name, args))
        except Exception:  # noqa: BLE001
            pass
    else:
        for seg in re.split(r"\[TOOL_CALLS\]", rest):
            nm, _sep, raw = seg.partition("[ARGS]")
            nm = nm.strip()
            args = _json_object(raw) if _sep else {}
            if _BARE_NAME_RE.match(nm) and args is not None:
                calls.append((nm, args))
    # [TOOL_CALLS] is tool syntax whether or not it parsed: never shown.
    return text[: m.start()].rstrip()


# --- reasoning (<think> / <thinking>) & gpt-oss harmony -------------------
_THINK_CLOSED_RE = re.compile(
    r"<(think|thinking)\b[^>]*>.*?</\1\s*>",
    re.DOTALL | re.IGNORECASE)
_THINK_UNCLOSED_START_RE = re.compile(
    r"^\s*<(?:think|thinking)\b[^>]*>.*\Z",
    re.DOTALL | re.IGNORECASE)
_THINK_STRAY_TAG_RE = re.compile(r"</?(?:think|thinking)\s*>", re.IGNORECASE)


def strip_thinking(text: str) -> str:
    """Remove <think>...</think> / <thinking>...</thinking> reasoning blocks
    so chain-of-thought never leaks into UI bubbles/TTS and hypothetical tool
    syntax inside thoughts is never executed."""
    if not text or "<think" not in text.lower():
        return text or ""
    cleaned = _THINK_CLOSED_RE.sub("", text)
    if "<think" in cleaned.lower():
        cleaned = _THINK_UNCLOSED_START_RE.sub("", cleaned)
    return _THINK_STRAY_TAG_RE.sub("", cleaned)


_HARMONY_RE = re.compile(
    r"(?:<\|start\|>\s*assistant\s*)?(?:<\|channel\|>\s*\w+\s*)?"
    r"to=functions\.(?P<name>[A-Za-z_][\w\-]*)[^<]*?"
    r"(?:<\|constrain\|>\s*\w+\s*)?<\|message\|>(?P<args>.*?)(?:<\|call\|>|<\|end\|>|$)",
    re.DOTALL)
_HARMONY_ANALYSIS_RE = re.compile(
    r"(?:<\|start\|>\s*assistant\s*)?<\|channel\|>\s*(?:analysis|thought|commentary)\b"
    r".*?(?:<\|end\|>|(?=<\|start\|>|<\|channel\|>\s*final\b)|$)",
    re.DOTALL | re.IGNORECASE)
_HARMONY_FINAL_PREFIX_RE = re.compile(
    r"(?:<\|start\|>\s*assistant\s*)?<\|channel\|>\s*final\s*(?:<\|constrain\|>\s*\w+\s*)?<\|message\|>",
    re.IGNORECASE)
_HARMONY_TOKENS_RE = re.compile(
    r"<\|(?:start|end|channel|message|constrain|call|return)\|>")


def _extract_harmony(text, calls):
    if "to=functions." in text:
        def _one(m):
            args = _json_object(m.group("args"))
            if args is not None:
                calls.append((m.group("name"), args))
            return ""

        text = _HARMONY_RE.sub(_one, text)
    if "<|channel|>" in text or "<|start|>" in text or "<|message|>" in text:
        text = _HARMONY_ANALYSIS_RE.sub("", text)
        text = _HARMONY_FINAL_PREFIX_RE.sub("", text)
        text = _HARMONY_TOKENS_RE.sub("", text)
    return text


# --- Llama <|python_tag|> -------------------------------------------------
_PY_TAG_RE = re.compile(r"<\|python_tag\|>(?P<body>.*?)(?:<\|eom_id\|>|<\|eot_id\|>|$)",
                        re.DOTALL)


def _extract_python_tag(text, calls):
    if "<|python_tag|>" not in text:
        return text

    def _one(m):
        body = m.group("body").strip()
        data = _json_object(body)
        if data and isinstance(data.get("name"), str):
            args = data.get("parameters") or data.get("arguments") or {}
            if isinstance(args, dict):
                calls.append((data["name"], args))
                return ""
        parsed = _parse_call_expr(body)
        if parsed:
            calls.append(parsed)
            return ""
        return ""

    return _PY_TAG_RE.sub(_one, text)


def _extract_function_tags(text, calls):
    if "<function" not in text.lower():
        return text

    def _one(m):
        parsed = _parse_function_tag(m)
        if parsed:
            calls.append(parsed)
        return ""

    return _FUNCTION_TAG_RE.sub(_one, text)


# Last line of defence: tool syntax of any dialect that survived parsing
# (an unreadable call, a dangling fragment) is removed from what the user
# sees. Ordinary angle-bracket text and code samples are left alone.
_LEFTOVER_MARKUP_RES = (
    re.compile(r"<tool_call>.*?(?:</tool_call>|$)", re.DOTALL | re.IGNORECASE),
    _DSML_ANY_TAG_RE,
    _DS_ANY_TOKEN_RE,
    re.compile(r"</?tool_calls?>", re.IGNORECASE),
    re.compile(r"<\|tool_[a-z_]+\|>", re.IGNORECASE),
    re.compile(r"\[/?TOOL_CALLS\]|\[ARGS\]"),
    re.compile(r"<\|python_tag\|>|<\|eom_id\|>|<\|eot_id\|>"),
    re.compile(r"</?arg_(?:key|value)>", re.IGNORECASE),
)


def strip_markup(text):
    """Remove every trace of tool-call and reasoning syntax from text bound for the user."""
    text = strip_thinking(text or "")
    if "<|channel|>" in text or "<|start|>" in text or "<|message|>" in text:
        text = _HARMONY_ANALYSIS_RE.sub("", text)
        text = _HARMONY_FINAL_PREFIX_RE.sub("", text)
        text = _HARMONY_TOKENS_RE.sub("", text)
    for rx in _LEFTOVER_MARKUP_RES:
        text = rx.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def has_markup(text):
    t = text or ""
    if _THINK_CLOSED_RE.search(t) or _HARMONY_TOKENS_RE.search(t):
        return True
    return any(rx.search(t) for rx in _LEFTOVER_MARKUP_RES)


def extract_calls(text):
    """Every recognizable text-level tool call in a reply -> (calls,
    visible_text). `calls` is a list of (name, args) in the order they
    were written; `visible_text` is the reply with ALL tool markup and
    <think> blocks removed (the model's real prose only)."""
    text = strip_thinking(text or "")
    calls = []
    # Model-native token dialects first: they are unambiguous tool syntax.
    text = _extract_dsml(text, calls)
    text = _extract_deepseek_tokens(text, calls)
    text = _extract_harmony(text, calls)
    text = _extract_python_tag(text, calls)
    text = _extract_mistral(text, calls)
    more, visible = _extract_text_tool_calls_legacy(text)
    calls.extend(more)
    visible = _extract_function_tags(visible, calls)
    return calls, strip_markup(visible)


# Historic name used by agent_overlay/tests.
_extract_text_tool_calls = extract_calls


_STREAM_BLOCK_PAIRS = (
    ("<think>", "</think>"),
    ("<thinking>", "</thinking>"),
    ("<tool_call>", "</tool_call>"),
    ("<tool_calls>", "</tool_calls>"),
    ("<function", "</function>"),
    ("{{SPOKEN", "}}"),
    ("{{OPTIONS", "}}"),
    ("{{AWAIT_DECISION", "}}"),
)

_STREAM_PREFIX_TOKENS = (
    "<think>", "<thinking>", "<tool_call>", "<tool_calls>", "<function",
    "<|start|>", "<|channel|>", "<|end|>", "<|message|>", "<|call|>",
    "<|python_tag|>", "[TOOL_CALLS]", "<｜DSML｜", "<｜tool▁",
    "{{SPOKEN:", "{{OPTIONS:", "{{AWAIT_DECISION}}",
)

_STREAM_INLINE_CONTROL_RE = re.compile(
    r"\{\{\s*(?:SPOKEN\s*:.*?|OPTIONS\s*:.*?|AWAIT_DECISION\s*)\}\}",
    re.IGNORECASE | re.DOTALL,
)


def _holdback_len(raw: str) -> int:
    """Number of trailing chars that could still complete into a hidden tag."""
    tail = raw[-24:]
    low_tail = tail.lower()
    for n in range(min(len(tail), 24), 0, -1):
        suffix = low_tail[-n:]
        for tok in _STREAM_PREFIX_TOKENS:
            if len(suffix) < len(tok) and tok.lower().startswith(suffix):
                return n
    return 0


def _visible_stream_prefix(raw: str, final: bool = False) -> str:
    """Return the clean user-visible prefix of an in-progress streamed reply."""
    if not raw:
        return ""
    work = raw
    low = work.lower()

    # Suppress everything inside an unclosed reasoning, tool, or control block.
    cut = len(work)
    for opener, closer in _STREAM_BLOCK_PAIRS:
        pos = 0
        while True:
            idx = low.find(opener.lower(), pos)
            if idx == -1:
                break
            end = low.find(closer.lower(), idx + len(opener))
            if end == -1:
                cut = min(cut, idx)
                break
            pos = end + len(closer)

    # Harmony analysis channel before `<|channel|>final<|message|>` arrives.
    if "<|channel|>analysis" in low:
        a_idx = low.rfind("<|channel|>analysis")
        f_idx = low.find("<|channel|>final<|message|>", a_idx)
        if f_idx == -1:
            s_idx = low.rfind("<|start|>", 0, a_idx + 1)
            cut = min(cut, s_idx if s_idx != -1 else a_idx)

    # Unclosed terminal tool markers (Mistral [TOOL_CALLS], Llama <|python_tag|>, DSML).
    for marker in ("[tool_calls]", "<|python_tag|>", "<｜dsml｜", "<｜tool▁", "to=functions."):
        m_idx = low.find(marker)
        if m_idx != -1:
            cut = min(cut, m_idx)

    work = work[:cut]
    if not final and work:
        hb = _holdback_len(work)
        if hb:
            work = work[:-hb]
    if not work:
        return ""

    # Strip closed blocks while preserving trailing whitespace between chunks.
    cleaned = strip_thinking(work)
    if "<|channel|>" in cleaned or "<|start|>" in cleaned or "<|message|>" in cleaned:
        cleaned = _HARMONY_ANALYSIS_RE.sub("", cleaned)
        cleaned = _HARMONY_FINAL_PREFIX_RE.sub("", cleaned)
        cleaned = _HARMONY_TOKENS_RE.sub("", cleaned)
    for rx in _LEFTOVER_MARKUP_RES:
        cleaned = rx.sub("", cleaned)
    cleaned = _STREAM_INLINE_CONTROL_RE.sub("", cleaned)
    return cleaned.lstrip()


class StreamVisibleFilter:
    """Stateful filter that wraps an `on_delta(str)` callback so chain-of-thought
    (`<think>`), Harmony analysis channels, tool-call markup, and `{{SPOKEN:...}}`
    control tags never leak to live streaming UIs."""

    def __init__(self, callback):
        self._cb = callback
        self._raw = ""
        self._emitted = ""

    def feed(self, delta: str) -> None:
        if not delta or self._cb is None:
            return
        self._raw += str(delta)
        self._emit_new(final=False)

    def flush(self) -> None:
        if self._cb is None or not self._raw:
            return
        self._emit_new(final=True)

    def _emit_new(self, final: bool) -> None:
        visible = _visible_stream_prefix(self._raw, final=final)
        if len(visible) <= len(self._emitted):
            return
        if visible.startswith(self._emitted):
            chunk = visible[len(self._emitted):]
        else:
            # Rare retroactive trim: find longest common prefix and emit suffix.
            common = 0
            for a, b in zip(self._emitted, visible):
                if a != b:
                    break
                common += 1
            chunk = visible[common:]
        self._emitted = visible
        if chunk:
            try:
                self._cb(chunk)
            except Exception:  # noqa: BLE001
                pass

