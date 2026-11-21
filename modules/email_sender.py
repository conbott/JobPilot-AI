import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from typing import Optional, Tuple


def clean_app_password(password: str) -> str:
    """Removes spaces from a 16-character Google App Password."""
    return "".join(password.split())


def test_gmail_connection(sender_email: str, app_password: str) -> Tuple[bool, str]:
    """
    Tests credentials against Gmail SMTP server without sending an email.
    """
    if not sender_email or not app_password:
        return False, "Sender email and App Password must not be empty."

    cleaned_pw = clean_app_password(app_password)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
            server.login(sender_email.strip(), cleaned_pw)
        return True, "Gmail connection successful! Ready to send."
    except smtplib.SMTPAuthenticationError:
        return False, "Authentication failed. Check your Gmail address and 16-letter App Password."
    except Exception as e:
        return False, f"Connection failed: {str(e)}"


def send_job_application(
    sender_email: str,
    app_password: str,
    recipient_email: str,
    subject: str,
    body_text: str,
    resume_bytes: Optional[bytes] = None,
    resume_filename: Optional[str] = None
) -> Tuple[bool, str]:
    """
    Sends the job application email with optional resume attachment via Gmail SMTP.
    """
    if not sender_email or not app_password:
        return False, "Missing sender email or Google App Password."
    if not recipient_email or "@" not in recipient_email:
        return False, f"Invalid recipient email: '{recipient_email}'."

    cleaned_pw = clean_app_password(app_password)

    try:
        msg = MIMEMultipart()
        msg["From"] = sender_email.strip()
        msg["To"] = recipient_email.strip()
        msg["Subject"] = subject.strip()

        # Add cover letter body
        msg.attach(MIMEText(body_text, "plain", "utf-8"))

        # Attach resume if provided
        if resume_bytes and resume_filename:
            part = MIMEApplication(resume_bytes, Name=resume_filename)
            part["Content-Disposition"] = f'attachment; filename="{resume_filename}"'
            msg.attach(part)

        # Connect and send
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
            server.login(sender_email.strip(), cleaned_pw)
            server.send_message(msg)

        return True, f"Application successfully sent to {recipient_email}!"

    except smtplib.SMTPAuthenticationError:
        return False, "Gmail authentication failed. Please verify your App Password."
    except Exception as e:
        return False, f"Failed to send email: {str(e)}"
