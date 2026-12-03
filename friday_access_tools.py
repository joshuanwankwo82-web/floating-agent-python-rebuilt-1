"""Friday's reach into his own panels -- everything except Settings ->
Permissions, which is the user's alone (Friday obeys it but can neither
read nor change it; see permissions.touches_protected).

    Profile         get_profile, update_profile
    Friday's email  check_email, read_email, send_email
    Accounts        create_web_account  (+ browser_login in browser_tools)
    To-do list      (task tools in agent_tools: add_task, list_tasks, ...)
    Keys & Connect  list_ai_models, check_ai_models, add_ai_model, remove_ai_model
    Image / Video   generate_image, generate_video
    Appearance      set_app_theme

Every tool returns a string and never raises. Secrets (passwords, app
passwords, tokens, API keys) never appear in a result.
"""
import os
import threading
import time
from pathlib import Path

_PROFILE_FIELDS = {
    "name": "name", "dev_names": "dev_names", "aliases": "dev_names", "bio": "bio",
    "about": "bio", "interests": "interests", "goals": "goals", "photo": "photo",
    "connected_apps": "connected_apps",
}


def _err(exc):
    return str(exc) or exc.__class__.__name__


# -- Profile ------------------------------------------------------------------------
def get_profile() -> str:
    """Everything in Settings -> Profile that Friday may use, without any
    secret: the user's name, bio, interests, goals, links, connected apps
    and GitHub identities; Friday's own email addresses; and the websites
    with saved logins (account names only)."""
    try:
        import user_profile
        from friday_browser import logins
        p = user_profile.load()
    except Exception as exc:  # noqa: BLE001
        return f"Error reading the profile: {_err(exc)}"
    lines = ["Settings -> Profile:"]
    for key, label in (("name", "Name"), ("dev_names", "Also known as"), ("bio", "About them"),
                       ("interests", "Interests"), ("goals", "Goals"), ("photo", "Photo")):
        if (p.get(key) or "").strip():
            lines.append(f"- {label}: {p[key].strip()}")
    links = {k: v for k, v in (p.get("links") or {}).items() if (v or "").strip()}
    if links:
        lines.append("- Links: " + ", ".join(f"{k}={v}" for k, v in links.items()))
    if p.get("connected_apps"):
        lines.append("- Apps they use: " + ", ".join(p["connected_apps"]))
    authors = [a.get("username") or a.get("email") for a in p.get("github_authors") or []]
    if authors:
        lines.append("- GitHub identities (for commits/pushes): " + ", ".join(a for a in authors if a))
    mails = [e.get("address") for e in p.get("emails") or [] if e.get("address")]
    lines.append("- Friday's own email: " + (", ".join(mails) if mails else
                 "none yet (the user can add one under Friday's email)"))
    sites = logins.saved_sites()
    if sites:
        lines.append("- Saved web logins: " + ", ".join(
            f"{r['site']} ({r['username'] or r['email'] or 'no username'})" for r in sites))
    if len(lines) == 1:
        lines.append("(empty -- the user hasn't filled in their profile yet)")
    lines.append("(Passwords, app passwords and tokens are never shown.)")
    return "\n".join(lines)


def update_profile(field: str, value: str) -> str:
    """Change one field of the user's profile in Settings -> Profile --
    only when the user asks you to (e.g. "add photography to my
    interests", "my website is now ada.dev").

    Args:
        field: name, dev_names, bio, interests, goals, photo,
            connected_apps (comma-separated), or links.<site> e.g.
            links.github, links.website, links.linkedin.
        value: The new value (replaces the old one; "" clears it).
    """
    try:
        import user_profile
        p = user_profile.load()
        key = (field or "").strip().lower()
        value = str(value or "").strip()
        if key.startswith("links."):
            site = key.split(".", 1)[1]
            if site not in p["links"]:
                return (f"Error: there's no '{site}' link in the profile. Links: "
                        + ", ".join(p["links"]))
            p["links"][site] = value
        elif key in _PROFILE_FIELDS:
            real = _PROFILE_FIELDS[key]
            p[real] = ([a.strip() for a in value.split(",") if a.strip()]
                       if real == "connected_apps" else value)
        elif key in ("emails", "credentials", "web_passwords", "github_authors", "passwords"):
            return ("Error: passwords, email accounts and tokens can't be changed this way -- "
                    "web logins are saved by browser_login / create_web_account, the rest by "
                    "the user in Settings -> Profile.")
        else:
            return ("Error: unknown field. Use name, dev_names, bio, interests, goals, photo, "
                    "connected_apps or links.<site>.")
        user_profile.save(p)
        user_profile._notify("profile", "")
        return f"Updated {field} in the profile." if value else f"Cleared {field} in the profile."
    except Exception as exc:  # noqa: BLE001
        return f"Error updating the profile: {_err(exc)}"


