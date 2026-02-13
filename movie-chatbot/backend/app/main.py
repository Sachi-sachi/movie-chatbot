import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import ChatRequest, ChatResponse
from .data import load_index
from .llm import chat_ollama

app = FastAPI(title="Movie Chatbot API", version="1.0.0")

# CORS
origins = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:8080").split(",")
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

INDEX = None


@app.on_event("startup")
def _init():
    global INDEX
    INDEX = load_index()


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    global INDEX
    if INDEX is None:
        raise HTTPException(500, "Index not initialized")

    # 1) Retrieve relevant rows from CSV
    rows = INDEX.search(req.message, k=6)
    context = INDEX.format_context(rows)

    # 2) Build LLM prompt
    system = (
        "You are MovieBot. You answer ONLY using the MOVIE CONTEXT below. "
        "If the context lacks the answer, say you don't have enough data. "
        "When recommending, show 3-5 titles as bullets with (Year) and a short reason. "
        "Prefer concise answers (<= 150 words) unless user asks for more.\n\n"
        f"MOVIE CONTEXT:\n{context if context else '(no rows matched)'}"
    )
    messages = [{"role": "system", "content": system}]
    # optionally include short history
    for m in (req.history or [])[-6:]:
        messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": req.message})

    # 3) Ask local LLM (Ollama)
    try:
        answer = await chat_ollama(messages)
        if not answer:
            raise RuntimeError("Empty LLM response")
    except Exception:
        # Fallback basic answer if LLM unavailable
        if rows:
            bullets = "\n".join(
                [
                    f"- {r['Film']} ({r['Year']}) — RT {r['Rotten Tomatoes %']:.0f}%"
                    for r in rows[:5]
                ]
            )
            answer = (
                "I couldn't reach the language model. Based on your data, here are relevant films:\n"
                f"{bullets}\n"
                "Ask again to try the LLM."
            )
        else:
            answer = "I couldn't reach the language model and found no relevant rows in your dataset."

    return ChatResponse(answer=answer, sources=rows)
