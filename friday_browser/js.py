"""JavaScript Friday runs inside a Browser-panel page (through
WebEngineView.runJavaScript). Every script returns a JSON *string* --
{"ok": true, ...} or {"ok": false, "error": "..."} -- so the result crosses
from the page to Python intact, whatever it contains.

Selectors: any CSS selector, or Playwright-style "text=Sign in" (the
visible element whose text matches; buttons and links win over plain text).
"""
import json

# Shared helpers: find(), visible(), describe().
_PRELUDE = r"""
function visible(el) {
    if (!el || !el.getBoundingClientRect) return false;
    var r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    var s = window.getComputedStyle(el);
    return s.visibility !== "hidden" && s.display !== "none" && s.opacity !== "0";
}
function textOf(el) {
    return ((el.innerText || el.value || el.getAttribute("aria-label") || el.title || "") + "")
        .replace(/\s+/g, " ").trim();
}
function findByText(wanted) {
    wanted = wanted.replace(/^["']|["']$/g, "").replace(/\s+/g, " ").trim().toLowerCase();
    if (!wanted) return null;
    var tiers = [
        "a,button,input[type=submit],input[type=button],input[type=reset],[role=button],[role=link]," +
        "[role=tab],[role=menuitem],[role=option],summary,label",
        "*"
    ];
    for (var t = 0; t < tiers.length; t++) {
        var els = document.querySelectorAll(tiers[t]), exact = null, best = null, bestLen = 1e9;
        for (var i = 0; i < els.length; i++) {
            var el = els[i];
            if (!visible(el)) continue;
            var txt = textOf(el).toLowerCase();
            if (!txt) continue;
            if (txt === wanted) { exact = el; if (t === 0) break; continue; }
            if (txt.indexOf(wanted) >= 0 && txt.length < bestLen) { best = el; bestLen = txt.length; }
        }
        if (t === 1 && exact) {
            // the innermost element with exactly that text
            while (true) {
                var kids = exact.children, inner = null;
                for (var k = 0; k < kids.length; k++)
                    if (visible(kids[k]) && textOf(kids[k]).toLowerCase() === wanted) { inner = kids[k]; break; }
                if (!inner) break;
                exact = inner;
            }
        }
        if (exact || best) return exact || best;
    }
    return null;
}
function find(sel) {
    sel = (sel || "").trim();
    if (/^text\s*=/i.test(sel)) return findByText(sel.replace(/^text\s*=/i, ""));
    var el = document.querySelector(sel);       // throws on a bad selector
    return el;
}
function describe(el) {
    var tag = el.tagName.toLowerCase();
    var bits = tag;
    if (el.id) bits += "#" + el.id;
    var txt = textOf(el);
    if (txt) bits += ' "' + (txt.length > 60 ? txt.slice(0, 57) + "..." : txt) + '"';
    return bits;
}
function fail(msg) { return JSON.stringify({ok: false, error: msg}); }
"""


def _wrap(body):
    """One self-contained script: the helpers + `body`, errors caught."""
    return ("(function(){\n" + _PRELUDE + "\ntry {\n" + body +
            "\n} catch (e) { return fail(String(e && e.message || e)); }\n})()")


def _s(value):
    return json.dumps(str(value))


def page_info():
    return _wrap("""
return JSON.stringify({ok: true, url: location.href, title: document.title,
                       ready: document.readyState});""")


def exists(selector):
    return _wrap(f"""
var el = find({_s(selector)});
return JSON.stringify({{ok: true, found: !!el, visible: !!el && visible(el)}});""")


def click(selector):
    return _wrap(f"""
var el = find({_s(selector)});
if (!el) return fail("no element matches " + {_s(selector)});
el.scrollIntoView({{block: "center", inline: "center"}});
var r = el.getBoundingClientRect();
var o = {{bubbles: true, cancelable: true, view: window, clientX: r.left + r.width / 2,
          clientY: r.top + r.height / 2, button: 0}};
try {{ el.dispatchEvent(new PointerEvent("pointerover", o)); el.dispatchEvent(new PointerEvent("pointerdown", o)); }} catch (e) {{}}
el.dispatchEvent(new MouseEvent("mouseover", o));
el.dispatchEvent(new MouseEvent("mousedown", o));
if (el.focus) el.focus();
try {{ el.dispatchEvent(new PointerEvent("pointerup", o)); }} catch (e) {{}}
el.dispatchEvent(new MouseEvent("mouseup", o));
el.click();                       // the real activation: links follow, forms submit
return JSON.stringify({{ok: true, element: describe(el), href: el.href || ""}});""")


