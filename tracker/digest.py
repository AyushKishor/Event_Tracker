"""Build and send the "events in the next 4 weeks" email from tracker.xlsx."""
from __future__ import annotations

import html
import os
import smtplib
import ssl
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path

from . import workbook

H = workbook.IDX
DAYS = 56


def upcoming(rows: list[list], today: date, days: int = DAYS) -> list[list]:
    """Dated rows that start within the next `days` days or are already under way, in date order."""
    horizon = today + timedelta(days=days)
    out = []
    for r in rows:
        start = workbook._to_date(r[H["Date"]])
        if not start:
            continue
        end = workbook._to_date(r[H["End Date"]]) or start
        if start <= horizon and end >= today:
            out.append(r)
    return sorted(out, key=lambda r: (workbook._to_date(r[H["Date"]]), str(r[H["Name"]])))


def _label(r: list) -> str:
    return workbook.date_label(workbook._to_date(r[H["Date"]]), workbook._to_date(r[H["End Date"]]))


def _where(r: list) -> str:
    parts = [str(r[H["City"]] or "").strip(), str(r[H["Region"]] or "").strip()]
    parts = [p for i, p in enumerate(parts) if p and p not in parts[:i]]
    return ", ".join(parts)


NAVY, BLUE, INK, MUTED, LINE, BG = "#14284b", "#2f6fed", "#1b2437", "#667085", "#e4e7ec", "#f3f5f9"
FONT = "-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def _date_block(start: date, end: date | None) -> tuple[str, str]:
    """(small top label, big number) for the date tile: 'DEC' / '9', 'DEC' / '1\u20134', 'NOV\u2192DEC' / '30\u21924'."""
    mon = f"{start:%b}".upper()
    if not end or end == start:
        return mon, str(start.day)
    if (end.year, end.month) == (start.year, start.month):
        return mon, f"{start.day}\u2013{end.day}"
    return f"{mon}\u2192{end:%b}".upper(), f"{start.day}\u2192{end.day}"


def _badge(start: date, end: date | None, today: date) -> tuple[str, str]:
    """(text, colour) for the status tag, or ('', '')."""
    last = end or start
    if start <= today <= last:
        return "HAPPENING NOW", "#067647"
    days = (start - today).days
    if 0 < days <= 7:
        return "THIS WEEK" if days < 7 else "NEXT WEEK", "#b54708"
    return "", ""


def render(rows: list[list], today: date, days: int = DAYS) -> tuple[str, str, str]:
    """(subject, plain text, html) for the events in the window. HTML uses tables + inline CSS (Outlook-safe)."""
    end = today + timedelta(days=days)
    span = f"{today:%b} {today.day} \u2013 {end:%b} {end.day}, {end.year}"
    subject = f"Partner & channel events, next {days // 7} weeks ({span})"
    esc = html.escape
    n = len(rows)
    preheader = (f"{n} event{'s' if n != 1 else ''} to know about, starting with "
                 f"{rows[0][H['Name']]}" if rows else "Nothing new in this window")

    text = [subject.upper(), f"{n} event{'s' if n != 1 else ''}", ""]
    sections = []
    if not rows:
        text.append("No tracked events fall in this window.")
        sections.append(f'<tr><td style="padding:28px 24px;font:15px {FONT};color:{MUTED}">'
                        "No tracked events fall in this window. The next update arrives in two weeks.</td></tr>")
    month_key = None
    for r in rows:
        start = workbook._to_date(r[H["Date"]])
        stop = workbook._to_date(r[H["End Date"]])
        name, url = str(r[H["Name"]] or ""), str(r[H["URL"]] or "")
        host = str(r[H["Organiser/Host"]] or "").strip()
        comps = [c.strip() for c in str(r[H["Companies Attending"]] or "").split(",") if c.strip()]
        where = _where(r)
        key = (start.year, start.month)
        if key != month_key:
            month_key = key
            text += ["", f"== {start:%B %Y} ==", ""]
            sections.append(
                f'<tr><td style="padding:22px 24px 8px;font:700 12px {FONT};letter-spacing:1.4px;color:{BLUE};'
                f'text-transform:uppercase">{esc(f"{start:%B %Y}")}</td></tr>')
        top, big = _date_block(start, stop)
        badge, colour = _badge(start, stop, today)
        meta = " \u00b7 ".join(x for x in (where, f"Hosted by {host}" if host else "") if x)
        title = (f'<a href="{esc(url, quote=True)}" style="color:{INK};text-decoration:none">{esc(name)}</a>'
                 if url.startswith("http") else esc(name))
        chips = "".join(
            f'<span style="display:inline-block;margin:6px 6px 0 0;padding:2px 8px;border-radius:10px;background:#eef2fb;'
            f'color:{NAVY};font:600 11px {FONT}">{esc(c)}</span>' for c in comps)
        badge_html = (f'<div style="font:700 10px {FONT};letter-spacing:1px;color:{colour};padding-bottom:3px">'
                      f"{esc(badge)}</div>" if badge else "")
        sections.append(
            '<tr><td style="padding:0 16px 10px">'
            f'<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#ffffff;'
            f'border:1px solid {LINE};border-radius:10px"><tr>'
            f'<td width="76" valign="top" align="center" style="padding:14px 0 14px 14px">'
            f'<table role="presentation" width="62" cellspacing="0" cellpadding="0" style="background:{NAVY};border-radius:8px">'
            f'<tr><td align="center" style="padding:7px 2px 0;font:700 10px {FONT};letter-spacing:1px;color:#9db4e8">{esc(top)}</td></tr>'
            f'<tr><td align="center" style="padding:1px 2px 8px;font:700 {18 if len(big) > 4 else 22}px {FONT};color:#ffffff;white-space:nowrap">{esc(big)}</td></tr>'
            "</table></td>"
            f'<td valign="top" style="padding:14px 16px 14px 12px;font-family:{FONT}">{badge_html}'
            f'<div style="font:700 16px/1.3 {FONT};color:{INK}">{title}</div>'
            f'<div style="font:13px/1.5 {FONT};color:{MUTED};padding-top:3px">{esc(meta)}</div>'
            f'<div>{chips}</div></td></tr></table></td></tr>')
        text += [f"{_label(r)}  {name}" + (f"  [{badge}]" if badge else ""),
                 *( [f"    {meta}"] if meta else []), *( [f"    {url}"] if url else []), ""]

    body = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"></head>
