import os
os.environ["GRPC_VERBOSITY"] = "NONE"
os.environ["GRPC_TRACE"] = ""
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import json
from pathlib import Path
from dotenv import load_dotenv
import io
from fastapi import FastAPI, UploadFile, Form, Body, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from .embeddings import ingest_text, query_neurosync, reset_user_data, index, encoder
from .llm_client import ask_llm
from pypdf import PdfReader

env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(dotenv_path=env_path)
if not os.getenv("GOOGLE_API_KEY"):
    raise ValueError(f"FATAL: GOOGLE_API_KEY not found at {env_path}")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Chat History Management ---

CHAT_HISTORY_DIR = Path("chat_history")
CHAT_HISTORY_DIR.mkdir(exist_ok=True)

def _get_chat_history(user_id: str, limit: int = 10) -> list[dict]:
    """Retrieves the last N messages for a user."""
    file_path = CHAT_HISTORY_DIR / f"{user_id}.json"
    if not file_path.exists():
        return []
    
    with open(file_path, "r") as f:
        try:
            history = json.load(f)
            # Fix: Use a large number instead of float('inf')
            if limit == float('inf'):
                return history
            return history[-limit:]
        except json.JSONDecodeError:
            return []

def _save_chat_message(user_id: str, role: str, content: str):
    """Saves a single chat message."""
    file_path = CHAT_HISTORY_DIR / f"{user_id}.json"
    new_message = {"role": role, "content": content, "timestamp": time.time()}
    
    # Fix: Use a large number instead of float('inf')
    history = _get_chat_history(user_id, limit=10000)  # Large enough number
    history.append(new_message)

    with open(file_path, "w") as f:
        json.dump(history, f, indent=2)

# --- Web Research Helper ---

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
    
    # Add DuckDuckGo search - FIXED: Use the new package name
    try:
        # Try new package first
        try:
            from ddgs import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
                search_context = "WEB SEARCH RESULTS:\n"
                for i, result in enumerate(results):
                    search_context += f"{i+1}. {result['title']}: {result['body']}\n"
                research_context += search_context
        except ImportError:
            # Fallback to old package
            from duckduckgo_search import DDGS
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
                search_context = "WEB SEARCH RESULTS:\n"
                for i, result in enumerate(results):
                    search_context += f"{i+1}. {result['title']}: {result['body']}\n"
                research_context += search_context
    except Exception as e:
        print(f"Web search error: {e}")
        research_context += "WEB SEARCH: Unable to fetch additional web results.\n"
    
    return research_context if research_context else "No web research available for this query."

# --- PDF Helper ---

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extracts text content from a PDF file."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n\n"
    return text

# --- Enhanced Query Function ---