def fill(selector, text):
    return _wrap(f"""
var el = find({_s(selector)});
if (!el) return fail("no element matches " + {_s(selector)});
var value = {_s(text)};
el.scrollIntoView({{block: "center"}});
if (el.focus) el.focus();
if (el.isContentEditable) {{
    el.textContent = value;
}} else if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") {{
    var proto = el.tagName === "INPUT" ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype;
    // the native setter, so frameworks (React, Vue) see the change
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, value);
}} else {{
    return fail(describe(el) + " isn't a text field");
}}
el.dispatchEvent(new Event("input", {{bubbles: true}}));
el.dispatchEvent(new Event("change", {{bubbles: true}}));
return JSON.stringify({{ok: true, element: describe(el)}});""")


def select_option(selector, value):
    return _wrap(f"""
var el = find({_s(selector)});
if (!el) return fail("no element matches " + {_s(selector)});
if (el.tagName !== "SELECT") return fail(describe(el) + " isn't a dropdown (<select>)");
var want = {_s(value)}, opts = el.options, pick = null;
for (var i = 0; i < opts.length && !pick; i++) if (opts[i].value === want) pick = opts[i];
for (var i = 0; i < opts.length && !pick; i++)
    if (opts[i].text.trim().toLowerCase() === want.trim().toLowerCase()) pick = opts[i];
if (!pick && /^\\d+$/.test(want) && opts[+want]) pick = opts[+want];
if (!pick) return fail("no option " + JSON.stringify(want) + " in " + describe(el));
el.value = pick.value;
el.dispatchEvent(new Event("input", {{bubbles: true}}));
el.dispatchEvent(new Event("change", {{bubbles: true}}));
return JSON.stringify({{ok: true, value: pick.value, label: pick.text.trim()}});""")


def focus(selector):
    return _wrap(f"""
var el = find({_s(selector)});
if (!el) return fail("no element matches " + {_s(selector)});
el.scrollIntoView({{block: "center"}});
if (el.focus) el.focus();
return JSON.stringify({{ok: true, element: describe(el), focused: document.activeElement === el}});""")


def key_fallback(selector, key):
    """Synthetic key events (used only when real key input isn't possible):
    Enter in a form field submits the form."""
    return _wrap(f"""
var el = find({_s(selector)});
if (!el) return fail("no element matches " + {_s(selector)});
var key = {_s(key)};
var o = {{key: key, bubbles: true, cancelable: true}};
var go = el.dispatchEvent(new KeyboardEvent("keydown", o));
el.dispatchEvent(new KeyboardEvent("keypress", o));
el.dispatchEvent(new KeyboardEvent("keyup", o));
if (go && key === "Enter" && el.form) {{
    if (el.form.requestSubmit) el.form.requestSubmit(); else el.form.submit();
}}
return JSON.stringify({{ok: true, element: describe(el)}});""")


def read_text(selector=""):
    return _wrap(f"""
var sel = {_s(selector)};
var el = sel ? find(sel) : document.body;
if (!el) return fail("no element matches " + sel);
return JSON.stringify({{ok: true, text: el.innerText || el.textContent || "",
                       url: location.href, title: document.title}});""")


def get_html(selector=""):
    return _wrap(f"""
var sel = {_s(selector)};
if (!sel) {{
    var dt = document.doctype ? "<!DOCTYPE " + document.doctype.name + ">\\n" : "";
    return JSON.stringify({{ok: true, html: dt + document.documentElement.outerHTML}});
}}
var el = find(sel);
if (!el) return fail("no element matches " + sel);
return JSON.stringify({{ok: true, html: el.outerHTML}});""")


def links():
    return _wrap("""
var out = [], seen = {};
var els = document.querySelectorAll("a[href]");
for (var i = 0; i < els.length; i++) {
    var a = els[i], href = a.href, text = textOf(a);
    if (!href || href.indexOf("javascript:") === 0) continue;
    var key = href + "|" + text;
    if (seen[key]) continue;
    seen[key] = 1;
    out.push({href: href, text: text});
}
return JSON.stringify({ok: true, links: out});""")