# -- Friday's email ----------------------------------------------------------------
def check_email(search: str = "", address: str = "", unread_only: bool = False,
                since_hours: int = 48, limit: int = 8) -> str:
    """Check Friday's own inbox (the email in Settings -> Profile ->
    Friday's email), spam folder included -- e.g. for a verification code
    or a "confirm your email" link after signing up to a site. Codes and
    verification links are pulled out for you.

    Args:
        search: Only messages mentioning this (a site name, sender or word).
        address: Which of Friday's addresses (default: the first).
        unread_only: Only unread messages.
        since_hours: How far back to look (default 48).
        limit: How many messages at most (default 8).
    """
    try:
        import friday_mail
        msgs = friday_mail.check(address, search, bool(unread_only), since_hours or 48, limit or 8)
    except Exception as exc:  # noqa: BLE001
        return f"Error checking email: {_err(exc)}"
    if not msgs:
        what = f" mentioning {search!r}" if search else ""
        return (f"No email{what} in the last {since_hours or 48} hours. If you're waiting for a "
                "verification email, wait ~20 seconds and check again.")
    lines = [f"{len(msgs)} message(s), newest first:"]
    for m in msgs:
        lines.append(f"- [{m['id']}] {m['date']} -- from {m['from']} -- {m['subject']!r}"
                     + (" (spam folder)" if m["folder"] != "INBOX" else ""))
        if m["codes"]:
            lines.append("    codes: " + ", ".join(m["codes"]))
        for link in m["links"][:3]:
            lines.append(f"    link: {link['text'] + ' -> ' if link['text'] else ''}{link['href']}")
        if m["snippet"]:
            lines.append("    " + m["snippet"][:200])
    lines.append("Read one in full with read_email(id). Open a verification link with "
                 "browser_navigate (visible) so the account is confirmed in Friday's browser.")
    return "\n".join(lines)


def read_email(message_id: str) -> str:
    """Read one message from Friday's inbox in full (ids come from check_email).

    Args:
        message_id: The id shown in brackets by check_email.
    """
    try:
        import friday_mail
        m = friday_mail.read(message_id)
    except Exception as exc:  # noqa: BLE001
        return f"Error reading that email: {_err(exc)}"
    text = (m["text"] or "")[:8000]
    out = [f"From: {m['from']}", f"To: {m['to']}", f"Date: {m['date']}", f"Subject: {m['subject']}"]
    if m["codes"]:
        out.append("Codes: " + ", ".join(m["codes"]))
    out += ["", text]
    if m["all_links"]:
        out += ["", "Links:"] + [f"- {l['text'] + ': ' if l['text'] else ''}{l['href']}"
                                 for l in m["all_links"][:20]]
    return "\n".join(out)


def send_email(to: str, subject: str, body: str, from_address: str = "") -> str:
    """Send an email from Friday's own address (Settings -> Profile ->
    Friday's email). Only when the user asks for it or a task clearly
    needs it.

    Args:
        to: Recipient address(es), comma-separated.
        subject: Subject line.
        body: Plain-text message.
        from_address: Which of Friday's addresses (default: the first).
    """
    try:
        import friday_mail
        sender = friday_mail.send(to, subject, body, from_address)
    except Exception as exc:  # noqa: BLE001
        return f"Error sending email: {_err(exc)}"
    return f"Sent {subject!r} to {to} from {sender}."


