import json
import requests
import os
from dotenv import load_dotenv

# Load your saved articles
with open("articles.json", "r", encoding="utf-8") as f:
    articles = json.load(f)

load_dotenv()

API_URL = "https://api.jina.ai/v1/embeddings"
API_KEY = os.getenv("JINA_API_KEY")

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {API_KEY}"
}

texts = [a["text"] for a in articles]

payload = {
    "model": "jina-embeddings-v2-base-en",
    "input": texts
}

response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
response.raise_for_status()

data = response.json()

embeddings = [item["embedding"] for item in data["data"]]

# attach embeddings
for art, emb in zip(articles, embeddings):
    art["embedding"] = emb

with open("articles_with_embeddings.json", "w", encoding="utf-8") as f:
    json.dump(articles, f, ensure_ascii=False, indent=2)

print(f"Embedded {len(embeddings)} articles.")