def evaluate(script, mode="expression"):
    """Run the caller's JavaScript. mode "expression" wraps it as an
    expression (a function expression is called); "body" runs it as a
    function body (use `return`). Promises can't be awaited here."""
    if mode == "expression":
        inner = "var __r = (\n" + str(script) + "\n);"
    else:
        inner = "var __r = (function(){\n" + str(script) + "\n})();"
    return _wrap(inner + r"""
if (typeof __r === "function") __r = __r();
if (__r && typeof __r.then === "function")
    return JSON.stringify({ok: true, value: "[a Promise -- its result can't be awaited here]"});
var value;
try { value = JSON.parse(JSON.stringify(__r === undefined ? null : __r)); }
catch (e) { value = String(__r); }
if (__r instanceof Node) value = describe(__r);
return JSON.stringify({ok: true, value: value});""")


def search_results():
    """The organic results on a DuckDuckGo results page (normal or lite)."""
    return _wrap(r"""
var out = [];
var arts = document.querySelectorAll('article[data-testid="result"], li[data-layout="organic"] article');
for (var i = 0; i < arts.length; i++) {
    var a = arts[i];
    var link = a.querySelector('a[data-testid="result-title-a"], h2 a, a.result__a');
    if (!link || !link.href) continue;
    var snip = a.querySelector('[data-result="snippet"], .result__snippet, [data-testid="result-snippet"]');
    out.push({title: textOf(link), url: link.href, snippet: snip ? textOf(snip) : ""});
}
if (!out.length) {                                   // lite.duckduckgo.com
    var ls = document.querySelectorAll("a.result-link");
    for (var j = 0; j < ls.length; j++) {
        var row = ls[j].closest("tr"), snipRow = row;
        var snippet = "";
        for (var k = 0; k < 3 && snipRow; k++) {
            snipRow = snipRow.nextElementSibling;
            var td = snipRow && snipRow.querySelector(".result-snippet");
            if (td) { snippet = textOf(td); break; }
        }
        out.push({title: textOf(ls[j]), url: ls[j].href, snippet: snippet});
    }
}
if (!out.length) {                                   // html.duckduckgo.com
    var hs = document.querySelectorAll("a.result__a");
    for (var m = 0; m < hs.length; m++) {
        var res = hs[m].closest(".result"), sn = res && res.querySelector(".result__snippet");
        out.push({title: textOf(hs[m]), url: hs[m].href, snippet: sn ? textOf(sn) : ""});
    }
}
var blocked = /bots use DuckDuckGo too|complete the following challenge/i.test(document.body.innerText || "");
return JSON.stringify({ok: true, results: out, blocked: blocked, url: location.href});""")


