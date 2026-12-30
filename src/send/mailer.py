
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.utils import formataddr
from src.config import Config

logger = logging.getLogger(__name__)
cfg = Config()

def send_mail(html_body: str, subject: str, images=None):
    """images : { content-id : octets PNG }, référencées dans le HTML par src=\"cid:<id>\"."""
    if not cfg.MAIL_SMTP_HOST or not cfg.MAIL_SMTP_USER or not cfg.MAIL_SMTP_PASSWORD:
        raise ValueError("❌ SMTP configuration incomplete: MAIL_SMTP_HOST, MAIL_SMTP_USER, or MAIL_SMTP_PASSWORD missing")
    
    if not cfg.NEWS_RECIPIENT:
        raise ValueError("❌ NEWS_RECIPIENT email address not configured")
    
    if not html_body or not subject:
        raise ValueError("❌ Email body and subject cannot be empty")
    
    try:
        recipients = [email.strip() for email in cfg.NEWS_RECIPIENT.split(",") if email.strip()]
        
        # « related » quand le mail embarque des images (cid:…), sinon « alternative »
        msg = MIMEMultipart("related" if images else "alternative")
        msg["Subject"] = subject
        msg["From"] = formataddr(("NBA Daily", cfg.MAIL_SMTP_USER))  # le nom en gras dans la notification
        msg["To"] = ", ".join(recipients)  # Affiche tous les destinataires dans l'en-tête

        if images:
            alt = MIMEMultipart("alternative")
            alt.attach(MIMEText(html_body, "html"))
            msg.attach(alt)
            for cid, data in images.items():
                part = MIMEImage(data, "png")
                part.add_header("Content-ID", f"<{cid}>")
                part.add_header("Content-Disposition", "inline", filename=f"{cid}.png")
                msg.attach(part)
        else:
            msg.attach(MIMEText(html_body, "html"))

        logger.info(f"Connecting to SMTP server {cfg.MAIL_SMTP_HOST}:{cfg.MAIL_SMTP_PORT}")
        s = smtplib.SMTP(cfg.MAIL_SMTP_HOST, cfg.MAIL_SMTP_PORT)
        
        s.starttls()
        
        s.login(cfg.MAIL_SMTP_USER, cfg.MAIL_SMTP_PASSWORD)
        
        s.sendmail(cfg.MAIL_SMTP_USER, recipients, msg.as_string())
        
        s.quit()
        
        logger.info(f"✅ Email successfully sent to {', '.join(recipients)}")
        
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"❌ SMTP Authentication failed: {e}")
        raise
    except smtplib.SMTPException as e:
        logger.error(f"❌ SMTP Error: {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Failed to send email: {e}")
        raise
