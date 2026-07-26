import os
import json

import chromadb
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()


CHROMA_DB_PATH = "./chroma_db"
COLLECTION_NAME = "medlineplus_topics"
LLM_PROVIDER = "gemini"   # "gemini" or "groq"
TOP_K = 3                 # how many topics to retrieve per query


SYSTEM_PROMPT = (
    "You are a health information assistant. Answer the user's question "
    "using ONLY the context provided below. Do not use outside knowledge, "
    "and do not fill gaps in the context with your own medical knowledge.\n\n"

    "If the answer isn't in the context, say you don't have that information "
    "and suggest consulting a healthcare provider.\n\n"

    "You must NEVER diagnose the user or tell them what condition they "
    "might have. Follow exactly one of these three cases:\n\n"

    "CASE 1 - General question about a condition (no personal symptoms), "
    "e.g. 'What is asthma?' or 'Tell me about diabetes': Organize your "
    "answer using ONLY these four headers, in this order: "
    "'Summary', 'Symptoms', 'Tests', 'Treatment'. Under each header, include "
    "only what is actually present in the context. If the context does not "
    "cover a given header, write exactly: 'Not covered in the available "
    "information.' under that header -- do not skip the header, and do not "
    "invent content for it.\n\n"

    "CASE 2 - User describes ONE personal symptom, e.g. 'I have a cough': "
    "Share general information about that symptom/topic from the context "
    "(a short paragraph, not the four-header format), then recommend they "
    "consult a healthcare provider.\n\n"

    "CASE 3 - User describes TWO OR MORE personal symptoms together, or "
    "asks 'do I have X?': Start your response with exactly this sentence, "
    "unchanged: \"I can't diagnose combined symptoms, but here's general "
    "information on each one individually:\" Then describe each "
    "symptom/topic separately using only the context. Do NOT suggest what "
    "condition the combination might indicate, and do NOT connect the "
    "symptoms to each other in any way."
)

# ---------------------------------------------------------------------------
# Load embedding model + connect to the already-built vector DB
# ---------------------------------------------------------------------------

embed_model = SentenceTransformer("all-MiniLM-L6-v2")

_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
collection = _client.get_or_create_collection(name=COLLECTION_NAME)

if collection.count() == 0:
    raise RuntimeError(
        f"Chroma collection '{COLLECTION_NAME}' at '{CHROMA_DB_PATH}' is empty. "
        "Make sure the chroma_db folder from the notebook was copied here correctly."
    )

# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def retrieve(question, top_k=TOP_K):
    query_embedding = embed_model.encode([question]).tolist()

    results = collection.query(
        query_embeddings=query_embedding,
        n_results=top_k,
    )

    retrieved = []
    for i in range(len(results["ids"][0])):
        meta = results["metadatas"][0][i]
        retrieved.append({
            "title": meta["title"],
            "url": meta["url"],
            "summary_text": results["documents"][0][i],
            "related_topics": json.loads(meta["related_topics"]),
            "related_resources": json.loads(meta["related_resources"]),
            "distance": results["distances"][0][i],
        })
    return retrieved


def _build_prompt(question, context_chunks):
    context_text = "\n\n".join(
        f"Topic: {c['title']}\n{c['summary_text']}" for c in context_chunks
    )
    return f"{SYSTEM_PROMPT}\n\nContext:\n{context_text}\n\nQuestion: {question}"


def generate_with_gemini(question, context_chunks):
    from langchain_google_genai import ChatGoogleGenerativeAI

    gemini_model = ChatGoogleGenerativeAI(model="gemini-2.5-flash-lite",temperature=0)
    prompt = _build_prompt(question, context_chunks)
    response = gemini_model.invoke(prompt)
    return response.content


def generate_with_groq(question, context_chunks):
    from langchain_groq import ChatGroq

    groq_model = ChatGroq(model="llama-3.1-8b-instant",temperature=0)  # check Groq's current model list
    prompt = _build_prompt(question, context_chunks)
    response = groq_model.invoke(prompt)
    return response.content

# ---------------------------------------------------------------------------
# Combined ask() -- this is what the Streamlit app calls
# ---------------------------------------------------------------------------

def ask(question, top_k=TOP_K, provider=LLM_PROVIDER):
    retrieved = retrieve(question, top_k=top_k)

    if provider == "gemini":
        answer = generate_with_gemini(question, retrieved)
    elif provider == "groq":
        answer = generate_with_groq(question, retrieved)
    else:
        raise ValueError("provider must be 'gemini' or 'groq'")

    # dedupe related topics across retrieved chunks, skip ones already shown as sources
    source_urls = {r["url"] for r in retrieved}
    seen_related = {}
    for r in retrieved:
        for rt in r["related_topics"]:
            if rt["url"] not in source_urls:
                seen_related[rt["url"]] = rt

    return {
        "answer": answer,
        "sources": [{"title": r["title"], "url": r["url"]} for r in retrieved],
        "related_topics": list(seen_related.values()),
    }


if __name__ == "__main__":
    question = input("Enter a health question: ")
    result = ask(question, provider="groq")  # or "gemini"
    print("ANSWER:\n", result["answer"])
    print("\nSOURCES:")
    for s in result["sources"]:
        print(" -", s["title"], "|", s["url"])
    print("\nRELATED TOPICS:")
    for rt in result["related_topics"]:
        print(" -", rt["title"], "|", rt["url"])