# -- sign-in forms (browser_login) ----------------------------------------------
_LOGIN_PRELUDE = r"""
function fieldsOf(root) {
    var all = (root || document).querySelectorAll("input"), out = [];
    for (var i = 0; i < all.length; i++) if (visible(all[i]) && !all[i].disabled) out.push(all[i]);
    return out;
}
function isPass(el) { return (el.type || "").toLowerCase() === "password"; }
function isOtp(el) {
    var ac = (el.getAttribute("autocomplete") || "").toLowerCase();
    var key = ((el.name || "") + " " + (el.id || "") + " " + (el.getAttribute("aria-label") || "") + " " +
               (el.placeholder || "")).toLowerCase();
    return ac === "one-time-code" || /\b(otp|totp|2fa|mfa|one.?time|verification code|auth(entication)? code|app_otp|security code)\b/.test(key);
}
function isUser(el) {
    var t = (el.type || "text").toLowerCase();
    if (["text", "email", "tel", ""].indexOf(t) < 0) return false;
    if (isOtp(el)) return false;
    var ac = (el.getAttribute("autocomplete") || "").toLowerCase();
    if (ac === "username" || ac === "email" || ac.indexOf("webauthn") >= 0) return true;
    var key = ((el.name || "") + " " + (el.id || "") + " " + (el.getAttribute("aria-label") || "") + " " +
               (el.placeholder || "")).toLowerCase();
    if (/search|query|coupon|promo|captcha/.test(key)) return false;
    return t === "email" || /user|login|email|e-mail|account|identifier|phone|handle|name/.test(key);
}
function loginForm() {
    // the visible password field (+ the username field before it), or a
    // username-only first step (Google / Microsoft style)
    var inputs = fieldsOf(document), pass = null, user = null, otp = null;
    for (var i = 0; i < inputs.length; i++) {
        if (!pass && isPass(inputs[i])) pass = inputs[i];
        if (!otp && isOtp(inputs[i])) otp = inputs[i];
    }
    var scope = pass ? (pass.form || document) : document;
    var candidates = fieldsOf(scope);
    for (var j = 0; j < candidates.length; j++) {
        var el = candidates[j];
        if (pass && el === pass) break;               // the field before the password
        if (isUser(el)) user = el;
    }
    if (!user && !pass) {
        for (var k = 0; k < inputs.length && !user; k++) if (isUser(inputs[k])) user = inputs[k];
        // a bare username step needs a form/button, not a lone search box
        if (user && !user.form && !document.querySelector("button,[type=submit]")) user = null;
    }
    return {pass: pass, user: user, otp: otp && !pass ? otp : null};
}
function submitterFor(el) {
    var form = el && el.form, scope = form || document, best = null;
    var btns = scope.querySelectorAll("button,input[type=submit],[role=button]");
    for (var i = 0; i < btns.length; i++) {
        var b = btns[i];
        if (!visible(b) || b.disabled) continue;
        var t = (textOf(b) || "").toLowerCase();
        if (/sign.?in|log.?in|next|continue|submit|verify/.test(t)) return b;
        if (!best && (b.type || "").toLowerCase() === "submit") best = b;
    }
    return best;
}
function mark(el, role) {
    var old = document.querySelectorAll('[data-friday-login="' + role + '"]');
    for (var i = 0; i < old.length; i++) old[i].removeAttribute("data-friday-login");
    if (el) el.setAttribute("data-friday-login", role);
}
function setValue(el, value) {
    el.scrollIntoView({block: "center"});
    if (el.focus) el.focus();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, value);
    el.dispatchEvent(new Event("input", {bubbles: true}));
    el.dispatchEvent(new Event("change", {bubbles: true}));
}
function pageError() {
    var sel = '[role=alert],.flash-error,.error,.alert-danger,.alert-error,[class*="error" i],[id*="error" i],[aria-live=assertive]';
    var els = document.querySelectorAll(sel);
    for (var i = 0; i < els.length; i++) {
        var tag = els[i].tagName;
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") continue;   // never a typed value
        var t = visible(els[i]) ? (els[i].innerText || "").replace(/\s+/g, " ").trim() : "";
        if (t && t.length < 300) return t;
    }
    return "";
}
"""


def _login_wrap(body):
    return _wrap(_LOGIN_PRELUDE + body)


def login_inspect():
    """What sign-in step the page is on. Marks the fields it found
    (data-friday-login="user"/"pass"/"submit") for the next script."""
    return _login_wrap("""
var f = loginForm();
mark(f.user, "user"); mark(f.pass, "pass");
var sub = submitterFor(f.pass || f.user || f.otp);
mark(sub, "submit");
var body = (document.body && document.body.innerText || "").slice(0, 20000).toLowerCase();
var captcha = !!document.querySelector('iframe[src*="recaptcha"],iframe[src*="hcaptcha"],iframe[src*="turnstile"],.g-recaptcha,.h-captcha,.cf-turnstile');
var twoFactor = !!f.otp || /two-factor|2-step|two-step|verification code|authentication code|enter the code/.test(body) && !f.pass && !f.user;
return JSON.stringify({ok: true, url: location.href, title: document.title,
    password: !!f.pass, username: !!f.user, submit: !!sub,
    userFilled: !!(f.user && f.user.value), twoFactor: twoFactor, captcha: captcha,
    error: pageError()});""")


def login_fill(username, password):
    """Fill the fields login_inspect() marked. Empty strings are skipped.
    Never returns the values."""
    return _login_wrap(f"""
var user = document.querySelector('[data-friday-login="user"]');
var pass = document.querySelector('[data-friday-login="pass"]');
var u = {_s(username)}, p = {_s(password)}, did = [];
if (user && u) {{ setValue(user, u); did.push("username"); }}
if (pass && p) {{ setValue(pass, p); did.push("password"); }}
if (!did.length) return fail("the sign-in fields disappeared");
return JSON.stringify({{ok: true, filled: did}});""")


