"""Friday's own email (Settings -> Profile -> Friday's email).

The addresses there are Friday's: he signs up to websites with them, reads
the verification emails that arrive (codes, "confirm your email" links),
and can send mail from them. Each address is stored with its password
(for Gmail/Outlook/Yahoo/iCloud an *app password*) in the encrypted vault;
the server is chosen from the address's domain.

    accounts()                         -> [address, ...]       (no passwords)
    check(address, search, unread_only, since_hours, limit)
                                       -> [{id, folder, from, to, subject, date,
                                            snippet, codes, links}]
    read(message_id)                   -> {.. , text, links}
    send(to, subject, body, from_address)

Reading never marks messages as read (BODY.PEEK). No Qt here.
"""
import email
import email.header
import email.utils
import html as _html
import imaplib
import re
import smtplib
import ssl
import time
from email.message import EmailMessage

# domain -> (imap host, imap port, smtp host, smtp port, smtp mode)
_SERVERS = {
    "gmail.com": ("imap.gmail.com", 993, "smtp.gmail.com", 465, "ssl"),
    "googlemail.com": ("imap.gmail.com", 993, "smtp.gmail.com", 465, "ssl"),
    "outlook.com": ("outlook.office365.com", 993, "smtp-mail.outlook.com", 587, "starttls"),
    "hotmail.com": ("outlook.office365.com", 993, "smtp-mail.outlook.com", 587, "starttls"),
    "live.com": ("outlook.office365.com", 993, "smtp-mail.outlook.com", 587, "starttls"),
    "msn.com": ("outlook.office365.com", 993, "smtp-mail.outlook.com", 587, "starttls"),
    "yahoo.com": ("imap.mail.yahoo.com", 993, "smtp.mail.yahoo.com", 465, "ssl"),
    "ymail.com": ("imap.mail.yahoo.com", 993, "smtp.mail.yahoo.com", 465, "ssl"),
    "icloud.com": ("imap.mail.me.com", 993, "smtp.mail.me.com", 587, "starttls"),
    "me.com": ("imap.mail.me.com", 993, "smtp.mail.me.com", 587, "starttls"),
    "mac.com": ("imap.mail.me.com", 993, "smtp.mail.me.com", 587, "starttls"),
    "aol.com": ("imap.aol.com", 993, "smtp.aol.com", 465, "ssl"),
    "zoho.com": ("imap.zoho.com", 993, "smtp.zoho.com", 465, "ssl"),
    "zohomail.com": ("imap.zoho.com", 993, "smtp.zoho.com", 465, "ssl"),
    "gmx.com": ("imap.gmx.com", 993, "mail.gmx.com", 587, "starttls"),
    "gmx.net": ("imap.gmx.net", 993, "mail.gmx.net", 587, "starttls"),
    "yandex.com": ("imap.yandex.com", 993, "smtp.yandex.com", 465, "ssl"),
    "mail.com": ("imap.mail.com", 993, "smtp.mail.com", 587, "starttls"),
    "proton.me": ("127.0.0.1", 1143, "127.0.0.1", 1025, "starttls"),     # Proton Mail Bridge
    "protonmail.com": ("127.0.0.1", 1143, "127.0.0.1", 1025, "starttls"),
}

_CODE_RE = re.compile(r"(?<![\w#/.-])(\d{4,8}|[A-Z0-9]{3,4}-[A-Z0-9]{3,4})(?![\w/.-])")
_CODE_HINT = re.compile(r"code|verif|otp|one[- ]time|confirm|pin|passcode|security|login|sign", re.I)
_LINK_HINT = re.compile(r"verif|confirm|activat|validate|magic|sign.?in|login|token|reset|welcome", re.I)

# tests swap these in
_imap_factory = None
_smtp_factory = None


class MailError(RuntimeError):
    pass


def _profile():
    import user_profile
    return user_profile


