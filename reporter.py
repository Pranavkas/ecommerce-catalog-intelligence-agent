"""
reporter.py — Assembles all outputs into a formatted Excel workbook.

Output: output/catalog_intelligence_report.xlsx
  Sheet 1: Content          — one row per SKU, all generated content fields
  Sheet 2: Competitor       — one row per competitor per SKU
  Sheet 3: Sales Summary    — KPIs, monthly trend, vendor performance
  Sheet 4: Top SKUs         — top 10 SKUs by revenue
  Sheet 5: Low SKUs         — SKUs with ≤1 unit sold
  Sheet 6: Image Log        — image generation status per SKU
  Sheet 7: Insights         — business insights narrative
"""
import os
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


HEADER_FILL  = PatternFill("solid", fgColor="1F3864")
HEADER_FONT  = Font(color="FFFFFF", bold=True)
ACCENT_FILL  = PatternFill("solid", fgColor="D6E4F0")


def _style_header(ws):
    for cell in ws[1]:
        cell.fill   = HEADER_FILL
        cell.font   = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[1].height = 28


def _autofit(ws, max_width=60):
    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, max_width)


def _write_df(wb, sheet_name: str, df: pd.DataFrame):
    if sheet_name in wb.sheetnames:
        del wb[sheet_name]
    ws = wb.create_sheet(sheet_name)
    # Write header
    for col_i, col_name in enumerate(df.columns, 1):
        ws.cell(row=1, column=col_i, value=col_name)
    # Write data
    for row_i, row in enumerate(df.itertuples(index=False), 2):
        for col_i, val in enumerate(row, 1):
            ws.cell(row=row_i, column=col_i, value=val)
    _style_header(ws)
    _autofit(ws)
    return ws


def build_report(
    content_results: list[dict],
    competitor_results: list[dict],
    sales_analysis: dict,
    image_results: list[dict],
    output_dir: str,
) -> str:
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, "catalog_intelligence_report.xlsx")

    # ── Sheet 1: Content ──────────────────────────────────────────────────────
    content_rows = []
    for c in content_results:
        attrs = c.get("important_attributes", {})
        if isinstance(attrs, dict):
            attrs_str = "; ".join(f"{k}: {v}" for k, v in attrs.items())
        else:
            attrs_str = str(attrs)
        content_rows.append({
            "SKU": c.get("sku", ""),
            "Masked SKU": c.get("masked_sku", ""),
            "Product Title": c.get("product_title", ""),
            "Product Description": c.get("product_description", ""),
            "Key Feature 1": (c.get("key_features") or [""])[0] if c.get("key_features") else "",
            "Key Feature 2": (c.get("key_features") or ["", ""])[1] if len(c.get("key_features") or []) > 1 else "",
            "Key Feature 3": (c.get("key_features") or ["", "", ""])[2] if len(c.get("key_features") or []) > 2 else "",
            "Key Feature 4": (c.get("key_features") or [""] * 4)[3] if len(c.get("key_features") or []) > 3 else "",
            "Key Feature 5": (c.get("key_features") or [""] * 5)[4] if len(c.get("key_features") or []) > 4 else "",
            "Important Attributes": attrs_str,
            "Generation Status": c.get("status", ""),
        })
    content_df = pd.DataFrame(content_rows)

    # ── Sheet 2: Competitors ──────────────────────────────────────────────────
    comp_rows = []
    for cr in competitor_results:
        for comp in cr.get("competitors", []):
            comp_rows.append({
                "SKU": cr["sku"],
                "Product Title": cr["product_title"],
                "Our Price ($)": cr.get("our_price") or "N/A",
                "Price Source": cr.get("price_source", ""),
                "Competitor Product": comp.get("competitor_product", ""),
                "Marketplace": comp.get("marketplace", ""),
                "Competitor Price ($)": comp.get("competitor_price", "N/A"),
                "Price Difference ($)": comp.get("price_difference", "N/A"),
                "Insight": comp.get("insight", ""),
            })
    comp_df = pd.DataFrame(comp_rows) if comp_rows else pd.DataFrame(
        columns=["SKU", "Product Title", "Our Price ($)", "Price Source",
                 "Competitor Product", "Marketplace", "Competitor Price ($)",
                 "Price Difference ($)", "Insight"])

    # ── Sheet 3: Sales Summary ────────────────────────────────────────────────
    summary_rows = [
        {"Metric": "Total Revenue (active orders)", "Value": f"${sales_analysis['total_revenue']:,.2f}"},
        {"Metric": "Total Units Sold",               "Value": sales_analysis["total_units"]},
        {"Metric": "Total Unique Orders",             "Value": sales_analysis["total_orders"]},
        {"Metric": "Cancelled Order Lines",           "Value": sales_analysis["cancelled_lines"]},
        {"Metric": "Pending Order Lines",             "Value": sales_analysis["pending_lines"]},
        {"Metric": "", "Value": ""},
        {"Metric": "── Monthly Trend ──", "Value": ""},
    ]
    for _, mr in sales_analysis["monthly_trend"].iterrows():
        summary_rows.append({"Metric": mr["month"], "Value": f"${mr['revenue']:,.2f} / {int(mr['units'])} units"})

    summary_rows.append({"Metric": "", "Value": ""})
    summary_rows.append({"Metric": "── Top 5 Vendors ──", "Value": ""})
    for _, vr in sales_analysis["vendor_performance"].iterrows():
        summary_rows.append({"Metric": vr["Vendor"], "Value": f"${vr['revenue']:,.2f}"})

    summary_rows.append({"Metric": "", "Value": ""})
    summary_rows.append({"Metric": "── Business Insights ──", "Value": ""})
    for idx, ins in enumerate(sales_analysis["insights"], 1):
        summary_rows.append({"Metric": f"Insight {idx}", "Value": ins})

    summary_df = pd.DataFrame(summary_rows)

    # ── Sheet 6: Image Log ────────────────────────────────────────────────────
    img_df = pd.DataFrame([
        {"SKU": r["sku"], "Image Path": r.get("image_path", ""), "Status": r.get("status", "")}
        for r in image_results
    ])

    # ── Write workbook ────────────────────────────────────────────────────────
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        content_df.to_excel(writer, sheet_name="Content", index=False)
        comp_df.to_excel(writer, sheet_name="Competitor Analysis", index=False)
        summary_df.to_excel(writer, sheet_name="Sales Summary", index=False)
        sales_analysis["top_skus"].to_excel(writer, sheet_name="Top SKUs", index=False)
        sales_analysis["low_skus"].to_excel(writer, sheet_name="Low SKUs", index=False)
        img_df.to_excel(writer, sheet_name="Image Log", index=False)

    # Apply styling
    wb = load_workbook(out_path)
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        _style_header(ws)
        _autofit(ws)
    wb.save(out_path)

    print(f"\n  [Reporter] Output saved → {out_path}")
    return out_path
