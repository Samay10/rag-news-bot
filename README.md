# 📰 RAG News Bot

## 📌 Project Overview
The **RAG News Bot** is an intelligent chatbot that can chat normally like an assistant but switches to **Retrieval-Augmented Generation (RAG)** when a user asks for news-related queries. It combines embeddings, vector search, and the **Google Gemini API** to provide contextual answers with relevant sources.

It also supports:
- Session-based chat history (stored in Redis)  
- Caching of RAG responses for performance  
- Frontend in React with a simple chat UI  
- Backend in FastAPI/Node.js (Express) handling embeddings, RAG, and Gemini calls  

---

## ⚙️ Tech Stack & Justification

### 🔹 Core AI Components
- **Embeddings**: [Jina AI Embeddings](https://jina.ai/)  
  - Chosen for their free tier, strong performance, and compatibility with RAG pipelines.  
- **Vector DB**: [ChromaDB](https://www.trychroma.com/)  
  - Lightweight, local persistent vector database.  
  - Used to store and query article/document embeddings efficiently.  
- **LLM API**: Google Gemini (via `google-genai`)  
  - Provides free trial credits and excellent quality answers.  
  - Handles natural conversation when query is not news-related.  

### 🔹 Infrastructure & Storage
- **Backend**:  
  - **FastAPI (Python)** → RAG logic, embeddings, session caching, Gemini queries.  
  - **Express (Node.js)** → WebSocket + REST layer for frontend communication.  
- **Redis**:  
  - Stores chat history per session.  
  - Used for caching RAG results + embeddings for faster responses.  
- **Database (optional)**: MySQL/Postgres  
  - Could be used for long-term logging or user-specific data.  

### 🔹 Frontend
- **React (Vite)** + **SCSS**  
  - Clean, modern chat interface.  
  - Calls backend APIs for query and chat history.  

---

## 🛠️ Setup Instructions

### 1. Clone Repositories
Two repos are maintained:
- Backend → `rag-news-bot-backend`  
- Frontend → `rag-news-bot-frontend`  

```bash
git clone https://github.com/Samay10/rag-news-bot-backend.git
git clone https://github.com/Samay10/rag-news-bot-frontend.git
```

### 2. Backend Setup
Install dependencies
pip install -r requirements.txt   # Python dependencies
npm install                       # Node.js server (for chat socket layer)

## Configure environment
- Create .env in backend root:
-- GEMINI_API_KEY=your_google_gemini_api_key
-- JINA_API_KEY=your_jina_api_key
-- REDIS_HOST=localhost
-- REDIS_PORT=6379

- Start Redis
- redis-server

- Start backend
```bash
uvicorn model.rag:app --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
```bash
cd rag-news-bot-frontend
npm install
npm run dev
```


## Frontend runs on:
👉 http://localhost:5173

## API Endpoints
1. Ask Question
POST /query

Request:
```bash
{
  "session_id": "session1",
  "question": "latest climate change phenomenon",
  "k": 5
}
```

Response:

```bash
{
  "answer": "Recent reports highlight accelerated Arctic ice melt due to record heatwaves...",
  "sources": [
    { "title": "Nature Report", "url": "https://nature.com/..." }
  ],
  "cached": false,
  "session_id": "session1"
}
```

2. Chat History
GET /history/{session_id}

3. Clear Session
DELETE /clear/{session_id}

4. Health Check
- GET /health

### End-to-End Flow
- User Query → Sent from React frontend to backend API.
- Intent Detection → If query is news-related → go through RAG. Otherwise → normal Gemini response.
- Embedding → User question converted into embedding via Jina AI.
- Vector Search → ChromaDB returns top-k related articles.
- LLM Answer → Gemini generates final answer using retrieved context.
- Caching → Result stored in Redis for faster reuse.
- Session History → All chat messages logged in Redis per session.
- Frontend Display → Answer + sources displayed in chat UI.

## Deliverables  

- **Tech Stack List** (above)  
- **GitHub Repositories** (frontend + backend)  
- **Demo Video** (to be recorded showing: starting frontend, sending queries, viewing history, clearing session)  

### 🔍 Code Walkthrough  

- **Embeddings**: Generated via Jina API, stored in ChromaDB  
- **RAG Flow**: Cache-first → embeddings → vector search → Gemini  
- **Redis**: Caches embeddings + RAG responses + session history  
- **Frontend**: Calls API, renders messages, supports history clearing  
- **Design decisions**: Lightweight local stack (Chroma + Redis) for fast prototyping, fallback to Gemini normal mode when no RAG needed  

**Live Deployment** (optional: Render, Vercel, or Railway)  

---

## Future Improvements  

- Add multi-user auth + persistent DB for user-specific histories  
- Use LangChain or LlamaIndex for modular RAG pipelines  
- Improve intent detection with lightweight classifier instead of keyword match  
- Support streaming responses from Gemini for better UX  