# -- creating accounts ---------------------------------------------------------------
def create_web_account(site: str = "", username: str = "", email: str = "",
                       new_password: bool = False) -> str:
    """Sign Friday up for an account on a website, in his visible Browser.
    Uses Friday's own email (Settings -> Profile -> Friday's email) and a
    strong password he makes up; the login is saved to Profile -> Web
    passwords BEFORE the form is sent, and you never see the password.
    Opens the site's sign-up page if needed and fills email / username /
    password (+ confirm). It does NOT submit: it tells you which other
    fields to fill (name, birthday, terms...) with browser_fill /
    browser_click and which button to press. Then use check_email for the
    verification code or link. Afterwards browser_login signs in with it.

    Args:
        site: The website, e.g. "github.com" (empty = the site in Friday's tab).
        username: A username to register, if the site asks for one.
        email: Which of Friday's addresses (default: the first).
        new_password: Make a fresh password instead of reusing the one
            already saved for this site and email (e.g. the site rejected it).
    """
    try:
        from friday_browser import control
        r = control.create_account(site, email, username, bool(new_password))
    except Exception as exc:  # noqa: BLE001
        return f"Error creating the account: {_err(exc)}"
    if r["status"] == "no_form":
        return (f"There's no sign-up form on {r['url']} and no 'Sign up' link Friday could find. "
                "Look for it with browser_get_links / browser_navigate, then call "
                "create_web_account again.")
    lines = [f"Filling in the sign-up form on {r['host']} with Friday's email {r['email']}"
             + (f" and username {r['username']}" if r["username"] else "") + "."]
    if r["password_step_pending"]:
        lines.append("This step only asks for the email/username; submit it, then call "
                     "create_web_account again on the password step (no password was made yet).")
    else:
        how = "reused the password already saved" if r["reused"] else "made a new strong password"
        lines.append(f"Friday {how} -- saved in Profile -> Web passwords as {r['saved_as']!r} "
                     "(you never see it).")
    lines.append("Filled: " + (", ".join(r["filled"]) or "nothing"))
    if r["username_field_empty"]:
        lines.append("The form also wants a USERNAME: call create_web_account again with "
                     "username=... (or fill it with browser_fill).")
    others = r["others"]
    if others:
        lines.append("Still to fill (use browser_fill / browser_select_option / browser_click):")
        for o in others:
            lines.append(f"- {o['label'] or o['type']} [{o['type']}{', required' if o['required'] else ''}]"
                         + (f" -> selector {o['selector']}" if o["selector"] else ""))
    if r["captcha"]:
        lines.append("The form has a captcha -- ask the user to solve it in the Browser.")
    if r["submit"]:
        lines.append(f"Then press {r['submit']!r}" + (f" (browser_click {r['submit_selector']})"
                                                      if r["submit_selector"] else "") + ".")
    lines.append("After submitting: check_email(search=" + repr(r["host"].split(".")[0])
                 + ") for the verification code or link.")
    return "\n".join(lines)


# -- Keys & Connect ---------------------------------------------------------------------
def _faculty(name):
    import settings_store
    if not name:
        return ""
    want = name.strip().lower()
    for f in settings_store.FACULTIES:
        if f.lower() == want or f.lower().startswith(want):
            return f
    raise ValueError(f"unknown kind {name!r} -- one of: {', '.join(settings_store.FACULTIES)}")


def list_ai_models(kind: str = "") -> str:
    """List the AI models and service keys in Settings -> Keys & Connect,
    by kind (Thinking, Coding, Image Generation, Research ...), with each
    one's last connection check. Keys are never shown.

    Args:
        kind: Only this kind (default: all).
    """
    try:
        import settings_store
        fac = _faculty(kind)
        data = settings_store.load()
    except Exception as exc:  # noqa: BLE001
        return f"Error: {_err(exc)}"
    lines = []
    for f in settings_store.FACULTIES:
        if fac and f != fac:
            continue
        rows = data.get(f) or []
        if not rows:
            continue
        lines.append(f"{f}:")
        for e in rows:
            status = {"connected": "connected", "error": "NOT connected"}.get(e.get("status"), "not checked")
            key = "key saved" if e.get("api_key") else "no key"
            detail = f" -- {e['detail'][:90]}" if e.get("detail") and e.get("status") == "error" else ""
            lines.append(f"- {e.get('name')} [{e.get('model')}] {status}, {key}{detail}")
    return "\n".join(lines) or "No models in Keys & Connect yet."