def login_click_submit():
    return _login_wrap("""
var b = document.querySelector('[data-friday-login="submit"]');
if (!b) {
    var f = document.querySelector('[data-friday-login="pass"],[data-friday-login="user"]');
    if (f && f.form) { if (f.form.requestSubmit) f.form.requestSubmit(); else f.form.submit();
                       return JSON.stringify({ok: true, how: "form"}); }
    return fail("no sign-in button");
}
b.click();
return JSON.stringify({ok: true, how: "button", element: describe(b)});""")


def login_open_form():
    """On a page with no sign-in form: click its 'Sign in' / 'Log in' link."""
    return _login_wrap("""
var els = document.querySelectorAll("a,button,[role=button],[role=link]"), pick = null;
for (var i = 0; i < els.length && !pick; i++) {
    var t = textOf(els[i]).toLowerCase();
    if (visible(els[i]) && t.length < 40 && /^(sign ?in|log ?in|login|sign in to .*|log in to .*)$/.test(t)) pick = els[i];
}
if (!pick) return fail("no sign-in link on this page");
var d = describe(pick);
pick.click();
return JSON.stringify({ok: true, element: d});""")


def login_capture():
    """What the user has typed into the sign-in form right now (read only
    while Friday is waiting for them to sign in; goes to Python, which
    saves it to the encrypted vault -- never to Friday's model)."""
    return _login_wrap("""
var KEY = "__fridayLoginCapture";
function snapshot() {
    var g = loginForm(), fs = fieldsOf(document), pw = "";
    for (var i = 0; i < fs.length; i++) if (isPass(fs[i]) && fs[i].value) { pw = fs[i].value; break; }
    return {u: g.user ? g.user.value : "", p: pw, url: location.href};
}
// A form can be filled and submitted between two polls (a password
// manager does it in one go): stash the values at submit time, in this
// site's own sessionStorage, until the next poll reads and clears them.
if (!window.__fridayLoginHook) {
    window.__fridayLoginHook = true;
    var stash = function () {
        try { var s = snapshot(); if (s.p) sessionStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {}
    };
    document.addEventListener("submit", stash, true);
    document.addEventListener("click", function (ev) {
        var t = ev.target && ev.target.closest && ev.target.closest("button,input[type=submit],[role=button]");
        if (t) stash();
    }, true);
    document.addEventListener("keydown", function (ev) { if (ev.key === "Enter") stash(); }, true);
}
var f = loginForm(), now = snapshot(), early = null;
try { early = JSON.parse(sessionStorage.getItem(KEY) || "null"); sessionStorage.removeItem(KEY); } catch (e) {}
var user = now.u, pass = now.p, at = location.href;
if (!pass && early && early.p) { pass = early.p; at = early.url; if (!user) user = early.u; }
return JSON.stringify({ok: true, url: location.href, passUrl: pass ? at : "",
    username: user, password: pass,
    hasPassword: !!f.pass, hasUser: !!f.user, twoFactor: !!f.otp});""")


def page_text():
    """The readable text of a page for research: the main article when the
    page marks one, else the body, minus menus/footers/cookie banners."""
    return _wrap(r"""
function pick() {
    var cands = document.querySelectorAll('article, main, [role=main], #content, .content, #main');
    var best = null, bestLen = 0;
    for (var i = 0; i < cands.length; i++) {
        var n = (cands[i].innerText || "").length;
        if (n > bestLen) { best = cands[i]; bestLen = n; }
    }
    return bestLen > 600 ? best : document.body;
}
var root = pick();
var clone = root.cloneNode(true);
var junk = clone.querySelectorAll('nav, footer, header, aside, script, style, noscript, form, [role=navigation], [aria-hidden=true], .cookie, #cookie, [class*="cookie" i], [class*="consent" i]');
for (var j = 0; j < junk.length; j++) junk[j].remove();
var holder = document.createElement('div');
holder.style.cssText = 'position:absolute;left:-99999px;top:0;width:1000px';
holder.appendChild(clone);
document.body.appendChild(holder);
var text = clone.innerText || clone.textContent || "";
holder.remove();
if (text.replace(/\s+/g, "").length < 200) text = document.body.innerText || "";
var out = [], seen = {}, els = root.querySelectorAll("a[href]");
for (var k = 0; k < els.length && out.length < 40; k++) {
    var a = els[k], t = (a.innerText || "").replace(/\s+/g, " ").trim();
    if (!t || t.length < 3 || !/^https?:/.test(a.href) || seen[a.href]) continue;
    seen[a.href] = 1;
    out.push({href: a.href, text: t.slice(0, 120)});
}
var blocked = /bots use DuckDuckGo too|complete the following challenge|verify you are human|checking your browser|are you a robot|unusual traffic/i.test((document.body.innerText || "").slice(0, 3000));
return JSON.stringify({ok: true, url: location.href, title: document.title, text: text,
                       links: out, blocked: blocked});""")



