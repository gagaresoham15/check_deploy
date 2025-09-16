# File: app/chat_agent.py
import os
import json
import google.generativeai as genai
from typing import List, Dict, Any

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
            if search_results and "documents" in search_results:
                docs = search_results["documents"]
                metas = search_results.get("metadatas", [{}] * len(docs))

                # docs is usually List[List[str]]
                for i, doc_list in enumerate(docs):
                    for j, doc in enumerate(doc_list):
                        source = metas[i][j].get("source", "Unknown") if isinstance(metas[i], list) else metas[i].get("source", "Unknown")
                        context += f"Source: {source}\nContent: {doc}\n\n"

            # Step 2: Build prompt
            prompt = self.system_prompt.format(
                context=context or "No relevant company documents found.",
                question=user_query
            )

            # Step 3: Ask Gemini
            response = self.model.generate_content(prompt)

            # Step 4: Try extracting tool call
            fc = None
            try:
                parts = response.candidates[0].content.parts
                for part in parts:
                    if hasattr(part, "function_call") and part.function_call:
                        fc = part.function_call
                        break
            except Exception:
                pass

            if fc:
                # ✅ Extract tool args safely
                args = {k: v for k, v in dict(fc.args).items()}
                tool_result = check_availability(**args)

                # Re-ask Gemini to explain result
                final_response = self.model.generate_content(f"""
                Tool `{fc.name}` executed.
                Result: {json.dumps(tool_result)}

                Please explain the result clearly in natural language for the user.
                """)
                return getattr(final_response, "text", "I executed the tool, but couldn’t explain the result.")

            # Normal response
            return getattr(response, "text", None) or "Sorry, I couldn't generate a response."

        except Exception as e:
            return f"Error occurred: {str(e)}"
