"""
Email Service: Asynchronous, non-blocking SMTP email and resume PDF dispatcher.
Executes synchronous smtplib operations inside worker threads via asyncio.to_thread,
preventing event loop freezes and maintaining audio streaming continuity.
"""

import asyncio
import os
import re
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Dict, Any

from config import SENDER_EMAIL, SENDER_PASSWORD, RESUME_PATH

_EMAIL_RE = re.compile(r"^[^@\s\r\n]+@[^@\s\r\n]+\.[^@\s\r\n]+$")


def _clean_header_value(value: str, max_len: int) -> str:
    return (value or "").replace("\r", " ").replace("\n", " ").strip()[:max_len]


def _sync_send_contact_email(user_email: str, user_message: str, email_subject: str) -> Dict[str, Any]:
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return {"success": False, "message": "SMTP credentials not configured on server"}

    clean_email = _clean_header_value(user_email, 254)
    clean_subject = _clean_header_value(email_subject or "Portfolio Inquiry", 100) or "Portfolio Inquiry"
    clean_message = (user_message or "").strip()

    if not _EMAIL_RE.match(clean_email):
        return {"success": False, "message": "Please provide a valid email address."}
    if len(clean_message) < 3 or len(clean_message) > 2000:
        return {"success": False, "message": "Message must be between 3 and 2000 characters."}

    msg = MIMEMultipart()
    msg['From'] = SENDER_EMAIL
    msg['Reply-To'] = clean_email
    msg['To'] = SENDER_EMAIL
    msg['Subject'] = f"[Portfolio Contact] {clean_subject}"

    body = f"From: {clean_email}\nSubject: {clean_subject}\n\n{clean_message}"
    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP('smtp.gmail.com', 587, timeout=15) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        return {"success": True, "message": "Email sent successfully"}
    except Exception as exc:
        print(f"[EMAIL_ERR] Failed sending contact email: {exc}")
        return {"success": False, "message": "Unable to send email right now. Please try again later."}


def _sync_send_resume(user_email: str) -> Dict[str, Any]:
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return {"success": False, "message": "SMTP credentials not configured on server"}

    clean_email = _clean_header_value(user_email, 254)
    if not _EMAIL_RE.match(clean_email):
        return {"success": False, "message": "Please provide a valid email address."}

    if not RESUME_PATH.exists():
        return {"success": False, "message": "Resume PDF file not found on server"}

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = clean_email
    msg["Subject"] = "Pradeep Selladurai - Resume"

    body = (
        "Hello,\n\n"
        "Thank you for reaching out via my AI Digital Twin. "
        "Please find attached my resume for your review.\n\n"
        "Best regards,\n"
        "Pradeep Selladurai"
    )
    msg.attach(MIMEText(body, "plain"))

    try:
        with open(RESUME_PATH, "rb") as f:
            attachment = MIMEApplication(f.read(), _subtype="pdf")
        attachment.add_header("Content-Disposition", "attachment", filename=RESUME_PATH.name)
        msg.attach(attachment)

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
        return {"success": True, "message": f"Resume dispatched successfully to {clean_email}"}
    except Exception as exc:
        print(f"[RESUME_ERR] Failed sending resume to {clean_email}: {exc}")
        return {"success": False, "message": "Unable to dispatch resume right now. Please try again later."}


async def send_contact_email_async(user_email: str, user_message: str, email_subject: str) -> Dict[str, Any]:
    return await asyncio.to_thread(_sync_send_contact_email, user_email, user_message, email_subject)


async def send_resume_async(user_email: str) -> Dict[str, Any]:
    return await asyncio.to_thread(_sync_send_resume, user_email)
