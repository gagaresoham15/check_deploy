from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv
import os

# Load environment variables first
load_dotenv()

from app.kb_loader import KnowledgeBase
from app.chat_agent import ChatAgent
from app.mailer import MailService

# Initialize FastAPI app
app = FastAPI(title="Company Policy Assistant")

# Load knowledge base and chatbot
kb = KnowledgeBase()
kb.load_pdfs("data/pdfs/")
chat_agent = ChatAgent(kb)

chat_history = []


class Query(BaseModel):
    question: str


@app.post("/ask")
def ask_question(query: Query):
    """User asks a question and bot replies"""
    response = chat_agent.get_response(query.question)
    chat_history.append({"user": query.question, "bot": response})

    # Print to PowerShell console
    print(f"\nQ: {query.question}\nA: {response}\n")

    return {"answer": response}


@app.get("/summary")
def get_summary():
    """Return chat summary"""
    sender = os.getenv("MAIL_SENDER", "dummy@gmail.com")
    password = os.getenv("MAIL_PASSWORD", "dummy")

    mailer = MailService("smtp.gmail.com", 587, sender, password)
    summary = mailer.generate_summary(chat_history)

    print("\n=== Chat Summary ===\n")
    print(summary)

    return {"summary": summary}