def _rows():
    return [r for r in (_profile().load().get("emails") or [])
            if isinstance(r, dict) and r.get("address")]


def accounts():
    return [r["address"] for r in _rows()]


def servers_for(address):
    domain = address.rsplit("@", 1)[-1].lower().strip()
    if domain in _SERVERS:
        return _SERVERS[domain]
    return (f"imap.{domain}", 993, f"smtp.{domain}", 465, "ssl")


def _account(address=""):
    rows = _rows()
    if not rows:
        raise MailError("Friday has no email account yet -- the user can add one in "
                        "Settings -> Profile -> Friday's email (address + app password)")
    if address:
        for r in rows:
            if r["address"].lower() == address.strip().lower():
                break
        else:
            raise MailError(f"{address} isn't one of Friday's email accounts "
                            f"({', '.join(x['address'] for x in rows)})")
    else:
        r = rows[0]
    if not r.get("password"):
        raise MailError(f"{r['address']} has no password saved in Settings -> Profile")
    return r


def _connect(row):
    host, port, *_ = servers_for(row["address"])
    if _imap_factory is not None:
        conn = _imap_factory(host, port)
    else:
        try:
            if port == 993:
                conn = imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context(), timeout=20)
            else:
                conn = imaplib.IMAP4(host, port, timeout=20)
                conn.starttls(ssl_context=ssl.create_default_context())
        except Exception as exc:  # noqa: BLE001
            raise MailError(f"couldn't reach {host} for {row['address']} ({exc})")
    try:
        conn.login(row["address"], row["password"])
    except Exception as exc:  # noqa: BLE001
        raise MailError(f"{host} refused the password for {row['address']} -- Gmail/Outlook/"
                        f"Yahoo/iCloud need an app password and IMAP turned on ({exc})")
    return conn


