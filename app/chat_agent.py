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
        
        self.system_prompt = """
        तुम्ही एक company assistant आहात. तुमचे काम company policies आणि procedures बद्दल माहिती देणे.
        
        Instructions:
        1. जेव्हा user प्रश्न विचारतो, relevant context वापरून उत्तर द्या
        2. उत्तर स्पष्ट आणि helpful असावे
        3. जर तुम्हाला माहिती नसेल तर "मला हे specific information available नाही" असे सांगा
        4. Marathi आणi English दोन्ही भाषांमध्ये respond करू शकता
        5. Professional tone maintain करा
        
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
