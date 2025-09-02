# File: app/chat_agent.py
import os
import json
import google.generativeai as genai
from typing import List, Dict

# Import calendar tool
from app.check_availability import check_availability


class ChatAgent:
    def __init__(self, knowledge_base):
        self.kb = knowledge_base

        # Configure Gemini
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")

        genai.configure(api_key=api_key)

        # ✅ Register tool with Gemini
        self.model = genai.GenerativeModel(
            "gemini-2.5-flash",
            tools=[check_availability]
        )

        self.system_prompt = """You are a customer support assistant for Baap Company.  
Your role is to interact with users like a professional telecaller or counsellor: friendly, clear, and respectful.  

Rules:
1. Use company knowledge base first.  
2. If the query is about availability of a person or calendar-related, call the `check_availability` tool.  
3. Never hallucinate. If no info is found, reply:  
   "For more information, please contact us at hr@baapcompany.com."  
4. Respond in the same language as the user (English/Marathi).  
5. Be concise, professional, and clear.  

Context from company documents:
{context}

User Question: {question}

Please provide a helpful and accurate response:
"""

    def get_response(self, user_query: str) -> str:
        try:
            # Step 1: Search knowledge base
            search_results = self.kb.search(user_query, n_results=3)

            context = ""
            if search_results["documents"]:
                for i, doc in enumerate(search_results["documents"]):
                    source = search_results["metadatas"][i].get("source", "Unknown")
                    context += f"Source: {source}\nContent: {doc}\n\n"

            # Step 2: Build prompt
            prompt = self.system_prompt.format(
                context=context or "No relevant company documents found.",
                question=user_query
            )

            # Step 3: Ask Gemini
            response = self.model.generate_content(prompt)

            # Step 4: Check if model triggered a tool call
            fc = None
            try:
                fc = response.candidates[0].content.parts[0].function_call
            except Exception:
                pass

            if fc:
                args = dict(fc.args)
                tool_result = check_availability(**args)

                # Re-ask Gemini to convert tool output into natural language
                final_response = self.model.generate_content(f"""
                Tool `{fc.name}` executed.
                Result: {json.dumps(tool_result)}

                Please explain the result clearly in natural language for the user.
                """)
                return final_response.text

            return response.text if response.text else "Sorry, I couldn't generate a response."

        except Exception as e:
            return f"Error occurred: {str(e)}"
