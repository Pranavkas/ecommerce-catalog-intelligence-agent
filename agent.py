"""
agent.py — LangGraph workflow orchestrator.

Graph nodes (sequential pipeline):
  load_data → generate_content → generate_images → analyze_competitors → analyze_sales → build_report

Each node receives and updates a shared AgentState TypedDict.
"""
import os
import sys
import argparse
from typing import TypedDict, Any

from langgraph.graph import StateGraph, END

import config
import data_loader
import content_generator
import image_generator
import competitor_analyzer
import sales_analyzer
import reporter


# ── State schema ──────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    input_file: str
    vendor_df: Any          # pd.DataFrame
    sales_df: Any           # pd.DataFrame
    content_results: list
    image_results: list
    competitor_results: list
    sales_analysis: dict
    output_path: str
    errors: list


# ── Node functions ─────────────────────────────────────────────────────────────

def node_load_data(state: AgentState) -> AgentState:
    print("\n━━━ [1/6] Loading & cleaning data ━━━")
    try:
        vendor_df = data_loader.load_vendor_data(state["input_file"])
        sales_df  = data_loader.load_sales_data(state["input_file"])
        print(f"  Vendor SKUs loaded: {len(vendor_df)}")
        print(f"  Sales rows loaded:  {len(sales_df)}")
        state["vendor_df"] = vendor_df
        state["sales_df"]  = sales_df
    except Exception as e:
        state["errors"].append(f"load_data: {e}")
        print(f"  ERROR: {e}")
    return state


def node_generate_content(state: AgentState) -> AgentState:
    print("\n━━━ [2/6] Generating product content ━━━")
    if state.get("vendor_df") is None:
        state["errors"].append("generate_content: no vendor data")
        return state
    try:
        results = content_generator.run_content_generation(state["vendor_df"])
        state["content_results"] = results
        ok = sum(1 for r in results if r.get("status") == "ok")
        print(f"  Content generated: {ok}/{len(results)} SKUs OK")
    except Exception as e:
        state["errors"].append(f"generate_content: {e}")
        print(f"  ERROR: {e}")
    return state


def node_generate_images(state: AgentState) -> AgentState:
    print("\n━━━ [3/6] Generating lifestyle images ━━━")
    if state.get("vendor_df") is None:
        state["errors"].append("generate_images: no vendor data")
        return state
    os.makedirs(config.IMAGES_DIR, exist_ok=True)
    try:
        results = image_generator.run_image_generation(
            state["vendor_df"], config.IMAGES_DIR
        )
        state["image_results"] = results
        ok = sum(1 for r in results if r.get("status") == "ok")
        print(f"  Images generated: {ok}/{len(results)} SKUs")
    except Exception as e:
        state["errors"].append(f"generate_images: {e}")
        print(f"  ERROR: {e}")
    return state


def node_analyze_competitors(state: AgentState) -> AgentState:
    print("\n━━━ [4/6] Competitor analysis ━━━")
    if state.get("vendor_df") is None or state.get("sales_df") is None:
        state["errors"].append("analyze_competitors: missing data")
        return state
    try:
        results = competitor_analyzer.run_competitor_analysis(
            state["vendor_df"],
            state.get("content_results", []),
            state["sales_df"],
        )
        state["competitor_results"] = results
        ok = sum(1 for r in results if r.get("status") == "ok")
        print(f"  Competitor data found: {ok}/{len(results)} SKUs")
    except Exception as e:
        state["errors"].append(f"analyze_competitors: {e}")
        print(f"  ERROR: {e}")
    return state


def node_analyze_sales(state: AgentState) -> AgentState:
    print("\n━━━ [5/6] Sales analysis ━━━")
    if state.get("sales_df") is None:
        state["errors"].append("analyze_sales: no sales data")
        return state
    try:
        analysis = sales_analyzer.run_sales_analysis(state["sales_df"])
        state["sales_analysis"] = analysis
        print(f"  Total revenue: ${analysis['total_revenue']:,.2f}")
        print(f"  Total units:   {analysis['total_units']:,}")
    except Exception as e:
        state["errors"].append(f"analyze_sales: {e}")
        print(f"  ERROR: {e}")
    return state


def node_build_report(state: AgentState) -> AgentState:
    print("\n━━━ [6/6] Building output report ━━━")
    try:
        out_path = reporter.build_report(
            content_results    = state.get("content_results", []),
            competitor_results = state.get("competitor_results", []),
            sales_analysis     = state.get("sales_analysis", {}),
            image_results      = state.get("image_results", []),
            output_dir         = config.OUTPUT_DIR,
        )
        state["output_path"] = out_path
    except Exception as e:
        state["errors"].append(f"build_report: {e}")
        print(f"  ERROR: {e}")
    return state


# ── Graph assembly ─────────────────────────────────────────────────────────────

def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("load_data",           node_load_data)
    graph.add_node("generate_content",    node_generate_content)
    graph.add_node("generate_images",     node_generate_images)
    graph.add_node("analyze_competitors", node_analyze_competitors)
    graph.add_node("analyze_sales",       node_analyze_sales)
    graph.add_node("build_report",        node_build_report)

    graph.set_entry_point("load_data")
    graph.add_edge("load_data",           "generate_content")
    graph.add_edge("generate_content",    "generate_images")
    graph.add_edge("generate_images",     "analyze_competitors")
    graph.add_edge("analyze_competitors", "analyze_sales")
    graph.add_edge("analyze_sales",       "build_report")
    graph.add_edge("build_report",        END)

    return graph.compile()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="E-Commerce Catalog & Pricing Intelligence Agent — End-to-End Pipeline")
    parser.add_argument("--input", required=True, help="Path to test_data.xlsx")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"ERROR: Input file not found: {args.input}")
        sys.exit(1)

    print("=" * 60)
    print("  Catalog & Pricing Intelligence Agent — Starting Pipeline")
    print(f"  Input : {args.input}")
    print(f"  Output: {config.OUTPUT_DIR}/")
    print("=" * 60)

    initial_state: AgentState = {
        "input_file":          args.input,
        "vendor_df":           None,
        "sales_df":            None,
        "content_results":     [],
        "image_results":       [],
        "competitor_results":  [],
        "sales_analysis":      {},
        "output_path":         "",
        "errors":              [],
    }

    app = build_graph()
    final_state = app.invoke(initial_state)

    print("\n" + "=" * 60)
    if final_state.get("output_path"):
        print(f"  ✅  Pipeline complete!")
        print(f"  📄  Report  → {final_state['output_path']}")
        print(f"  🖼️   Images  → {config.IMAGES_DIR}/")
    if final_state.get("errors"):
        print(f"\n  ⚠️  Errors encountered:")
        for err in final_state["errors"]:
            print(f"     • {err}")
    print("=" * 60)


if __name__ == "__main__":
    main()