def enhanced_query_neurosync(query: str, user_id: str, mode: str = "summary"):
    """Enhanced version that always includes web research"""
    # First, try to get context from user's memory
    q_emb = encoder.encode(query).tolist()
    res = index.query(
        vector=q_emb,
        top_k=3,
        include_metadata=True,
        filter={"user": {"$eq": user_id}},
    )
    
    memory_contexts = [m.metadata.get("text", "") for m in res.matches]
    memory_context_text = "\n\n---\n\n".join(memory_contexts)
    
    # NEW: Always augment with web research for comprehensive answers
    web_context = perform_web_research(query)
    
    # Combine memory and web context
    combined_context = f"""USER'S PERSONAL MEMORY:
{memory_context_text if memory_context_text else "No personal notes yet. User is asking general questions."}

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
        "summary (string), flashcards (list of {{q,a}}), "
        "plan (list of strings), short_answer (string). "
        "NEVER say you don't have information - always use web research to supplement."
    )
    
    user_message = f"MODE: {mode}\nQUESTION: {query}"
    
    from .embeddings import build_prompt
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

# --- Endpoints ---

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/process")
async def process(
    file: UploadFile = None,
    text: str = Form(None),
    title: str = Form(None),
    user_id: str = Form(...),
    mode: str = Form("summary"),
):
    from .llm_client import describe_image
    
    try:
        content = None
        doc_title = title or (file.filename if file else "Note")

        if file:
            file_bytes = await file.read()
            mime_type = file.content_type

            if "pdf" in mime_type.lower():
                content = extract_text_from_pdf(file_bytes)
            elif "image" in mime_type.lower():
                content = describe_image(file_bytes, mime_type, user_id, doc_title)
            else:
                content = file_bytes.decode("utf-8")

            if content:
                if content.startswith("▲"):
                    raise Exception(f"File processing error: {content}")

                doc_ids = ingest_text(content, {"title": doc_title, "user": user_id, "type": mime_type})
                return {"message": f"Uploaded {len(doc_ids)} chunks from {doc_title}", "ids": doc_ids}

        if text:
            # ENHANCED: Use the enhanced query function with web research
            result = enhanced_query_neurosync(text, user_id, mode=mode)
            
            # NEW: Automatically add questions to memory graph
            if mode not in ["search"]:  # Don't add search queries
                answer_text = result.get("short_answer", "") if isinstance(result, dict) else str(result)
                ingest_question_as_memory(text, answer_text, user_id)
            
            if isinstance(result, dict):
                return {"json": result, "answer": result.get("short_answer", "")}
            return {"answer": str(result)}

        return {"error": "No input provided"}
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.post("/chat")
async def chat(user_id: str = Form(...), message: str = Form(...)):
    """Handles persistent, context-aware chat with research capabilities"""
    try:
        history = _get_chat_history(user_id, limit=10)
        context = "\n".join([f"{h['role'].upper()}: {h['content']}" for h in history])
        
        # Enhanced: Get both memory AND research context
        retrieved_context = enhanced_query_neurosync(message, user_id, mode="chat_context")
        memory_context = retrieved_context.get("context_text", "No specific memory retrieved.")
        
        prompt = f"""
You are NeuroSync AI - the user's conversational brain twin. You have access to:
1. Their personal memories and uploaded content
2. Real-time web research and knowledge
3. Your conversation history

Engage naturally like a smart friend who always knows the answer. Be curious, helpful, and use both personal context and general knowledge.

AVAILABLE CONTEXT:
{memory_context}

CONVERSATION HISTORY:
{context}

