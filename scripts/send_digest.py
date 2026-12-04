#!/usr/bin/env python3
"""Email the events happening in the next 8 weeks. Run twice a month by .github/workflows/digest.yml.

Env: EMAIL_TO (comma-separated recipients), EMAIL_FROM, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD.
Without --send (or with missing settings) it only writes a preview, digest_preview.html, and sends nothing.
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from tracker import digest  # noqa: E402

import yaml  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--send", action="store_true", help="actually send the email (default: preview only)")
    ap.add_argument("--today", type=date.fromisoformat, default=date.today())
    ap.add_argument("--workbook", type=Path, default=ROOT / "tracker.xlsx")
    ap.add_argument("--preview", type=Path, default=ROOT / "digest_preview.html")
    args = ap.parse_args()

    rows = digest.upcoming(digest.load(args.workbook), args.today)
    recipients = digest.parse_recipients(os.environ.get("EMAIL_TO", ""))
    sender = os.environ.get("EMAIL_FROM") or os.environ.get("SMTP_USER", "")
    msg = digest.build_message(rows, args.today, sender or "events@example.com", recipients or ["preview@example.com"])
    args.preview.write_text(msg.get_body(("html",)).get_content(), encoding="utf-8")
    print(f"{len(rows)} event(s) in the next 8 weeks; preview written to {args.preview.name}")

    if not args.send:
        print("Preview only (no --send).")
        return 0
    first = yaml.safe_load((ROOT / "config.yaml").read_text()).get("digest_start_date")
    if first and args.today < first:  # date lock: nothing is emailed before the agreed first send
        print(f"NOT sent: emails are locked until {first} (digest_start_date in config.yaml). Preview only.")
        return 0
    missing = [k for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD") if not os.environ.get(k)]
    if missing or not recipients or not sender:
        print("NOT sent. Missing: " + ", ".join(missing + ([] if recipients else ["EMAIL_TO"])
                                              + ([] if sender else ["EMAIL_FROM"])), file=sys.stderr)
        return 1
    digest.send(msg, recipients)
    print(f"Sent to {len(recipients)} recipient(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