<body style="margin:0;padding:0;background:{BG}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{esc(preheader)}</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:{BG}"><tr><td align="center" style="padding:20px 8px">
<table role="presentation" width="640" cellspacing="0" cellpadding="0" style="width:100%;max-width:640px;background:{BG}">
<tr><td style="background:{NAVY};border-radius:12px 12px 0 0;padding:28px 24px 22px">
<div style="font:700 11px {FONT};letter-spacing:1.6px;color:#9db4e8">PARTNER &amp; CHANNEL EVENTS</div>
<div style="font:700 26px/1.25 {FONT};color:#ffffff;padding-top:6px">What\u2019s coming up<br>in the next {days // 7} weeks</div>
<div style="font:14px {FONT};color:#c7d4f2;padding-top:10px">{esc(span)} &nbsp;\u00b7&nbsp; <b style="color:#ffffff">{n}</b> event{'s' if n != 1 else ''}</div>
</td></tr>
{"".join(sections)}
<tr><td style="padding:18px 24px 6px;font:12px/1.6 {FONT};color:{MUTED};border-top:1px solid {LINE}">
Covers New York, Seattle, Bay Area, Texas, India and the rest of the US, plus virtual events from Microsoft, AWS, Google,
Salesforce, ServiceNow, Oracle and the other tracked accounts, and the channel / partnership industry.<br>
Sent automatically on the 1st and 15th. Dates are taken from each event\u2019s own page; click an event to confirm details.</td></tr>
</table></td></tr></table></body></html>"""
    return subject, "\n".join(text), body


def build_message(rows: list[list], today: date, sender: str, recipients: list[str]) -> EmailMessage:
    subject, text, body = render(rows, today)
    msg = EmailMessage()
    msg["Subject"], msg["From"] = subject, sender
    msg["To"] = sender  # recipients go in Bcc so nobody sees the others' addresses
    msg["Bcc"] = ", ".join(recipients)
    msg.set_content(text)
    msg.add_alternative(body, subtype="html")
    return msg


def send(msg: EmailMessage, recipients: list[str]) -> None:
    """Send over SMTP; SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASSWORD come from the environment."""
    host, port = os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587"))
    user, password = os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"]
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=60) as s:
            s.login(user, password)
            s.send_message(msg, to_addrs=recipients)
    else:
        with smtplib.SMTP(host, port, timeout=60) as s:
            s.starttls(context=ctx)
            s.login(user, password)
            s.send_message(msg, to_addrs=recipients)


def parse_recipients(raw: str) -> list[str]:
    return [a.strip() for a in raw.replace(";", ",").replace("\n", ",").split(",") if "@" in a]


def load(path: Path) -> list[list]:
    return workbook.load_rows(path)
