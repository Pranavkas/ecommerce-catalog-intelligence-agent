"""
competitor_analyzer.py — Task 3: Competitor benchmarking via Tavily.

For each SKU:
  1. Derive a "our price" reference from the sales sheet (median price of active orders
     for the same masked SKU). If no sales data exists, we note that explicitly.
  2. Use Tavily to search for the product on competitor marketplaces.
  3. Parse search results and ask the LLM to extract structured competitor data.
  4. Return a list of competitor rows per SKU.

Price sourcing strategy (documented):
  - We join vendor Masked SKU → sales Masked SKU.
  - Vendor SKUs and sales SKUs are DIFFERENT namespaces, so a direct join will likely
    return 0 matches (as stated in the brief). In that case, we fall back to searching
    Tavily for the product at a price range derived from the brand/category.
  - We state clearly in the output when no price data was found.
"""
import re
import json
import pandas as pd
from tavily import TavilyClient
import llm_client
import config

_tavily: TavilyClient | None = None


def _get_tavily() -> TavilyClient:
    global _tavily
    if _tavily is None:
        _tavily = TavilyClient(api_key=config.TAVILY_API_KEY)
    return _tavily


def _our_price_from_sales(masked_sku: str, sales_df: pd.DataFrame) -> float | None:
    active = sales_df[sales_df["is_active"]]
    match = active[active["Masked SKU"].astype(str) == str(masked_sku)]
    if match.empty:
        return None
    return round(float(match["price"].median()), 2)


def _search_competitors(title: str, category: str) -> list[dict]:
    """Run Tavily search and return raw results."""
    query = f'{title} price site:wayfair.com OR site:amazon.com OR site:overstock.com OR site:target.com'
    try:
        results = _get_tavily().search(
            query=query,
            search_depth="basic",
            max_results=5,
            include_answer=False,
        )
        return results.get("results", [])
    except Exception as e:
        print(f"    [Competitor] Tavily error: {e}")
        return []


COMPETITOR_SYSTEM = """You are a price intelligence analyst for an e-commerce furniture company.
Given a set of web search snippets, extract competitor product data.
Return ONLY a JSON array where each element has:
  competitor_product, marketplace, competitor_price (number or null), insight (1 sentence).
If you cannot determine a price, use null.
Maximum 4 entries."""


def _parse_competitors(raw_results: list[dict], our_price: float | None,
                        title: str) -> list[dict]:
    if not raw_results:
        return []

    snippets = "\n\n".join(
        f"URL: {r.get('url','')}\nTitle: {r.get('title','')}\nSnippet: {r.get('content','')}"
        for r in raw_results
    )
    user_prompt = f"Product: {title}\nSearch results:\n{snippets}\n\nExtract competitor data as JSON array."

    try:
        raw = llm_client.chat(COMPETITOR_SYSTEM, user_prompt, max_tokens=800)
        # Strip fences
        raw = re.sub(r"```(?:json)?", "", raw).strip().strip("`")
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        competitors = json.loads(match.group()) if match else []
        # Annotate with our price and price difference
        for c in competitors:
            c["our_price"] = our_price
            c["source_url"] = next(
                (r.get("url")
                 for r in raw_results
                 if r.get("url") and
                 r.get("title", "").lower() in
                 c.get("competitor_product", "").lower()
                ),
                None
            )
            cp = c.get("competitor_price")
            if cp and our_price:
                c["price_difference"] = round(float(cp) - float(our_price), 2)
            else:
                c["price_difference"] = None
        return competitors
    except Exception as e:
        print(f"    [Competitor] Parse error: {e}")
        return []


def analyze_competitors_for_sku(row: pd.Series, content: dict,
                                  sales_df: pd.DataFrame) -> dict:
    sku = row["SKU"]
    masked = row.get("Masked SKU", sku)
    title = content.get("product_title", f"{row['Brand']} {row['Category']}")

    our_price = _our_price_from_sales(masked, sales_df)
    price_source = (
    "sales data median"
    if our_price is not None
    else "not found in sales data"
    )

    raw_results = _search_competitors(title, row.get("Category", "furniture"))
    competitors = _parse_competitors(raw_results, our_price, title)

    return {
        "sku": sku,
        "masked_sku": masked,
        "product_title": title,
        "our_price": our_price,
        "price_source": price_source,
        "competitors": competitors,
        "status": "ok" if competitors else "no competitors found",
    }


def run_competitor_analysis(vendor_df: pd.DataFrame, content_results: list[dict],
                              sales_df: pd.DataFrame) -> list[dict]:
    # Build a quick lookup: sku → content dict
    content_map = {c["sku"]: c for c in content_results}
    results = []
    total = len(vendor_df)

    for i, (_, row) in enumerate(vendor_df.iterrows(), 1):
        sku = row["SKU"]
        print(f"  [Competitor] {i}/{total} — SKU {sku}")
        content = content_map.get(sku, {})
        results.append(analyze_competitors_for_sku(row, content, sales_df))

    return results
