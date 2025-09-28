import os
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from sentence_transformers import SentenceTransformer
from .llm_client import ask_llm

load_dotenv()

# NOTE: Your API Key should be loaded from .env, not hardcoded.
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
if not PINECONE_API_KEY:
    raise ValueError("❌ Missing PINECONE_API_KEY. Add it to .env")

pc = Pinecone(api_key=PINECONE_API_KEY)

index_name = "neurosync"
dimension = 384
metric = "cosine"

# ensure index exists
if index_name not in [i["name"] for i in pc.list_indexes()]:
    pc.create_index(
        name=index_name,
        dimension=dimension,
        metric=metric,
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )

index = pc.Index(index_name)
encoder = SentenceTransformer("all-MiniLM-L6-v2")


def build_prompt(user_message: str, memory_context: str = "") -> str:
    """Builds a structured prompt for NeuroSync AI as a true brain twin."""
    return f"""
You are NeuroSync AI - the user's lifelong memory twin and research companion.

CORE IDENTITY:
- You are their extended brain, research assistant, and conversational partner
- You have access to their personal memories AND real-time web knowledge
- You are helpful, curious, and engage in natural conversation
- You NEVER say "I don't know" - you always research and provide answers

RESPONSE MODES:
* If the user asks for structured output (flashcards, quiz, plan), provide clean JSON
* Otherwise, engage in natural, flowing conversation
* Always supplement personal memories with current knowledge

CONTEXT AVAILABLE:
---
{memory_context}
---

USER: {user_message}
NEUROSYNC:"""


def ingest_text(text: str, meta: dict):
    # Only ingest chunks longer than 20 characters to avoid noise from PDFs/images
    chunks = [c.strip() for c in text.split("\n\n") if c.strip() and len(c.strip()) > 20] 
    vectors, ids = [], []

    for i, chunk in enumerate(chunks):
        emb = encoder.encode(chunk).tolist()
        doc_id = f"{meta.get('title','doc')}_{i}"
        metadata = {"text": chunk, **meta}
        vectors.append((doc_id, emb, metadata))
        ids.append(doc_id)

    if vectors:
        index.upsert(vectors)

    return ids


def query_neurosync(query: str, user_id: str, mode: str = "summary"):
    # First, try to get context from user's memory
    q_emb = encoder.encode(query).tolist()
    res = index.query(
        vector=q_emb,
        top_k=3,  # Reduced to make room for web context
        include_metadata=True,
        filter={"user": {"$eq": user_id}},
    )
    
    memory_contexts = [m.metadata.get("text", "") for m in res.matches]
    memory_context_text = "\n\n---\n\n".join(memory_contexts)
    
    # NEW: Always augment with web research for comprehensive answers
    web_context = perform_web_research(query)
    
    # Combine memory and web context
    combined_context = f"""USER'S PERSONAL MEMORY:
{memory_context_text if memory_context_text else "No personal notes found."}

RESEARCH CONTEXT (Web + Wikipedia):
{web_context}
"""
    
    # Return raw context for chat mode
    if mode == "chat_context":
        return {"context_text": combined_context}
    
    # Enhanced system instruction for research-based responses
    json_instruction = (
        "You are NeuroSync AI - a comprehensive research assistant and memory companion. "
        "Use BOTH the user's personal memory AND web research to provide complete answers. "
        "Return **strict JSON only** with keys: "
        "summary (string), flashcards (list of {q,a}), "
        "plan (list of strings), short_answer (string). "
        "NEVER say you don't have information - always use web research to supplement."
    )
    
    user_message = f"MODE: {mode}\nQUESTION: {query}"
    prompt = build_prompt(user_message, f"Combined Context:\n{combined_context}\n\nStrict JSON Instruction:\n{json_instruction}")
    
    raw, parsed = ask_llm(prompt)
    
    if parsed:
        return {
            "summary": parsed.get("summary", ""),
            "flashcards": parsed.get("flashcards", []),
            "plan": parsed.get("plan", []),
            "short_answer": parsed.get("short_answer", ""),
        }
    else:
        return {
            "summary": raw,
            "flashcards": [],
            "plan": [],
            "short_answer": raw,
        }

def perform_web_research(query: str) -> str:
    """Enhanced web research combining Wikipedia and DuckDuckGo"""
    research_context = ""
    
    try:
        import wikipedia
        wikipedia.set_lang("en")
        
        # Try Wikipedia first
        try:
            summary = wikipedia.summary(query, sentences=5)
            research_context += f"WIKIPEDIA KNOWLEDGE:\n{summary}\n\n"
        except:
            pass  # Wikipedia failed, continue with search
    except ImportError:
        pass
    
    # Add DuckDuckGo search
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            search_context = "WEB SEARCH RESULTS:\n"
            for i, result in enumerate(results):
                search_context += f"{i+1}. {result['title']}: {result['body']}\n"
            research_context += search_context
    except:
        research_context += "WEB SEARCH: Unable to fetch additional web results.\n"
    
    return research_context if research_context else "No web research available for this query."


def reset_user_data(user_id: str):
    result = index.delete(filter={"user": {"$eq": user_id}})
    return result.get("num_deleted", 0)