def check_ai_models(kind: str = "") -> str:
    """Run the live connection check on the models in Keys & Connect
    (like its "Check all" button) and report which work.

    Args:
        kind: Only this kind (default: all).
    """
    try:
        import settings_checks
        import settings_store
        fac = _faculty(kind)
        data = settings_store.load()
        items = [(f, e) for f in settings_store.FACULTIES if not fac or f == fac
                 for e in data.get(f) or []]
        if not items:
            return "Nothing to check."
        results = {}
        lock = threading.Lock()

        def on_result(f, entry_id, ok, detail):
            with lock:
                results[(f, entry_id)] = (ok, detail)
        settings_checks.check_many(items, on_result)
        fresh = settings_store.load()
        now = time.time()
        for (f, entry_id), (ok, detail) in results.items():
            if ok is None:
                continue
            for e in fresh.get(f) or []:
                if e.get("id") == entry_id:
                    e["status"] = "connected" if ok else "error"
                    e["detail"] = detail
                    e["last_checked"] = now
        settings_store.save(fresh)
        settings_store.notify_changed()
    except Exception as exc:  # noqa: BLE001
        return f"Error checking models: {_err(exc)}"
    good = sum(1 for ok, _ in results.values() if ok)
    bad = [(f, eid, d) for (f, eid), (ok, d) in results.items() if ok is False]
    names = {(f, e.get("id")): e.get("name") for f, e in items}
    lines = [f"Checked {len(results)}: {good} connected, {len(bad)} not connected."]
    for f, eid, d in bad[:12]:
        lines.append(f"- {f}: {names.get((f, eid))} -- {(d or '')[:100]}")
    return "\n".join(lines)


def add_ai_model(api_key: str, kind: str = "Thinking", model: str = "", base_url: str = "",
                 name: str = "") -> str:
    """Add an AI model / API key to Settings -> Keys & Connect (when the
    user gives you a key and asks you to add it), then check it.

    Args:
        api_key: The key the user gave you.
        kind: Thinking, Coding, Planning, Review, Image Generation,
            Research, Embedding ... (default Thinking).
        model: Model id (default: the provider's suggested model).
        base_url: The provider's API address -- needed only when the key's
            provider can't be recognised from its shape.
        name: Display name (default: the provider's name).
    """
    try:
        import provider_autodetect as pa
        import settings_checks
        import settings_store
        fac = _faculty(kind) or "Thinking"
        hint = pa.preset_for_base_url(base_url) if base_url else pa.detect_provider(api_key)
        if not base_url and not hint:
            return ("Error: I can't tell which provider that key is for from its shape -- ask the "
                    "user for the provider's API address (base_url).")
        base = base_url or hint["base_url"]
        style = (hint or {}).get("api_style") or pa.infer_api_style(base)
        model = (model or ((hint or {}).get("model_hint") or "").split(",")[0]).strip()
        if not model:
            return "Error: which model? Pass model=... (e.g. the provider's model id)."
        label = name or (hint or {}).get("name") or base
        data = settings_store.load()
        added = settings_store.add_models(data, fac, label, [model], api_key.strip(), base, api_style=style)
        if not added:
            return f"{label} - {model} is already in {fac}."
        entry = added[0]
        ok, detail = settings_checks.run_check(entry)
        if ok is not None:
            settings_store.update_check_result(data, fac, entry["id"], ok, detail, time.time())
        settings_store.notify_changed()
    except Exception as exc:  # noqa: BLE001
        return f"Error adding the model: {_err(exc)}"
    state = "connected" if ok else ("check inconclusive" if ok is None else f"NOT connected ({(detail or '')[:120]})")
    return f"Added {entry['name']} to {fac} in Keys & Connect -- {state}. (Key stored encrypted.)"


