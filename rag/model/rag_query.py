import os
import requests
import random
import time
from dotenv import load_dotenv
import chromadb
from google import genai

# Load env
load_dotenv()
GENAI_API_KEY = os.getenv("GEMINI_API_KEY")
JINA_API_KEY = os.getenv("JINA_API_KEY")

# Init clients
chroma_client = chromadb.PersistentClient(path="./model/chroma_store")
collection = chroma_client.get_or_create_collection("articles")
genai_client = genai.Client(api_key=GENAI_API_KEY)

# Embedding helper
def get_embedding(text: str):
    API_URL = "https://api.jina.ai/v1/embeddings"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JINA_API_KEY}"
    }
    payload = {"model": "jina-embeddings-v2-base-en", "input": [text]}
    resp = requests.post(API_URL, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    return resp.json()["data"][0]["embedding"]

# RAG query
def rag_query(question: str, k: int = 5, max_retries: int = 3):
    query_emb = get_embedding(question)

    # Retrieve from Chroma
    results = collection.query(query_embeddings=[query_emb], n_results=k)
    docs, metas = results["documents"][0], results["metadatas"][0]

    # Build context
    context = "\n".join([
        f"Title: {m.get('title')}\nURL: {m.get('url')}\nContent: {d[:800]}..."
        for d, m in zip(docs, metas)
    ])

    # Gemini prompt
    prompt = f"""You are a helpful assistant. Use the passages below to answer the user question.

Passages:
{context}

Question: {question}
Answer:"""

    for attempt in range(max_retries):
        try:
            response = genai_client.models.generate_content(
                model="gemini-1.5-flash",
                contents=prompt
            )
            return response.text.strip()
        except Exception as e:
            if "503" in str(e) or "overloaded" in str(e).lower():
                wait_time = (2 ** attempt) + random.uniform(0, 1)
                print(f"Gemini overloaded (attempt {attempt+1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)
            else:
                raise e
    return "Failed to get response after retries."

if __name__ == "__main__":
    q = "What new scientific discoveries were reported recently?"
    print("Q:", q)
    print("A:", rag_query(q, k=5))
