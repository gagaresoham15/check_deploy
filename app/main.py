from fastapi import FastAPI
from pydantic import BaseModel
from app.kb_loader import KnowledgeBase
from app.chat_agent import ChatAgent
from app.mailer import MailService
from app.voice_service import speak_text   # ⬅️ Import voice support
import re
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI(title="Company Policy Assistant")

# Load knowledge base and chatbot
kb = KnowledgeBase()
kb.load_pdfs("data/pdfs/")
chat_agent = ChatAgent(kb)

chat_history: list[dict] = []


class Query(BaseModel):
    question: str
    voice: bool = False   # ⬅️ New optional parameter


def extract_email(text: str):
    """Extract email address from query if present"""
    match = re.search(r'[\w\.-]+@[\w\.-]+', text)
    return match.group(0) if match else None


@app.post("/ask")
def ask_question(query: Query):
    """User asks a question and bot replies"""
    response = chat_agent.get_response(query.question)
    chat_history.append({"user": query.question, "bot": response})
    print(f"Q: {query.question}\nA: {response}\n")  # Console log

    # 🔊 If voice flag is True → speak response
    if query.voice:
        speak_text(response)

    # If query contains email → send summary
    email = extract_email(query.question)
    if email:
        mailer = MailService(
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            email_user=os.getenv("EMAIL_USER"),
            email_password=os.getenv("EMAIL_PASSWORD"),
        )
        summary = mailer.generate_summary(chat_history)
        success = mailer.send_summary_email(email, summary)

        if success:
            print(f"\n📩 Chat summary sent to {email}\n")
            return {"answer": f"✅ Chat summary has been sent to {email} successfully."}
        else:
            print(f"\n❌ Failed to send summary to {email}\n")
            return {"answer": f"❌ Failed to send summary to {email}. Please try again."}

    # Default case → normal chat response
    return {"answer": response}


@app.get("/summary")
def get_summary():
    """Return chat summary"""
    mailer = MailService(
        smtp_server="smtp.gmail.com",
        smtp_port=587,
        email_user=os.getenv("EMAIL_USER"),
        email_password=os.getenv("EMAIL_PASSWORD"),
    )
    summary = mailer.generate_summary(chat_history)
    print("\n=== Chat Summary ===\n")
    print(summary)
    return {"summary": summary}