# -- Act Scripts (act_scripts/browser.py) ----------------------------------------
# A form "is a search" when it only looks things up: role=search, or one
# visible text box called q/query/search/s/keyword(s) or type=search, and
# no password/email/file fields. Shared by snapshot() and element_info().
_FORM_HELPERS = r"""
function selectorFor(el) {
    if (el.id && /^[A-Za-z][\w-]*$/.test(el.id)) return "#" + el.id;
    var tag = el.tagName.toLowerCase();
    var name = el.getAttribute("name");
    if (name && /^[\w\-\[\]]+$/.test(name)) return tag + '[name="' + name + '"]';
    var aria = el.getAttribute("aria-label");
    if (aria && aria.length < 60 && aria.indexOf('"') < 0) return tag + '[aria-label="' + aria + '"]';
    var ph = el.getAttribute("placeholder");
    if (ph && ph.length < 60 && ph.indexOf('"') < 0) return tag + '[placeholder="' + ph + '"]';
    var txt = textOf(el);
    if (txt && txt.length <= 50) return "text=" + txt;
    return "";
}
function formOf(el) {
    if (!el) return null;
    if (el.form) return el.form;
    return el.closest ? el.closest("form") : null;
}
function isSearchForm(form) {
    if (!form) return false;
    if ((form.getAttribute("role") || "").toLowerCase() === "search") return true;
    var boxes = 0, search = 0, risky = 0;
    var els = form.querySelectorAll("input, textarea, select");
    for (var i = 0; i < els.length; i++) {
        var e = els[i], t = (e.type || "").toLowerCase();
        if (t === "hidden" || t === "submit" || t === "button" || t === "image" || t === "reset") continue;
        if (t === "password" || t === "email" || t === "file" || t === "tel") risky++;
        if (!visible(e)) continue;
        boxes++;
        var n = ((e.name || "") + " " + (e.id || "")).toLowerCase();
        if (t === "search" || /(^|\W)(q|s|query|search|keywords?|term)(\W|$)/.test(n)) search++;
    }
    return risky === 0 && boxes <= 2 && search >= 1;
}
function submits(el) {
    if (!el) return false;
    var tag = el.tagName.toLowerCase(), t = (el.getAttribute("type") || "").toLowerCase();
    if (tag === "input") return t === "submit" || t === "image";
    if (tag === "button") return !!formOf(el) && (t === "" || t === "submit");
    return false;
}
"""


def snapshot(max_text=4000, max_controls=60):
    """What a page looks like to someone about to act on it: url, title,
    the visible text (trimmed) and the controls on screen, each with a
    selector that works with click()/fill() and whether it would submit
    a form. Password fields are listed but their values never are."""
    return _wrap(_FORM_HELPERS + f"""
var maxText = {int(max_text)}, maxControls = {int(max_controls)};
var text = (document.body && document.body.innerText || "").replace(/\\n{{3,}}/g, "\\n\\n");
var controls = [], seen = {{}};
var els = document.querySelectorAll(
    "a[href], button, input, textarea, select, [role=button], [role=link], [role=tab], [role=menuitem], summary");
for (var i = 0; i < els.length && controls.length < maxControls; i++) {{
    var el = els[i];
    var type = (el.getAttribute("type") || "").toLowerCase();
    if (type === "hidden" || !visible(el)) continue;
    var sel = selectorFor(el);
    if (!sel || seen[sel]) continue;
    seen[sel] = 1;
    var tag = el.tagName.toLowerCase();
    var label = textOf(el);
    if (!label && el.labels && el.labels.length) label = textOf(el.labels[0]);
    if (type === "password") label = label || "password";
    var form = formOf(el);
    controls.push({{selector: sel, tag: tag, type: type, label: label.slice(0, 80),
                    href: tag === "a" ? (el.href || "").slice(0, 160) : "",
                    submits: submits(el), in_form: !!form,
                    search_form: isSearchForm(form), disabled: !!el.disabled}});
}}
return JSON.stringify({{ok: true, url: location.href, title: document.title,
                       text: text.slice(0, maxText), truncated: text.length > maxText,
                       controls: controls}});""")


