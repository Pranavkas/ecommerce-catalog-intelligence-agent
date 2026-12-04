"""
llm_client.py — Groq API with Ollama fallback.

Call order:
  1. Groq (fast, cloud)
  2. Ollama (local fallback if Groq fails)
"""
import time
import requests
from groq import Groq
import config

_groq_client = None


def _get_groq():
    global _groq_client
    if _groq_client is None:
        _groq_client = Groq(api_key=config.GROQ_API_KEY)
    return _groq_client


def _call_groq(system, user, max_tokens=1200):
    client = _get_groq()
    response = client.chat.completions.create(
        model=config.GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        max_tokens=max_tokens,
        temperature=0.4,
    )
    text = response.choices[0].message.content
    if not text or not text.strip():
        raise ValueError("Groq returned empty response")
    return text.strip()


def _call_ollama(system, user, max_tokens=1200):
    payload = {
        "model": config.OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "stream": False,
        "options": {"num_predict": max_tokens},
    }
    resp = requests.post(
        f"{config.OLLAMA_BASE_URL}/api/chat",
        json=payload,
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"].strip()


def chat(system, user, max_tokens=1200, retries=3):
    """Primary entry point. Tries Groq first, falls back to Ollama."""
    last_error = None

    # ── Groq ──────────────────────────────────────────────────────
    for attempt in range(retries):
        try:
            return _call_groq(system, user, max_tokens)
        except Exception as e:
            last_error = e
            err_str = str(e).lower()
            if "rate" in err_str or "429" in err_str:
                wait = 2 ** attempt + 5
                print(f"  [LLM] Groq rate-limit, waiting {wait}s...")
                time.sleep(wait)
            else:
                print(f"  [LLM] Groq error: {str(e)[:80]}. Trying Ollama...")
                break

    # ── Ollama fallback ───────────────────────────────────────────
    try:
        print("  [LLM] Using Ollama fallback...")
        return _call_ollama(system, user, max_tokens)
    except Exception as e:
        raise RuntimeError(
            f"Groq failed ({last_error}). Ollama also failed: {e}"
        )
