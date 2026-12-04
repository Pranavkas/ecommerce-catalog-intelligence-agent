"""
config.py — Centralised configuration loader.
Reads .env and exposes typed settings used across the pipeline.

LLM: Groq API (primary) → Ollama (fallback)
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Groq (Primary LLM) ───────────────────────────────────────────────────────
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL:   str = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# ── Ollama (Fallback LLM) ────────────────────────────────────────────────────
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL:    str = os.getenv("OLLAMA_MODEL", "llama3.1:latest")

# ── Cloudflare FLUX (Image Generation) ────────────────────────────────────────
CLOUDFLARE_ACCOUNT_ID:  str = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
CLOUDFLARE_API_TOKEN:   str = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
CLOUDFLARE_IMAGE_MODEL: str = os.getenv("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell")

# ── Tavily (Competitor Research) ──────────────────────────────────────────────
TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "").strip()

# ── Pipeline behaviour ────────────────────────────────────────────────────────
_img_limit = os.getenv("IMAGE_GENERATION_LIMIT", "5")
IMAGE_GENERATION_LIMIT: int = int(_img_limit) if _img_limit.strip() else 0

OUTPUT_DIR:  str = os.getenv("OUTPUT_DIR", "output")
IMAGES_DIR:  str = os.path.join(OUTPUT_DIR, "images")