def _decode(value):
    if not value:
        return ""
    parts = []
    for text, charset in email.header.decode_header(value):
        if isinstance(text, bytes):
            parts.append(text.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(text)
    return " ".join("".join(parts).split())


def _html_to_text(markup):
    markup = re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>|</li>", "\n", markup)
    links = re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', markup)
    text = _html.unescape(re.sub(r"<[^>]+>", " ", markup))
    text = "\n".join(" ".join(line.split()) for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip(), [
        (_html.unescape(h), " ".join(_html.unescape(re.sub(r"<[^>]+>", " ", t)).split()))
        for h, t in links]


def _body(msg):
    plain, html_text, links = "", "", []
    parts = msg.walk() if msg.is_multipart() else [msg]
    for part in parts:
        if part.get_content_maintype() == "multipart" or part.get_filename():
            continue
        try:
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            continue
        if part.get_content_type() == "text/plain" and not plain:
            plain = text
        elif part.get_content_type() == "text/html" and not html_text:
            html_text, links = _html_to_text(text)
    text = plain.strip() or html_text
    for url in re.findall(r"https?://[^\s<>\"')\]]+", plain):
        links.append((url.rstrip(".,"), ""))
    seen, out = set(), []
    for href, label in links:
        if href.startswith(("http://", "https://")) and href not in seen:
            seen.add(href)
            out.append({"href": href, "text": label[:80]})
    return text, out


def _codes(subject, text):
    found = []
    for chunk in [subject] + re.split(r"\n+", text)[:80]:
        if not _CODE_HINT.search(chunk) and chunk is not subject:
            continue
        for m in _CODE_RE.findall(chunk):
            if re.fullmatch(r"(19|20)\d\d", m):           # a year, not a code
                continue
            if m not in found:
                found.append(m)
    # a lone code on its own line right after a "your code" line
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    for i, line in enumerate(lines[:-1]):
        if _CODE_HINT.search(line) and _CODE_RE.fullmatch(lines[i + 1]) and lines[i + 1] not in found:
            found.append(lines[i + 1])
    return found[:4]


def _folders(conn):
    out = ["INBOX"]
    try:
        typ, data = conn.list()
        for raw in data or []:
            line = raw.decode(errors="replace") if isinstance(raw, bytes) else str(raw)
            name = line.rsplit(' "/" ', 1)[-1].rsplit(' "." ', 1)[-1].strip().strip('"')
            if re.search(r"spam|junk|bulk", line, re.I) and name not in out:
                out.append(name)
    except Exception:  # noqa: BLE001
        pass
    return out


def _summary(address, folder, uid, msg):
    text, links = _body(msg)
    subject = _decode(msg.get("Subject"))
    snippet = " ".join(text.split())[:240]
    return {"id": f"{address}|{folder}|{uid}", "folder": folder,
            "from": _decode(msg.get("From")), "to": _decode(msg.get("To")),
            "subject": subject, "date": msg.get("Date", ""), "snippet": snippet,
            "codes": _codes(subject, text),
            "links": [l for l in links if _LINK_HINT.search(l["href"] + " " + l["text"])][:5],
            "_text": text, "_links": links}


def check(address="", search="", unread_only=False, since_hours=48, limit=10):
    """Newest messages first, from the inbox and spam/junk folders."""
    row = _account(address)
    conn = _connect(row)
    since = time.strftime("%d-%b-%Y", time.gmtime(time.time() - max(1, float(since_hours)) * 3600))
    found = []
    try:
        for folder in _folders(conn):
            try:
                typ, _ = conn.select(f'"{folder}"' if " " in folder else folder, readonly=True)
                if typ != "OK":
                    continue
                crit = ["SINCE", since] + (["UNSEEN"] if unread_only else [])
                typ, data = conn.uid("SEARCH", None, *crit)
                uids = (data[0] or b"").split() if data else []
            except Exception:  # noqa: BLE001
                continue
            for uid in reversed(uids[-max(limit * 3, 30):]):
                typ, data = conn.uid("FETCH", uid, "(BODY.PEEK[])")
                raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
                if not raw:
                    continue
                msg = email.message_from_bytes(raw)
                item = _summary(row["address"], folder, uid.decode(), msg)
                if search:
                    hay = " ".join((item["from"], item["subject"], item["_text"])).lower()
                    if search.lower() not in hay:
                        continue
                found.append(item)
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass

    def when(item):
        try:
            return email.utils.parsedate_to_datetime(item["date"]).timestamp()
        except Exception:  # noqa: BLE001
            return 0
    found.sort(key=when, reverse=True)
    return found[:max(1, int(limit))]


def read(message_id):
    try:
        address, folder, uid = message_id.split("|", 2)
    except ValueError:
        raise MailError("that isn't a message id from check_email")
    row = _account(address)
    conn = _connect(row)
    try:
        conn.select(f'"{folder}"' if " " in folder else folder, readonly=True)
        typ, data = conn.uid("FETCH", uid.encode(), "(BODY.PEEK[])")
        raw = next((d[1] for d in data or [] if isinstance(d, tuple)), None)
        if not raw:
            raise MailError("that message is gone")
        item = _summary(address, folder, uid, email.message_from_bytes(raw))
    finally:
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass
    item["text"] = item["_text"]
    item["all_links"] = item["_links"]
    return item


def send(to, subject, body, from_address=""):
    row = _account(from_address)
    _, _, host, port, mode = servers_for(row["address"])
    msg = EmailMessage()
    msg["From"] = row["address"]
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid()
    msg.set_content(body)
    try:
        if _smtp_factory is not None:
            server = _smtp_factory(host, port, mode)
        elif mode == "ssl":
            server = smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=20)
        else:
            server = smtplib.SMTP(host, port, timeout=20)
            server.starttls(context=ssl.create_default_context())
        with server:
            server.login(row["address"], row["password"])
            server.send_message(msg)
    except MailError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise MailError(f"sending from {row['address']} failed ({exc})")
    return row["address"]
