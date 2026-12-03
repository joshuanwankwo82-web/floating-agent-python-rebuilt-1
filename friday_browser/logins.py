"""Which saved web login (Settings -> Profile -> Web passwords) belongs to
the page in Friday's Browser, and saving a login the user typed there.

No Qt here. Passwords never leave this module except to go into the page
being signed in to (control.login_fill) or into the encrypted vault
(user_profile.add_web_credential) -- callers report usernames, never
passwords.

Matching is by *site*, strictly: a login saved for github.com is only
ever offered to github.com (or a subdomain of it, like gist.github.com),
never to a look-alike host -- the same rule a browser's password manager
follows, so a phishing page can't be handed a password.
"""
import ipaddress
import re
from urllib.parse import urlsplit

_TWO_PART_SUFFIXES = {"co", "com", "org", "net", "gov", "edu", "ac", "ng", "uk", "or", "ne"}
_DOMAIN_RE = re.compile(r"((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,})", re.I)

# Hosts where anyone can get a subdomain -- a login saved as "GitHub" must
# not match someone's page on github.io, and one saved for a site there
# only matches that exact host.
_SHARED_HOSTS = {"github.io", "gitlab.io", "netlify.app", "vercel.app", "pages.dev",
                 "herokuapp.com", "web.app", "firebaseapp.com", "blogspot.com",
                 "wordpress.com", "glitch.me", "repl.co", "onrender.com", "fly.dev",
                 "azurewebsites.net", "appspot.com", "s3.amazonaws.com", "ngrok.io",
                 "ngrok-free.app", "trycloudflare.com", "workers.dev", "surge.sh"}

# Access tokens people keep in the github.com row for Git (git_bridge uses
# that row's password as a token). They are not web passwords.
_TOKEN_PREFIXES = ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "glpat-",
                   "xoxb-", "xoxp-", "sk-", "hf_")


def _profile():
    import user_profile
    return user_profile


def site_host(text):
    """'https://www.github.com/login' / 'github.com' / 'GitHub' -> 'github.com'
    / 'github.com' / 'github' (a bare name, matched by site name)."""
    text = str(text or "").strip().lower()
    # "github.com (ada)" -- a second account saved for the same site
    text = re.sub(r"\s*\([^()]*\)\s*$", "", text) or text
    if not text:
        return ""
    if "://" in text:
        try:
            host = urlsplit(text).hostname or ""
        except ValueError:
            host = ""
    else:
        host = text.split("/")[0].split("?")[0]
        if ":" in host and not host.startswith("["):
            host = host.split(":")[0]
        if " " in host or "." not in host:
            found = _DOMAIN_RE.search(text)
            host = found.group(1) if found else re.sub(r"[^a-z0-9-]", "", text.split()[0])
    host = host.strip(".")
    return host[4:] if host.startswith("www.") else host


def _is_ip(host):
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return host == "localhost"


def registrable(host):
    """The site a host belongs to: gist.github.com -> github.com,
    accounts.bbc.co.uk -> bbc.co.uk. IPs and localhost stay whole."""
    host = site_host(host)
    if not host or _is_ip(host) or "." not in host:
        return host
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in _TWO_PART_SUFFIXES and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def matches(saved_site, page_url):
    """Does the login saved for `saved_site` belong to the page at `page_url`?"""
    page = site_host(page_url)
    saved = site_host(saved_site)
    if not page or not saved:
        return False
    if "." not in saved and not _is_ip(saved):          # a bare name: "GitHub"
        reg = registrable(page)
        return reg not in _SHARED_HOSTS and reg.split(".")[0] == saved
    if _is_ip(saved) or _is_ip(page):
        return saved == page
    if page == saved:
        return True
    if registrable(saved) in _SHARED_HOSTS or registrable(page) in _SHARED_HOSTS:
        return False                                      # alice.github.io != bob.github.io
    if page.endswith("." + saved):
        return True
    # a login saved for a subdomain (accounts.x.com) also works on x.com
    return registrable(saved) == registrable(page) and saved.endswith("." + registrable(page)) \
        and page == registrable(page)


def is_token_like(password):
    return str(password or "").strip().lower().startswith(_TOKEN_PREFIXES)


def find(page_url, username=""):
    """Saved logins usable on `page_url`: rows with a real password (not a
    Git token), best match first. `username` narrows to one account."""
    page = site_host(page_url)
    rows = []
    for row in _profile().load().get("credentials") or []:
        if not isinstance(row, dict):
            continue
        pw = str(row.get("password") or "")
        if not pw or is_token_like(pw) or not matches(row.get("site"), page_url):
            continue
        rows.append({"site": str(row.get("site") or ""), "username": str(row.get("username") or ""),
                     "email": str(row.get("email") or ""), "password": pw})
    if username:
        want = username.strip().lower()
        rows = [r for r in rows if want in (r["username"].lower(), r["email"].lower())]
    rows.sort(key=lambda r: 0 if site_host(r["site"]) == page else 1)
    return rows


def accounts(rows):
    """The distinct account names in `rows` (username, else email)."""
    out = []
    for r in rows:
        name = r["username"] or r["email"] or "(no username)"
        if name not in out:
            out.append(name)
    return out


def saved_sites():
    """Every saved web login, WITHOUT passwords: [{site, username, email,
    usable}] -- usable is False for a row holding a Git access token."""
    out = []
    for row in _profile().load().get("credentials") or []:
        if not isinstance(row, dict) or not row.get("site"):
            continue
        out.append({"site": str(row["site"]), "username": str(row.get("username") or ""),
                    "email": str(row.get("email") or ""),
                    "usable": bool(row.get("password")) and not is_token_like(row.get("password"))})
    return out


def save_login(page_url, username, password, email=""):
    """Save a login the user typed on `page_url` into Profile -> Web
    passwords. Replaces an earlier web login for the same site, but never
    a row holding a Git access token (that row keeps working for Git; the
    web login gets its own row). Returns the site name it was saved under."""
    host = site_host(page_url)
    if not host or not password:
        raise ValueError("nothing to save")
    username = str(username or "").strip()
    email = str(email or "").strip()
    if not email and "@" in username:
        email = username
    site = host
    for row in _profile().load().get("credentials") or []:
        if not isinstance(row, dict):
            continue
        if site_host(row.get("site")) == host and is_token_like(row.get("password")):
            site = host + " (web login)"
            break
    # an earlier web login for this host saved under another spelling
    # ("https://github.com/login") is replaced, not duplicated
    for row in _profile().load().get("credentials") or []:
        if isinstance(row, dict) and site_host(row.get("site")) == host \
                and not is_token_like(row.get("password")) \
                and str(row.get("username") or "").lower() in ("", username.lower()):
            site = str(row.get("site"))
            break
    # never overwrite a different account saved under the same name (the
    # user's own login, when Friday creates his account on that site)
    for row in _profile().load().get("credentials") or []:
        if isinstance(row, dict) and str(row.get("site", "")).lower() == site.lower():
            who = {str(row.get("username") or "").lower(), str(row.get("email") or "").lower()} - {""}
            if who and username.lower() not in who and (not email or email.lower() not in who):
                site = f"{host} ({username or email})"
            break
    _profile().add_web_credential(site, username, password, email=email)
    return site
