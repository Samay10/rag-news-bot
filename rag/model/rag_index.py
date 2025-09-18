import os
import json
import requests
from dotenv import load_dotenv
from tqdm import tqdm
import chromadb

# Load env
load_dotenv()
JINA_API_KEY = os.getenv("JINA_API_KEY")

# Init Chroma
chroma_client = chromadb.PersistentClient(path="./model/chroma_store")
collection = chroma_client.get_or_create_collection("articles")

# Chunk helper
def chunk_text(text, chunk_size=500):
    words = text.split()
    for i in range(0, len(words), chunk_size):
        yield " ".join(words[i:i + chunk_size])

# Jina embeddings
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

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # rag/
    json_path = os.path.join(BASE_DIR, "articles", "articles_with_embeddings.json")

    print("Loading JSON from:", json_path)
    with open(json_path, "r", encoding="utf-8") as f:
        articles = json.load(f)

    # Clear old collection
    existing_data = collection.get()
    all_ids = existing_data["ids"]
    if all_ids:
        collection.delete(ids=all_ids)

    # Index
    for i, art in enumerate(tqdm(articles)):
        text_chunks = list(chunk_text(art["text"]))
        for j, chunk in enumerate(text_chunks):
            emb = get_embedding(chunk)
            collection.add(
                ids=[f"{i}_{j}"],
                embeddings=[emb],
                documents=[chunk],
                metadatas=[{"title": art["title"], "url": art.get("url", "")}]
            )

    print(f"Indexed {collection.count()} chunks into Chroma.")
