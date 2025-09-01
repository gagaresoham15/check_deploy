import os
import PyPDF2
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
import uuid

class KnowledgeBase:
    def __init__(self, vector_db_path="data/vectors"):
        self.vector_db_path = vector_db_path
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Initialize ChromaDB
        self.client = chromadb.PersistentClient(path=vector_db_path)
        
        try:
            self.collection = self.client.get_collection("company_docs")
        except:
            self.collection = self.client.create_collection(
                name="company_docs",
                metadata={"hnsw:space": "cosine"}
            )
    
    def extract_text_from_pdf(self, pdf_path):
        """Extract text from PDF file"""
        text = ""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
        except Exception as e:
            print(f"Error reading {pdf_path}: {e}")
        return text
    
    def chunk_text(self, text, chunk_size=500, overlap=50):
        """Divide text into smaller chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk = " ".join(words[i:i + chunk_size])
            if chunk.strip():
                chunks.append(chunk.strip())
        
        return chunks
    
    def load_pdfs(self, pdf_directory):
        """Load all PDFs from directory and store in vector DB"""
        if not os.path.exists(pdf_directory):
            print(f"Directory {pdf_directory} does not exist")
            return
        
        pdf_files = [f for f in os.listdir(pdf_directory) if f.endswith('.pdf')]
        
        if not pdf_files:
            print("No PDF files found")
            return
        
        all_chunks = []
        all_metadata = []
        all_ids = []
        
        for pdf_file in pdf_files:
            pdf_path = os.path.join(pdf_directory, pdf_file)
            print(f"Processing: {pdf_file}")
            
            # Extract text
            text = self.extract_text_from_pdf(pdf_path)
            
            if text.strip():
                # Create chunks
                chunks = self.chunk_text(text)
                
                for i, chunk in enumerate(chunks):
                    all_chunks.append(chunk)
                    all_metadata.append({
                        "source": pdf_file,
                        "chunk_id": i,
                        "total_chunks": len(chunks)
                    })
                    all_ids.append(f"{pdf_file}_{i}_{uuid.uuid4().hex[:8]}")
        
        if all_chunks:
            # Generate embeddings and store
            embeddings = self.embedding_model.encode(all_chunks).tolist()
            
            self.collection.add(
                documents=all_chunks,
                embeddings=embeddings,
                metadatas=all_metadata,
                ids=all_ids
            )
            
            print(f"Successfully loaded {len(all_chunks)} chunks from {len(pdf_files)} PDFs")
    
    def search(self, query, n_results=3):
        """Search for relevant chunks"""
        query_embedding = self.embedding_model.encode([query]).tolist()
        
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results
        )
        
        return {
            'documents': results['documents'][0] if results['documents'] else [],
            'metadatas': results['metadatas'][0] if results['metadatas'] else [],
            'distances': results['distances'][0] if results['distances'] else []
        }
