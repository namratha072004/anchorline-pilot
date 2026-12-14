"""Outbound email. The ONLY recipient this module will ever send to is REPORT_TO (squad_1@...)."""
from __future__ import annotations
import smtplib
import time
from email.message import EmailMessage
from .config import env, REPORT_TO
from .db import q


class MailError(RuntimeError):
    pass


def send_mail(subject, body, to=REPORT_TO, retries=3):
    if to.lower() != REPORT_TO.lower():
        raise MailError("refusing to send to any address except the report recipient")
    user, pw = env("GMAIL_ADDRESS"), env("GMAIL_APP_PASSWORD")
    if not user or not pw:
        raise MailError("GMAIL_ADDRESS / GMAIL_APP_PASSWORD not set")
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, REPORT_TO, subject
    msg.set_content(body)
    last = None
    for i in range(retries):
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
                s.login(user, pw)
                s.send_message(msg)
            return True
        except Exception as e:
            last = e
            time.sleep(3 * (i + 1))
    raise MailError(f"send failed after {retries} tries: {type(last).__name__}: {str(last)[:150]}")


def send_alert(conn, text):
    try:
        send_mail("[Anchorline ALERT] " + text[:80], text)
    except MailError:
        pass
