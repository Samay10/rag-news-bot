import json
import chromadb

# load articles with embeddings
with open("articles_with_embeddings.json", "r", encoding="utf-8") as f:
    articles = json.load(f)

dim = len(articles[0]["embedding"])

client = chromadb.Client()
collection = client.create_collection(
    name="news_articles",
    metadata={"hnsw:space": "cosine"},      # similarity metric
    embedding_function=None                 # since we already provide embeddings
)

for i, art in enumerate(articles):
    collection.add(
        ids=[str(i)],
        embeddings=[art["embedding"]],
        documents=[art["text"]],
        metadatas=[{"title": art["title"], "url": art.get("url", "")}]
    )

print(f"Stored {len(articles)} articles in ChromaDB!")

query_emb = articles[0]["embedding"]

results = collection.query(
    query_embeddings=[query_emb], 
    n_results=3
)
print(results)