def element_info(selector):
    """What `selector` points at (":focus" works for the focused field):
    tag, type, text, link, whether clicking it / pressing Enter in it
    would submit a form, and whether that form is only a search."""
    return _wrap(_FORM_HELPERS + f"""
var sel = {_s(selector)};
var el = sel === ":focus" ? document.activeElement : find(sel);
if (!el || el === document.body) return JSON.stringify({{ok: true, found: false}});
var form = formOf(el);
var tag = el.tagName.toLowerCase(), type = (el.getAttribute("type") || "").toLowerCase();
var action = form ? (form.getAttribute("action") || "") : "";
var method = form ? (form.getAttribute("method") || "get").toLowerCase() : "";
return JSON.stringify({{ok: true, found: true, tag: tag, type: type,
                       text: textOf(el).slice(0, 120), href: tag === "a" ? (el.href || "") : "",
                       submits: submits(el), in_form: !!form, search_form: isSearchForm(form),
                       form_action: action.slice(0, 200), form_method: method,
                       password: type === "password"}});""")


# -- sign-up forms (create_web_account) ---------------------------------------------
def _signup_wrap(body):
    return _login_wrap(r"""
function labelOf(el) {
    var t = "";
    if (el.id) { var l = document.querySelector('label[for="' + el.id.replace(/"/g, '\\"') + '"]'); if (l) t = l.innerText; }
    if (!t && el.closest("label")) t = el.closest("label").innerText;
    t = t || el.getAttribute("aria-label") || el.placeholder || el.name || el.id || el.type || "";
    return t.replace(/\s+/g, " ").trim().slice(0, 80);
}
function selectorOf(el) {
    if (el.id && document.querySelectorAll("#" + CSS.escape(el.id)).length === 1) return "#" + CSS.escape(el.id);
    if (el.name) return el.tagName.toLowerCase() + '[name="' + el.name.replace(/"/g, '\\"') + '"]';
    return "";
}
function isEmail(el) {
    var t = (el.type || "").toLowerCase();
    if (t === "email") return true;
    if (["text", ""].indexOf(t) < 0) return false;
    var key = ((el.name || "") + " " + (el.id || "") + " " + (el.getAttribute("autocomplete") || "") + " " +
               (el.placeholder || "") + " " + (el.getAttribute("aria-label") || "")).toLowerCase();
    return /e-?mail/.test(key) && !/confirm|repeat|again|verify/.test(key);
}
function isEmailConfirm(el) {
    var key = ((el.name || "") + " " + (el.id || "") + " " + (el.placeholder || "") + " " + (el.getAttribute("aria-label") || "")).toLowerCase();
    return /e-?mail/.test(key) && /confirm|repeat|again|verify/.test(key);
}
function isUsername(el) {
    var t = (el.type || "text").toLowerCase();
    if (["text", ""].indexOf(t) < 0 || isEmail(el)) return false;
    var ac = (el.getAttribute("autocomplete") || "").toLowerCase();
    if (ac === "username") return true;
    var key = ((el.name || "") + " " + (el.id || "") + " " + (el.placeholder || "") + " " + (el.getAttribute("aria-label") || "")).toLowerCase();
    return /user.?name|login|handle|screen.?name|nickname|display.?name/.test(key) && !/first|last|full/.test(key);
}
function signupForm() {
    var inputs = fieldsOf(document), out = {email: null, email2: null, user: null, pass: null, pass2: null};
    for (var i = 0; i < inputs.length; i++) {
        var el = inputs[i];
        if (isPass(el)) { if (!out.pass) out.pass = el; else if (!out.pass2) out.pass2 = el; continue; }
        if (!out.email && isEmail(el)) { out.email = el; continue; }
        if (!out.email2 && isEmailConfirm(el)) { out.email2 = el; continue; }
        if (!out.user && isUsername(el)) out.user = el;
    }
    return out;
}
""" + body)


