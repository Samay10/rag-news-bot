import os
import time
import random
import requests
import json
import redis
import chromadb
import hashlib
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai

# Load env
load_dotenv()
GENAI_API_KEY = os.getenv("GEMINI_API_KEY")
JINA_API_KEY = os.getenv("JINA_API_KEY")

# Init Chroma + Gemini
chroma_client = chromadb.PersistentClient(path="./model/chroma_store")
collection = chroma_client.get_or_create_collection("articles")
genai_client = genai.Client(api_key=GENAI_API_KEY)

# Connect to Redis
redis_client = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
CHAT_TTL = 3600  # 1 hour TTL
CACHE_TTL = 7200  # 2 hour TTL for RAG responses

# FastAPI app
app = FastAPI(title="RAG Service", version="1.0")

# Request schema
class QueryRequest(BaseModel):
    session_id: str
    question: str
    k: int = 5

# Redis helpers for chat history
def save_message(session_id: str, msg: dict):
    key = f"chat:{session_id}"
    redis_client.rpush(key, json.dumps(msg))
    redis_client.expire(key, CHAT_TTL)

def get_history(session_id: str):
    key = f"chat:{session_id}"
    msgs = redis_client.lrange(key, 0, -1)
    return [json.loads(m) for m in msgs]

def clear_history(session_id: str):
    redis_client.delete(f"chat:{session_id}")

# Redis helpers for RAG caching
def get_cache_key(question: str, k: int) -> str:
    """Generate cache key for RAG responses"""
    combined = f"{question}:{k}"
    return f"rag_cache:{hashlib.md5(combined.encode()).hexdigest()}"

def get_cached_response(question: str, k: int):
    """Get cached RAG response"""
    cache_key = get_cache_key(question, k)
    cached = redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    return None

def cache_response(question: str, k: int, response: dict):
    """Cache RAG response"""
    cache_key = get_cache_key(question, k)
    redis_client.setex(cache_key, CACHE_TTL, json.dumps(response))

# Helper: Jina embeddings
def get_embedding(text: str):
    # Cache embeddings too
    embedding_key = f"embedding:{hashlib.md5(text.encode()).hexdigest()}"
    cached_embedding = redis_client.get(embedding_key)
    
    if cached_embedding:
        return json.loads(cached_embedding)
    
    API_URL = "https://api.jina.ai/v1/embeddings"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JINA_API_KEY}"
    }
    payload = {"model": "jina-embeddings-v2-base-en", "input": [text]}
    resp = requests.post(API_URL, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    embedding = resp.json()["data"][0]["embedding"]
    
    # Cache embedding for 24 hours
    redis_client.setex(embedding_key, 86400, json.dumps(embedding))
    return embedding

# Core RAG function
def rag_query(question: str, k: int = 5, max_retries: int = 3):
    # Check cache first
    cached_response = get_cached_response(question, k)
    if cached_response:
        print(f"Cache hit for question: {question[:50]}...")
        return cached_response
    
    print(f"Cache miss for question: {question[:50]}...")
    
    try:
        query_emb = get_embedding(question)
        results = collection.query(query_embeddings=[query_emb], n_results=k)
        docs, metas = results["documents"][0], results["metadatas"][0]

        context = "\n".join([
            f"Title: {m.get('title', 'N/A')}\nURL: {m.get('url', 'N/A')}\nContent: {d[:800]}..."
            for d, m in zip(docs, metas)
        ])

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
                
                result = {
                    "answer": response.text.strip(),
                    "sources": metas,
                    "cached": False
                }
                
                # Cache the response
                cache_response(question, k, result)
                return result
                
            except Exception as e:
                if "503" in str(e) or "overloaded" in str(e).lower():
                    wait_time = (2 ** attempt) + random.uniform(0, 1)
                    print(f"Gemini overloaded (attempt {attempt+1}/{max_retries}). Retrying in {wait_time:.1f}s...")
                    time.sleep(wait_time)
                else:
                    raise e
                    
        result = {
            "answer": "Failed to get response after retries.", 
            "sources": metas,
            "cached": False
        }
        return result
        
    except Exception as e:
        print(f"Error in rag_query: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# API endpoints
@app.post("/query")
def query_rag(req: QueryRequest):
    try:
        # Save user question
        user_msg = {
            "user": "me", 
            "text": req.question,
            "timestamp": time.time()
        }
        save_message(req.session_id, user_msg)

        # Get RAG answer
        result = rag_query(req.question, req.k)

        # Save bot answer
        bot_msg = {
            "user": "bot", 
            "text": result["answer"],
            "timestamp": time.time()
        }
        save_message(req.session_id, bot_msg)
        
        return {
            "answer": result["answer"],
            "sources": result["sources"],
            "cached": result.get("cached", False),
            "session_id": req.session_id
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history/{session_id}")
def get_chat_history(session_id: str):
    try:
        return {
            "session_id": session_id,
            "messages": get_history(session_id)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/clear/{session_id}")
def clear_chat_history(session_id: str):
    try:
        clear_history(session_id)
        return {"status": "success", "message": f"Chat history cleared for session {session_id}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health_check():
    try:
        # Test Redis connection
        redis_client.ping()
        return {
            "status": "healthy",
            "redis": "connected",
            "services": ["RAG", "Redis", "ChromaDB"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")

@app.get("/cache/stats")
def cache_stats():
    try:
        info = redis_client.info()
        return {
            "redis_info": {
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
                "total_commands_processed": info.get("total_commands_processed")
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)