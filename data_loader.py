"""
data_loader.py — Reads and cleans test_data.xlsx.

Vendor sheet  → 25 SKU rows with bullets collapsed + dimensions parsed.
Sales sheet   → ~10,700 order lines, filtered and typed.

Cleaning strategy (documented for README):
  - Vendor bullets: columns Bullet 1–20 merged; blanks / None / whitespace dropped.
  - Dimension zeros: 0 values in ship/product dim columns are treated as "not applicable".
  - Sales filtering: Cancelled and Pending orders are EXCLUDED from revenue/unit totals.
    OJ Shipping and Processed statuses are included.
  - Carrier normalisation: 'Carrier Not Mapped' kept as-is; we do not drop those lines.
  - Amount field used for revenue (pre-calculated line total); price used as unit price.
"""
import re
import pandas as pd

BULLET_COLS = [f"Bullet {i}" for i in range(1, 21)]

SHIP_DIM_PREFIXES = ["Ship Weight", "Ship Length", "Ship Width", "Ship Height"]
PROD_DIM_PREFIXES = ["Weight", "Length", "Width", "Height"]


def _collapse_bullets(row: pd.Series) -> str:
    """Merge non-empty bullet cells into a single semicolon-separated string."""
    bullets = []
    for col in BULLET_COLS:
        val = row.get(col)
        if val and str(val).strip():
            clean = str(val).strip().rstrip(".")
            if clean:
                bullets.append(clean)
    return "; ".join(bullets)


def _parse_dimensions(row: pd.Series) -> dict:
    """
    Extract the first non-zero product dimension set.
    Returns dict with keys: weight, length, width, height, dim_string.
    """
    for suffix in ["1", "2", "3", "4", "5", "6", "7", "8"]:
        try:
            w = float(row.get(f"Weight{suffix}") or 0)
            l = float(row.get(f"Length{suffix}") or 0)
            wi = float(row.get(f"Width{suffix}") or 0)
            h = float(row.get(f"Height{suffix}") or 0)
            if any(v > 0 for v in [w, l, wi, h]):
                dim_str = row.get(f"Dim{suffix}", "") or f"{l}x{wi}x{h}"
                return {"weight_lbs": w, "length_in": l, "width_in": wi,
                        "height_in": h, "dim_string": str(dim_str).strip()}
        except (TypeError, ValueError):
            continue
    return {"weight_lbs": 0, "length_in": 0, "width_in": 0, "height_in": 0, "dim_string": ""}


def load_vendor_data(path: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="vendor data", dtype=str)
    df.columns = df.columns.str.strip()

    # Collapse bullets
    df["bullets_combined"] = df.apply(_collapse_bullets, axis=1)

    # Parse first valid dimension set
    dim_df = df.apply(_parse_dimensions, axis=1, result_type="expand")
    df = pd.concat([df, dim_df], axis=1)

    # Keep only the columns we actually use downstream
    keep = ["SKU", "Masked SKU", "Vendor1 Name", "Brand", "Category",
            "Color", "Material Used", "Assembly Required",
            "bullets_combined", "Image URL 1",
            "weight_lbs", "length_in", "width_in", "height_in", "dim_string"]
    df = df[keep].copy()
    df.fillna("", inplace=True)

    # Drop completely empty SKU rows
    df = df[df["SKU"].str.strip() != ""].reset_index(drop=True)
    return df


ACTIVE_STATUSES = {"Processed", "OJ Shipping"}


def load_sales_data(path: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="sales data")
    df.columns = df.columns.str.strip()

    # Type coercions
    df["orderDate"] = pd.to_datetime(df["orderDate"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0).astype(int)
    df["price"] = pd.to_numeric(df["price"], errors="coerce").fillna(0.0)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)

    # Normalise carrier
    df["shippingCarrier"] = df["shippingCarrier"].fillna("Unknown").str.strip()

    # Separate active vs cancelled for reference but keep full frame
    df["is_active"] = df["orderStatus"].isin(ACTIVE_STATUSES)

    return df
