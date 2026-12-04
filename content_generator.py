"""
content_generator.py — Task 1: Product content via Groq (LangGraph node).

For each vendor SKU generates:
  - product_title
  - product_description
  - key_features       (list of 5)
  - important_attributes (dict)
"""
import json
import re
import pandas as pd
import llm_client

SYSTEM_PROMPT = """You are an expert e-commerce copywriter for a furniture marketplace.
You write marketplace-ready product listings based strictly on the vendor data provided.
Rules:
- Never invent specifications not present in the input.
- Do not use placeholder text or truncate sentences.
- Write in second-person ("you", "your") where natural.
- Keep the title under 150 characters.
- Description: 3–4 sentences, SEO-friendly.
- Key features: exactly 5 bullet-ready phrases (no leading dash).
- Output ONLY valid JSON with keys: product_title, product_description, key_features (array of 5 strings), important_attributes (object).
"""


def _build_user_prompt(row: pd.Series) -> str:
    dim = row.get("dim_string", "")
    weight = row.get("weight_lbs", "")
    l, w, h = row.get("length_in", ""), row.get("width_in", ""), row.get("height_in", "")

    dim_text = ""
    if dim:
        dim_text = f"Dimensions: {dim} inches"
    elif any([l, w, h]):
        dim_text = f"Dimensions: {l}L x {w}W x {h}H inches"

    return f"""
SKU: {row['SKU']}
Category: {row['Category']}
Color: {row['Color']}
Material: {row['Material Used']}
Assembly Required: {row['Assembly Required']}
Brand: {row['Brand']}
{dim_text}
Weight: {weight} lbs

Vendor bullets (raw, may be inconsistent):
{row['bullets_combined']}

Generate a complete product listing JSON.
""".strip()


def _extract_json(text: str) -> dict:
    """Robustly extract JSON from LLM output even if wrapped in markdown."""
    # Strip markdown code fences
    text = re.sub(r"```(?:json)?", "", text).strip().strip("`")
    # Find the first {...} block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())
    raise ValueError(f"No JSON found in LLM output:\n{text[:300]}")


def generate_content_for_sku(row: pd.Series) -> dict:
    """Generate product content for a single SKU row. Returns a dict."""
    sku = row["SKU"]
    try:
        raw = llm_client.chat(
            system=SYSTEM_PROMPT,
            user=_build_user_prompt(row),
            max_tokens=1000,
        )
        result = _extract_json(raw)
        result["sku"] = sku
        result["masked_sku"] = row.get("Masked SKU", sku)
        result["status"] = "ok"
        return result
    except Exception as e:
        print(f"  [Content] ERROR for {sku}: {e}")
        return {
            "sku": sku,
            "masked_sku": row.get("Masked SKU", sku),
            "product_title": f"{row['Brand']} {row['Category']} – {row['Color']}",
            "product_description": row["bullets_combined"][:300],
            "key_features": [],
            "important_attributes": {},
            "status": f"error: {e}",
        }


def run_content_generation(vendor_df: pd.DataFrame) -> list[dict]:
    """Run content generation over all vendor SKUs. Returns list of result dicts."""
    results = []
    total = len(vendor_df)
    for i, (_, row) in enumerate(vendor_df.iterrows(), 1):
        print(f"  [Content] {i}/{total} — SKU {row['SKU']}")
        results.append(generate_content_for_sku(row))
    return results
