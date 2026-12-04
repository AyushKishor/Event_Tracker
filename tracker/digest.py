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


def render(rows: list[list], today: date, days: int = DAYS) -> tuple[str, str, str]:
    """(subject, plain text, html) for the events in the window."""
    end = today + timedelta(days=days)
    span = f"{today:%b} {today.day} – {end:%b} {end.day}, {end.year}"
    subject = f"Partner & channel events, next {days // 7} weeks ({span})"
    esc = html.escape
    if not rows:
        msg = "No tracked events fall in this window."
        return subject, f"{subject}\n\n{msg}\n", f"<p>{esc(subject)}</p><p>{msg}</p>"

    text = [subject, f"{len(rows)} events", ""]
    cells = []
    for r in rows:
        name, url = str(r[H["Name"]] or ""), str(r[H["URL"]] or "")
        host, comps = str(r[H["Organiser/Host"]] or ""), str(r[H["Companies Attending"]] or "")
        extras = [x for x in (f"Host: {host}" if host else "", f"Companies: {comps}" if comps else "") if x]
        text += [f"{_label(r)} | {name} | {_where(r)}", *( [f"   {', '.join(extras)}"] if extras else []),
                 *( [f"   {url}"] if url else []), ""]
        link = f'<a href="{esc(url, quote=True)}" style="color:#0563c1">{esc(name)}</a>' if url.startswith("http") else esc(name)
        cells.append(
            "<tr>"
            f'<td style="padding:6px 10px;white-space:nowrap;vertical-align:top">{esc(_label(r))}</td>'
            f'<td style="padding:6px 10px;vertical-align:top"><b>{link}</b>'
            f'<div style="color:#555;font-size:12px">{esc(", ".join(extras))}</div></td>'
            f'<td style="padding:6px 10px;vertical-align:top">{esc(_where(r))}</td></tr>')
    body = (
        '<div style="font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#222">'
        f"<p><b>{esc(subject)}</b><br>{len(rows)} events</p>"
        '<table cellspacing="0" style="border-collapse:collapse;border:1px solid #ddd">'
        '<tr style="background:#1f3864;color:#fff"><th align="left" style="padding:6px 10px">Date</th>'
        '<th align="left" style="padding:6px 10px">Event</th><th align="left" style="padding:6px 10px">Where</th></tr>'
        + "".join(c.replace("<tr>", f'<tr style="background:{"#f4f6fb" if i % 2 else "#ffffff"}">', 1)
                  for i, c in enumerate(cells))
        + "</table>"
        '<p style="color:#888;font-size:12px">Sent automatically twice a month from the Event Tracker.</p></div>')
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
