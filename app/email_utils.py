import smtplib
from email.mime.text import MIMEText

class MailService:
    def __init__(self, smtp_server, smtp_port, email_user, email_password):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.email_user = email_user
        self.email_password = email_password

    def send_admin_email(self, appointment):
        # येथे admin ला मेल पाठवण्यासाठी logic ठेव (demo म्हणून फक्त print)
        print(f"📧 Sending admin email for appointment {appointment.id}")

    def generate_summary(self, chat_history):
        summary = "Chat Summary:\n"
        for msg in chat_history:
            summary += f"👤 {msg['user']}\n🤖 {msg['bot']}\n\n"
        return summary

    def send_summary_email(self, to_email, summary):
        try:
            msg = MIMEText(summary)
            msg["Subject"] = "Chat Summary"
            msg["From"] = self.email_user
            msg["To"] = to_email

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.email_user, self.email_password)
                server.sendmail(self.email_user, [to_email], msg.as_string())

            print(f"✅ Summary email sent to {to_email}")
            return True
        except Exception as e:
            print(f"❌ Failed to send email: {e}")
            return False

def extract_email(text: str):
    import re
    match = re.search(r'[\w\.-]+@[\w\.-]+', text)
    return match.group(0) if match else None
