import os
import smtplib
import ssl
from email.message import EmailMessage


def send_email(recipient, subject, body):
    host = os.getenv('HIGH_SMTP_HOST', '127.0.0.1')
    port = int(os.getenv('HIGH_SMTP_PORT', '1025'))
    security = os.getenv('HIGH_SMTP_SECURITY', 'none')
    username = os.getenv('HIGH_SMTP_USER')
    if security not in ('none', 'starttls', 'ssl') or (security == 'none' and host not in ('127.0.0.1', 'localhost')):
        raise smtplib.SMTPException('Configuração de segurança do SMTP inválida.')

    message = EmailMessage()
    message['From'] = os.getenv('HIGH_SMTP_FROM', 'HIGH Academia <boasvindas@high-academia.test>')
    message['To'] = recipient
    message['Subject'] = subject
    message.set_content(body)

    context = ssl.create_default_context()
    connection = (smtplib.SMTP_SSL(host, port, timeout=6, context=context) if security == 'ssl'
                  else smtplib.SMTP(host, port, timeout=6))
    with connection as smtp:
        if security == 'starttls':
            smtp.starttls(context=context)
        if username:
            smtp.login(username, os.environ['HIGH_SMTP_PASSWORD'])
        smtp.send_message(message)
