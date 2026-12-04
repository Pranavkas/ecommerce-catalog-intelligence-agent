"""
image_generator.py — Task 2: Lifestyle image generation via Cloudflare FLUX 2 Klein.

For each SKU:
  1. Read product attributes from the vendor dataset.
  2. Build a descriptive lifestyle prompt.
  3. Send the prompt to Cloudflare Workers AI.
  4. Save the generated PNG to output/images/<SKU>.png

Note: The current implementation uses text-to-image generation.
      Source image URLs are not passed to the image model.
      Product-specific attributes are used to guide generation.

Cost control: IMAGE_GENERATION_LIMIT in .env caps the number of SKUs processed.
"""
import os
import requests
import pandas as pd
import config

CF_URL_TEMPLATE = (
    "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
)


def _build_lifestyle_prompt(row: pd.Series) -> str:
    color    = row.get("Color", "neutral")
    material = row.get("Material Used", "quality materials")
    category = row.get("Category", "furniture")
    brand    = row.get("Brand", "")
    dim      = row.get("dim_string", "")

    dim_note = f", dimensions approximately {dim} inches" if dim else ""

    return (
        f"Professional lifestyle product photography of a {color} {category} "
        f"made from {material}{dim_note}. "
        f"Placed in a stylish, modern living space with warm natural lighting, "
        f"indoor plants, and tasteful home décor. "
        f"The furniture is the clear focal point. "
        f"Preserve the exact product category, shape, structure, "
        f"and distinctive furniture features. Do not substitute "
        f"the product with another furniture type. "
        f"High-end interior design magazine aesthetic, 4K, photo-realistic."
    )


def generate_image_for_sku(row: pd.Series, images_dir: str) -> dict:
    sku = row["SKU"]
    out_path = os.path.join(images_dir, f"{sku}.png")

    if os.path.exists(out_path):
        print(f"  [Image] {sku} — already exists, skipping.")
        return {"sku": sku, "image_path": out_path, "status": "skipped (exists)"}

    prompt = _build_lifestyle_prompt(row)
    url = CF_URL_TEMPLATE.format(
        account_id=config.CLOUDFLARE_ACCOUNT_ID,
        model=config.CLOUDFLARE_IMAGE_MODEL,
    )
    headers = {
        "Authorization": f"Bearer {config.CLOUDFLARE_API_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {"prompt": prompt}

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=90)
        resp.raise_for_status()

        ct = resp.headers.get("content-type", "")
        if ct.startswith("image"):
            # Raw PNG bytes
            with open(out_path, "wb") as f:
                f.write(resp.content)
        else:
            # JSON wrapper with base64 image (Cloudflare standard format)
            import base64
            data = resp.json()
            if not data.get("success"):
                raise ValueError(f"Cloudflare error: {data.get('errors', data)}")
            img_b64 = data["result"]["image"]
            img_bytes = base64.b64decode(img_b64)
            with open(out_path, "wb") as f:
                f.write(img_bytes)

        print(f"  [Image] {sku} — saved to {out_path}")
        return {"sku": sku, "image_path": out_path, "prompt": prompt, "status": "ok"}

    except Exception as e:
        print(f"  [Image] ERROR for {sku}: {e}")
        return {"sku": sku, "image_path": None, "prompt": prompt, "status": f"error: {e}"}


def run_image_generation(vendor_df: pd.DataFrame, images_dir: str) -> list[dict]:
    os.makedirs(images_dir, exist_ok=True)

    limit = config.IMAGE_GENERATION_LIMIT
    df_subset = vendor_df.head(limit) if limit > 0 else vendor_df
    skipped_count = len(vendor_df) - len(df_subset)

    if skipped_count:
        print(f"  [Image] IMAGE_GENERATION_LIMIT={limit}; skipping {skipped_count} SKUs.")

    results = []
    total = len(df_subset)
    for i, (_, row) in enumerate(df_subset.iterrows(), 1):
        print(f"  [Image] {i}/{total} — SKU {row['SKU']}")
        results.append(generate_image_for_sku(row, images_dir))

    # Record skipped SKUs
    if limit >0:

      for _, row in vendor_df.iloc[limit:].iterrows():
        results.append({
            "sku": row["SKU"],
            "image_path": None,
            "status": "skipped (limit)",
        })

    return results