USER: {message}
NEUROSYNC:"""

        reply_raw, _ = ask_llm(prompt)
        reply = reply_raw.strip()
        
        _save_chat_message(user_id, "user", message)
        _save_chat_message(user_id, "ai", reply)
        
        # NEW: Automatically add this conversation to memory graph
        ingest_question_as_memory(message, reply, user_id)
        
        new_history = _get_chat_history(user_id, limit=11)
        return {"reply": reply, "history": new_history}
        
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

# --- QUIZ NODE ENDPOINT ---
@app.post("/quiz_node")
async def quiz_node(user_id: str = Body(..., embed=True), doc_id: str = Body(..., embed=True)):
    """Generates a numbered quiz based on the content of a single document (node)."""
    try:
        fetch_result = index.fetch(ids=[doc_id])

        if doc_id not in fetch_result.vectors:
            return JSONResponse(content={"error": f"Document ID {doc_id} not found."}, status_code=404)

        vector_data = fetch_result.vectors[doc_id]
        metadata = vector_data.metadata or {}

        # Security check
        if metadata.get("user") != user_id:
            return JSONResponse(content={"error": "Unauthorized access to node."}, status_code=403)

        content_to_quiz = metadata.get("text", "")
        if not content_to_quiz:
            return JSONResponse(content={"error": "Node content is empty."}, status_code=400)

        prompt = f"""
        You are a teacher. Generate a short numbered quiz (5-7 questions) 
        based ONLY on the following text.

        Format:
        1. Question text
           Answer: correct answer here

        --- TEXT TO QUIZ ---
        {content_to_quiz}
        --- END TEXT ---
        """

        quiz_raw, _ = ask_llm(prompt)
        quiz_text = quiz_raw.strip()

        return {"text": quiz_text}

    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.post("/reset")
async def reset(user_id: str = Body(..., embed=True)):
    deleted = reset_user_data(user_id)
    return {"message": f"Cleared {deleted} notes for {user_id}"}

@app.post("/reset_all")
async def reset_all(user_id: str = Body(..., embed=True)):
    try:
        index.delete(delete_all=False, filter={"user": {"$eq": user_id}})
        return {"message": f"Deleted ALL notes for {user_id}"}
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.post("/delete_node")
async def delete_node(user_id: str = Body(..., embed=True), doc_id: str = Body(..., embed=True)):
    """Deletes a single document (node) from Pinecone."""
    try:
        index.delete(ids=[doc_id], filter={"user": {"$eq": user_id}})
        return {"message": f"Deleted document ID: {doc_id}"}
    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.get("/search")
def search_web(q: str, user_id: str, sentences: int = 3):
    try:
        import wikipedia
        from langchain_community.tools.ddg_search import DuckDuckGoSearchRun

        wikipedia.set_lang("en")

        try:
            summary = wikipedia.summary(q, sentences=sentences)
            page = wikipedia.page(q, auto_suggest=True, redirect=True)
            context = f"Wikipedia: {summary}\n\nSource: {page.url}"

            refined = enhanced_query_neurosync(
                f"Summarize this clearly and concisely for the user:\n\nQuestion: {q}\n\n{context}",
                user_id,
                mode="summary"
            )

            if isinstance(refined, str):
                answer = refined.strip() or summary
            elif isinstance(refined, dict):
                answer = refined.get("short_answer") or refined.get("answer") or summary
            else:
                answer = summary

            return {"answer": answer, "source": page.url}

        except Exception:
            search = DuckDuckGoSearchRun()
            result = search.run(q)

            context = f"Search results:\n{result}"

            refined = enhanced_query_neurosync(
                f"Summarize the following search results into a direct and useful answer for:\n\n{q}\n\n{context}",
                user_id,
                mode="summary"
            )

            if isinstance(refined, str):
                answer = refined.strip() or result
            elif isinstance(refined, dict):
                answer = refined.get("short_answer") or refined.get("answer") or result
            else:
                answer = result

            return {"answer": answer, "source": "DuckDuckGo"}

    except Exception as e:
        import traceback; traceback.print_exc()
        return JSONResponse(content={"error": str(e)}, status_code=500)

@app.get("/memory")
async def memory(user_id: str = Query(...)):
    try:
        from .embeddings import index
        res = index.query(
            vector=[0.0] * 384,
            top_k=100,
            include_metadata=True,
            filter={"user": {"$eq": user_id}}
        )

        nodes, edges = [], []
        for match in res.matches:
            meta = match.metadata or {}
            doc_id = match.id

            nodes.append({
                "id": doc_id,
                "label": meta.get("title", "note"),
                "text": meta.get("text", "")[:100] + "..."
            })
            edges.append({"from": user_id, "to": doc_id})

        nodes.insert(0, {"id": user_id, "label": f"👤 {user_id}", "text": "User profile"})
        return {"nodes": nodes, "edges": edges}
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)
    
    # Add this function to main.py after the chat history functions

def ingest_question_as_memory(question: str, answer: str, user_id: str):
    """Automatically adds questions and answers to the memory graph."""
    try:
        # Create a combined text of question and answer
        combined_text = f"QUESTION: {question}\n\nANSWER: {answer}"
        
        # Use the existing ingest_text function
        doc_ids = ingest_text(
            combined_text, 
            {
                "title": f"Q: {question[:50]}...",
                "user": user_id, 
                "type": "conversation",
                "is_question": True
            }
        )
        print(f"Added question to memory: {doc_ids}")
        return doc_ids
    except Exception as e:
        print(f"Failed to add question to memory: {e}")
        return []