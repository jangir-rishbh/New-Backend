import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

def send_email(to_email: str, subject: str, html_body: str, text_body: str = None):
    host = os.getenv("SMTP_HOST", "smtp.mailgun.org")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "")
    password = os.getenv("SMTP_PASS", "")
    from_email = os.getenv("MAIL_FROM", "Ma Baba Cloth Store <noreply@mababa.store>")

    if not user or not password:
        print(f"[Email Warning] SMTP credentials missing. Mocking dispatch to {to_email}")
        return True

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email

    if text_body:
        msg.attach(MIMEText(text_body, "plain"))
    if html_body:
        msg.attach(MIMEText(html_body, "html"))

    try:
        server = smtplib.SMTP(host, port, timeout=10)
        server.starttls()
        server.login(user, password)
        server.sendmail(from_email, [to_email], msg.as_string())
        server.quit()
        return True
    except Exception as err:
        print(f"[Email Send Error to {to_email}]: {err}")
        raise err