def signup_inspect():
    """The sign-up step the page is on: marks the email / username /
    password (+ confirm) fields (data-friday-signup) and lists the other
    fields still to fill (labels + selectors, never values)."""
    return _signup_wrap(r"""
var f = signupForm();
var marks = {email: f.email, email2: f.email2, user: f.user, pass: f.pass, pass2: f.pass2};
var old = document.querySelectorAll("[data-friday-signup]");
for (var i = 0; i < old.length; i++) old[i].removeAttribute("data-friday-signup");
for (var k in marks) if (marks[k]) marks[k].setAttribute("data-friday-signup", k);
var scope = (f.pass || f.email || f.user || {}).form || document;
var others = [], els = scope.querySelectorAll("input, select, textarea");
for (var j = 0; j < els.length && others.length < 15; j++) {
    var el = els[j], t = (el.type || "").toLowerCase();
    if (el.hasAttribute("data-friday-signup") || !visible(el) || el.disabled) continue;
    if (["hidden", "submit", "button", "image", "reset", "file", "search"].indexOf(t) >= 0) continue;
    var filled = (t === "checkbox" || t === "radio") ? el.checked : !!el.value;
    if (filled) continue;
    others.push({label: labelOf(el), type: el.tagName === "SELECT" ? "select" : (t || el.tagName.toLowerCase()),
                 required: !!(el.required || el.getAttribute("aria-required") === "true"),
                 selector: selectorOf(el)});
}
var btn = null, bs = scope.querySelectorAll("button, input[type=submit], [role=button]");
for (var b = 0; b < bs.length; b++) {
    if (!visible(bs[b]) || bs[b].disabled) continue;
    var bt = (textOf(bs[b]) || bs[b].value || "").trim();
    if (/sign.?up|register|create|join|continue|next|submit|get started/i.test(bt)) { btn = bs[b]; break; }
    if (!btn && (bs[b].type || "").toLowerCase() === "submit") btn = bs[b];
}
var captcha = !!document.querySelector('iframe[src*="recaptcha"],iframe[src*="hcaptcha"],iframe[src*="turnstile"],.g-recaptcha,.h-captcha,.cf-turnstile');
return JSON.stringify({ok: true, url: location.href, title: document.title,
    email: !!f.email, email2: !!f.email2, username: !!f.user, password: !!f.pass, confirm: !!f.pass2,
    others: others, submit: btn ? (textOf(btn) || btn.value || "").trim().slice(0, 40) : "",
    submitSelector: btn ? selectorOf(btn) : "", captcha: captcha, error: pageError()});""")


def signup_fill(email, username, password):
    """Fill the fields signup_inspect() marked. Never returns the values."""
    return _signup_wrap(f"""
var vals = {{email: {_s(email)}, email2: {_s(email)}, user: {_s(username)},
            pass: {_s(password)}, pass2: {_s(password)}}};
var did = [];
for (var k in vals) {{
    var el = document.querySelector('[data-friday-signup="' + k + '"]');
    if (el && vals[k]) {{ setValue(el, vals[k]); did.push(k); }}
}}
if (!did.length) return fail("the sign-up fields disappeared");
return JSON.stringify({{ok: true, filled: did}});""")


def signup_open_form():
    """Click the page's 'Sign up' / 'Create account' / 'Register' link."""
    return _wrap(r"""
var els = document.querySelectorAll("a,button,[role=button],[role=link]"), pick = null;
var re = /^(sign ?up|sign up (for )?free|register|create (an |your |a free )?account|join( now| free| for free)?|get started( for free)?|create account|new account)$/i;
for (var i = 0; i < els.length && !pick; i++) {
    var t = (textOf(els[i]) || "").trim();
    if (visible(els[i]) && t.length < 40 && re.test(t)) pick = els[i];
}
for (var j = 0; j < els.length && !pick; j++) {
    var h = (els[j].getAttribute("href") || "").toLowerCase();
    if (visible(els[j]) && /signup|sign-up|register|join|create-account/.test(h)) pick = els[j];
}
if (!pick) return fail("no sign-up link on this page");
var d = describe(pick);
pick.click();
return JSON.stringify({ok: true, element: d});""")
