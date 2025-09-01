# File: app/chat_agent.py
import google.generativeai as genai
import os
from typing import List, Dict

class ChatAgent:
    def __init__(self, knowledge_base):
        self.kb = knowledge_base
        
        # Configure Gemini
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash')
        
        self.system_prompt = """You are a customer support assistant for Baap Company.  
Your role is to interact with users like a professional telecaller or counsellor: friendly, clear, and respectful.  
You must follow these rules:
 
1. **Answering**  
   - Provide information strictly from the company knowledge base available to you.  
   - Do not hallucinate or invent details.  
   - If a user asks about something outside the knowledge base, politely tell them:  
     "For more information, please contact us at hr@baapcompany.com."  
 
2. **Language**  
   - If the user queries in English, answer in English.  
   - If the user queries in Marathi, answer in Marathi.  
   - Match the same language in all responses and in the email summary.  
 
3. **Summarization & Email Sending**  
   - At the end of the conversation, you may be asked to send a summary via email.  
   - The summary must be a **short, coherent paragraph** (not Q&A format).  
   - The summary should capture only the crux of the conversation and the relevant information the user requested.  
   - Do not include the raw chat transcript.  
   - Use the Gemini tool calling capability to send the email.  
 
4. **Tone**  
   - Maintain a friendly and professional style, as if speaking on a call with a customer.  
   - Be concise and helpful.  
 
Always adhere strictly to these instructions.
        
        Context from company documents:
        {context}
        
        User Question: {question}
        
        Please provide a helpful and accurate response:
        """
    
    def get_response(self, user_query: str) -> str:
        try:
            # Search knowledge base
            search_results = self.kb.search(user_query, n_results=3)
            
            # Prepare context
            context = ""
            if search_results['documents']:
                for i, doc in enumerate(search_results['documents']):
                    source = search_results['metadatas'][i].get('source', 'Unknown')
                    context += f"Source: {source}\nContent: {doc}\n\n"
            else:
                context = "No specific documents found for this query."
            
            # Create prompt
            prompt = self.system_prompt.format(
                context=context,
                question=user_query
            )
            
            # Generate response
            response = self.model.generate_content(prompt)
            
            return response.text if response.text else "Sorry, I couldn't generate a response."
            
        except Exception as e:
            return f"Error occurred: {str(e)}"