def remove_ai_model(model: str, kind: str = "") -> str:
    """Remove a model from Settings -> Keys & Connect (when the user asks).

    Args:
        model: Its name or model id, as list_ai_models shows it.
        kind: Its kind, if the same model is under several.
    """
    try:
        import settings_store
        fac = _faculty(kind)
        data = settings_store.load()
        want = model.strip().lower()
        hits = [(f, e) for f in settings_store.FACULTIES if not fac or f == fac
                for e in data.get(f) or []
                if want in ((e.get("name") or "").lower(), (e.get("model") or "").lower(), e.get("id"))]
        if not hits:
            return f"No model called {model!r} in Keys & Connect."
        if len(hits) > 1:
            return ("Several match: " + "; ".join(f"{f}: {e['name']}" for f, e in hits)
                    + ". Say which kind.")
        f, e = hits[0]
        settings_store.remove_model(data, f, e["id"])
        settings_store.notify_changed()
    except Exception as exc:  # noqa: BLE001
        return f"Error removing the model: {_err(exc)}"
    return f"Removed {e['name']} from {f}."


# -- Image / Video generation ----------------------------------------------------------
def generate_image(prompt: str, aspect: str = "1:1") -> str:
    """Make an image with the Image Generation panel's engine (the provider
    chosen there, or Friday's local art renderer) and save it to the
    panel's output folder.

    Args:
        prompt: What to draw, in detail.
        aspect: 1:1, 16:9, 9:16, 4:3 or 3:4.
    """
    try:
        from friday_chat.imagegen import ChatImageEngine
        img = ChatImageEngine().generate(prompt, aspect or "1:1")
    except Exception as exc:  # noqa: BLE001
        return f"Error generating the image: {_err(exc)}"
    return (f"Image saved to {img.path} ({img.engine}, {img.aspect}, {img.elapsed_seconds:.1f}s)."
            + (f" Note: {img.note}" if img.note else ""))


def generate_video(prompt: str, seconds: float = 4.0, style: str = "Mist", aspect: str = "16:9",
                   motion: str = "Drift") -> str:
    """Make a short motion clip with the Video Generation panel's local
    renderer (title + animated art; not an AI video model) and save it.

    Args:
        prompt: The title/brief shown in the clip.
        seconds: 1-10.
        style: Mist, Glass, Paper or Ember.
        aspect: 16:9, 1:1 or 9:16.
        motion: Still, Push in, Pan right, Orbit or Drift.
    """
    try:
        from friday_video.model import DEFAULT_OUTPUT_DIR, VideoRequest
        from friday_video.renderer import ffmpeg_available, render_video
        req = VideoRequest(prompt=prompt, style=style or "Mist", aspect=aspect or "16:9",
                           seconds=float(seconds or 4), motion=motion or "Drift",
                           quality="Draft", format="mp4" if ffmpeg_available() else "gif")
        out_dir = Path(os.path.expanduser(str(DEFAULT_OUTPUT_DIR)))
        out_dir.mkdir(parents=True, exist_ok=True)
        out = render_video(req, out_dir)
    except Exception as exc:  # noqa: BLE001
        return f"Error making the video: {_err(exc)}"
    return f"Video saved to {out.output_path} ({out.format}, {out.frames_written} frames)."


# -- Appearance ----------------------------------------------------------------------------
def set_app_theme(theme: str) -> str:
    """Switch Friday's whole look (every panel): grey, black or white.

    Args:
        theme: grey, black or white.
    """
    try:
        import friday_theme
        want = (theme or "").strip().lower()
        if want not in friday_theme.THEME_NAMES:
            return f"Error: pick one of {', '.join(friday_theme.THEME_NAMES)}."
        friday_theme.set_theme(want)
    except Exception as exc:  # noqa: BLE001
        return f"Error changing the theme: {_err(exc)}"
    return f"Switched Friday's theme to {want}."


ACCESS_TOOLS = [get_profile, update_profile, check_email, read_email, send_email,
                create_web_account, list_ai_models, check_ai_models,
                add_ai_model, remove_ai_model, generate_image, generate_video, set_app_theme]
