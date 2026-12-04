# E-Commerce Catalog & Pricing Intelligence Agent

## Problem Statement

E-commerce merchandising teams often receive raw, inconsistent vendor spreadsheets alongside high-volume order logs across disconnected SKU systems. Manually writing SEO-ready product copy, producing lifestyle imagery, benchmarking competitor prices across marketplaces, and extracting sales insights for hundreds of SKUs is slow, error-prone, and expensive.

This project implements an automated **LangGraph-orchestrated AI pipeline** that ingests raw vendor catalog data and historical sales logs from Excel and automatically produces:

1. **E-commerce product content** (SEO title, description, 5 key features, structured attributes)
2. **Lifestyle product images** (Cloudflare FLUX `flux-1-schnell`)
3. **Competitor price benchmarking** (Tavily web search + LLM extraction)
4. **Sales performance analytics & executive insights** (Pandas + formatted multi-sheet Excel report)

---

## Tech Stack

| Requirement | Technology | Execution |
|---|---|---|
| Product content | Groq API | Cloud API |
| LLM fallback | Ollama | Local |
| Workflow | LangGraph | Local |
| Image generation | Cloudflare FLUX (`flux-1-schnell`) | Cloud API |
| Competitor research | Tavily | Cloud API |
| Sales analytics | Pandas | Local |
| Reporting | OpenPyXL | Local |

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API keys

```bash
cp .env.example .env
# Edit .env and fill in your API keys
```

Required keys in `.env`:

| Key | Where to get it |
|---|---|
| `GROQ_API_KEY` | [Groq Console](https://console.groq.com) |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare dashboard → Workers & Pages |
| `CLOUDFLARE_API_TOKEN` | Cloudflare dashboard → API Tokens (Workers AI permission) |
| `TAVILY_API_KEY` | [Tavily](https://app.tavily.com) |

### 3. (Optional) Start Ollama for LLM fallback

```bash
ollama pull llama3.1
ollama serve
```

If the Groq API is unavailable or fails after the configured retries, the pipeline can fall back to Ollama locally.

---

## Run

```bash
python agent.py --input test_data.xlsx
```

One command runs the entire pipeline.

---

## Output

```text
output/
  catalog_intelligence_report.xlsx
  images/
    BM349936.png
    BM349937.png
    ...
```

### Report sheets

| Sheet | Contents |
|---|---|
| Content | Product title, description, 5 key features, important attributes per SKU |
| Competitor Analysis | Competitor product, marketplace, price, price difference, insight per SKU |
| Sales Summary | KPIs, monthly trend, vendor performance, 5 business insights |
| Top SKUs | Top 10 SKUs by revenue |
| Low SKUs | SKUs with ≤1 unit sold (non-movers) |
| Image Log | Generation status and file path per SKU |

### Generated Images

Lifestyle images are saved in `output/images/` using the corresponding product SKU as the filename.

- Product attributes are used to construct lifestyle image prompts.
- Existing image files are skipped to avoid unnecessary regeneration.
- `IMAGE_GENERATION_LIMIT` controls how many SKUs are processed.
- A positive value limits image generation to that number of products.
- Set it to `0` to process all SKUs.

---

## Data Assumptions & Cleaning Decisions

### Vendor Sheet

- **Bullet columns (Bullet 1–20)** are merged into a single `bullets_combined` field; blank, `None`, and whitespace-only values are dropped.
- **Zero values** in dimension columns are treated as "not applicable" (the sheet uses 0 as a null sentinel).
- The first dimension set with any non-zero value is used for product dimensions.

### Sales Sheet

- **Included statuses**: `Processed`, `OJ Shipping` — confirmed sales.
- **Excluded statuses**: `Cancelled`, `Pending` — reversed or unconfirmed; excluded from revenue and unit totals.
- **Carrier Not Mapped** orders are included — carrier label is operational metadata and does not indicate a bad sale. They are flagged separately in business insights.
- **Revenue metric**: `amount` column (pre-calculated line total). `price` is used for per-unit references.
- Monthly trends are calculated using available order dates. September 2025 contains data only through September 1 and should not be interpreted as a complete month's performance.

### SKU Namespace

- Vendor sheet SKUs and sales sheet Masked SKUs are **different namespaces** (as stated in the brief).
- A direct join may return no matches.
- For competitor pricing, the pipeline attempts to match the SKU against sales data.
- If no matching sales price is available, the output reports that the price was not found rather than estimating one.

### Competitor Research

- Tavily is used to search for competing furniture products across online marketplaces.
- The LLM extracts competitor product names, marketplaces, available prices, and insights from search results.
- Competitor prices are included when supported by the retrieved search information.
- Source URLs are retained where a matching search result is found.
- If competitor information cannot be extracted, the product is reported as having no competitors found.

### Image Generation

- Cloudflare FLUX (`flux-1-schnell`) is used for text-to-image generation.
- The current implementation uses product attributes such as color, material, category, and dimensions to construct lifestyle prompts.
- Source image URLs are not passed to the image generation model.
- Generated images are intended to represent the product in a realistic lifestyle setting.
- Generated images may not reproduce every original product detail exactly.
- `IMAGE_GENERATION_LIMIT` in `.env` controls the number of SKUs processed to manage API costs.

---

## Agent Flow

```text
test_data.xlsx
      |
      v
[1] Load & Clean Data
      |
      v
[2] Generate Content (Groq → Ollama fallback)
      |
      v
[3] Generate Lifestyle Images (Cloudflare FLUX)
      |
      v
[4] Competitor Analysis (Tavily + LLM)
      |
      v
[5] Sales Analysis (Pandas)
      |
      v
[6] Build Report (OpenPyXL)
      |
      v
output/catalog_intelligence_report.xlsx + output/images/
```
