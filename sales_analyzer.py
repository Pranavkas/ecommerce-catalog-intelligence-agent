"""
sales_analyzer.py — Task 4: Sales analysis using Pandas.

Filtering strategy (documented):
  - INCLUDED: orderStatus in {'Processed', 'OJ Shipping'}
  - EXCLUDED: 'Cancelled', 'Pending'  — these are either reversed or not yet confirmed.
  - 'Carrier Not Mapped' orders are INCLUDED (carrier is an operational field; it
     does not indicate a bad sale). We flag them separately in the insights.
  - Revenue metric: 'amount' column (line total = quantity × price).

Outputs:
  - summary dict (totals)
  - top_skus DataFrame
  - low_skus DataFrame
  - insights list[str]
"""
import pandas as pd

ACTIVE_STATUSES = {"Processed", "OJ Shipping"}
EXCLUDED_STATUSES = {"Cancelled", "Pending"}


def run_sales_analysis(sales_df: pd.DataFrame) -> dict:
    total_rows = len(sales_df)
    active = sales_df[sales_df["is_active"]].copy()
    cancelled = sales_df[sales_df["orderStatus"] == "Cancelled"]
    pending   = sales_df[sales_df["orderStatus"] == "Pending"]

    # ── Totals ────────────────────────────────────────────────────────────────
    total_revenue  = round(active["amount"].sum(), 2)
    total_units    = int(active["quantity"].sum())
    total_orders   = active["orderId"].nunique()

    # ── SKU-level aggregation ─────────────────────────────────────────────────
    sku_col = "Masked SKU"
    sku_agg = (
        active.groupby(sku_col)
        .agg(
            units_sold=("quantity", "sum"),
            revenue=("amount", "sum"),
            orders=("orderId", "nunique"),
            avg_price=("price", "mean"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    sku_agg["revenue"] = sku_agg["revenue"].round(2)
    sku_agg["avg_price"] = sku_agg["avg_price"].round(2)

    top_skus = sku_agg.head(10).copy()
    low_skus = sku_agg[sku_agg["units_sold"] <= 1].copy()

    # ── Monthly trend ─────────────────────────────────────────────────────────
    active["month"] = active["orderDate"].dt.to_period("M")
    monthly = (
        active.groupby("month")
        .agg(revenue=("amount", "sum"), units=("quantity", "sum"))
        .reset_index()
    )
    monthly["month"] = monthly["month"].astype(str)

    # ── Vendor performance ────────────────────────────────────────────────────
    vendor_perf = (
        active.groupby("Vendor")
        .agg(revenue=("amount", "sum"), units=("quantity", "sum"))
        .reset_index()
        .sort_values("revenue", ascending=False)
        .head(5)
    )

    # ── Carrier breakdown ─────────────────────────────────────────────────────
    carrier_breakdown = (
        active.groupby("shippingCarrier")
        .agg(orders=("orderId", "nunique"), revenue=("amount", "sum"))
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    unmapped_pct = round(
        100 * len(active[active["shippingCarrier"] == "Carrier Not Mapped"]) / max(len(active), 1), 1
    )

    # ── Business Insights ─────────────────────────────────────────────────────
    top1 = top_skus.iloc[0] if len(top_skus) else None
    top_vendor = vendor_perf.iloc[0]["Vendor"] if len(vendor_perf) else "N/A"
    cancelled_pct = round(100 * len(cancelled) / max(total_rows, 1), 1)
    pending_pct   = round(100 * len(pending)   / max(total_rows, 1), 1)

    monthly_revenues = monthly["revenue"].tolist()
    best_month = monthly.loc[monthly["revenue"].idxmax(), "month"] if len(monthly) else "N/A"

    insights = [
        f"Top-performing SKU is '{top1[sku_col]}' with \${top1['revenue']:,.2f} revenue "
        f"across {int(top1['units_sold'])} units — it alone accounts for "
        f"{round(100*top1['revenue']/total_revenue,1) if total_revenue else 0}% of total revenue."
        if top1 is not None else "Insufficient data for top SKU insight.",

        f"{cancelled_pct}% of all order lines were Cancelled and {pending_pct}% were Pending; "
        f"these were excluded from revenue and unit totals to reflect only confirmed sales.",

        f"Best revenue month was {best_month}. "
        + (f"Month-over-month trend: {' → '.join(f'${r:,.0f}' for r in monthly_revenues)}."
           if len(monthly_revenues) > 1 else ""),

        f"Top vendor by revenue is '{top_vendor}'. "
        f"Concentration across top 5 vendors: "
        f"{round(100*vendor_perf['revenue'].sum()/max(total_revenue,1),1)}% of total revenue.",

        f"{unmapped_pct}% of active orders have 'Carrier Not Mapped' — "
        f"this is an operational data gap that may hinder fulfilment SLA tracking and "
        f"should be resolved with the logistics team.",
    ]

    return {
        "total_revenue": total_revenue,
        "total_units": total_units,
        "total_orders": total_orders,
        "cancelled_lines": len(cancelled),
        "pending_lines": len(pending),
        "top_skus": top_skus,
        "low_skus": low_skus,
        "monthly_trend": monthly,
        "vendor_performance": vendor_perf,
        "carrier_breakdown": carrier_breakdown,
        "insights": insights,
    }
