import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send_email(to: str, subject: str, body: str, gmail_address: str, gmail_app_password: str) -> bool:
    try:
        msg = MIMEMultipart()
        msg["From"] = gmail_address
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(gmail_address, gmail_app_password)
            smtp.sendmail(gmail_address, to, msg.as_string())

        print(f"[email_sender] Email sent to {to}")
        return True

    except smtplib.SMTPAuthenticationError:
        print("[email_sender] Authentication failed — check Gmail credentials")
        return False

    except smtplib.SMTPException as e:
        print(f"[email_sender] SMTP error: {e}")
        return False

    except Exception as e:
        print(f"[email_sender] Unexpected error: {e}")
        return False