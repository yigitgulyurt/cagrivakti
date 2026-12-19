import requests
from flask import current_app


def send_async_notification(app, name, email, subject, message):
    with app.app_context():
        send_admin_notification(name, email, subject, message)


def send_admin_notification(name, email, subject, message):
    telegram_token = current_app.config.get('TELEGRAM_TOKEN')
    admin_id       = current_app.config.get('ADMIN_TELEGRAM_ID')
    if telegram_token and admin_id:
        try:
            text = (f"📩 *Yeni Geri Bildirim (cagrivakti.com.tr)*\n\n"
                    f"👤 *Gönderen:* {name}\n"
                    f"📧 *E-posta:* {email}\n"
                    f"📌 *Konu:* {subject.capitalize()}\n\n"
                    f"📝 *Mesaj:*\n{message}")
            requests.post(
                f"https://api.telegram.org/bot{telegram_token}/sendMessage",
                json={"chat_id": admin_id, "text": text, "parse_mode": "Markdown"},
                timeout=10,
            )
        except Exception as e:
            current_app.logger.error(f"Telegram notification error: {e}")
