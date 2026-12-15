"""Run real PostgreSQL EXPLAIN (ANALYZE, BUFFERS) benchmarks before and after indexing.

Never fabricates benchmark timings. Executes identical SQL queries against the live
PostgreSQL database without secondary indexes first, then applies `database/indexes.sql`,
runs ANALYZE, and re-runs the exact same queries.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import get_settings

INDEX_NAMES = [
    "idx_deliveries_order_time",
    "idx_deliveries_traffic_weather",
    "idx_deliveries_restaurant_time",
    "idx_deliveries_split_tag",
    "idx_predictions_created_at",
    "idx_predictions_model_version",
    "idx_predictions_traffic_vehicle",
    "idx_predictions_delivery_id",
]

BENCHMARK_QUERIES: list[dict[str, str]] = [
    {
        "name": "Q1: Recent High-Traffic Rain Deliveries",
        "description": "Filter deliveries by traffic_level='High' AND weather_condition='Rain', ordered by order_time DESC.",
        "sql": """
            SELECT order_id, restaurant_id, order_time, distance_km, delivery_duration
            FROM deliveries
            WHERE traffic_level = 'High' AND weather_condition = 'Rain'
            ORDER BY order_time DESC
            LIMIT 50
        """,
    },
    {
        "name": "Q2: Restaurant Recent Order Timeline",
        "description": "Fetch latest 25 orders for a specific restaurant ordered chronologically.",
        "sql": """
            SELECT order_id, courier_id, order_time, preparation_time, delivery_duration
            FROM deliveries
            WHERE restaurant_id = 'REST-015'
            ORDER BY order_time DESC
            LIMIT 25
        """,
    },
    {
        "name": "Q3: Latest 50 Deliveries Chronological Feed",
        "description": "Paginated recent deliveries feed ordered by order_time DESC.",
        "sql": """
            SELECT id, order_id, order_time, traffic_level, delivery_duration
            FROM deliveries
            ORDER BY order_time DESC
            LIMIT 50 OFFSET 0
        """,
    },
    {
        "name": "Q4: Held-Out Test Split Average Duration",
        "description": "Aggregate average duration and count for split_tag='test'.",
        "sql": """
            SELECT COUNT(*), AVG(delivery_duration)
            FROM deliveries
            WHERE split_tag = 'test'
        """,
    },
]


def _extract_exec_time_ms(plan_lines: list[str]) -> float | None:
    for line in reversed(plan_lines):
        match = re.search(r"Execution Time:\s*([0-9.]+)\s*ms", line)
        if match:
            return float(match.group(1))
    return None


def _extract_plan_time_ms(plan_lines: list[str]) -> float | None:
    for line in reversed(plan_lines):
        match = re.search(r"Planning Time:\s*([0-9.]+)\s*ms", line)
        if match:
            return float(match.group(1))
    return None


def _run_explain(conn, sql: str) -> dict[str, Any]:
    rows = conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {sql}")).fetchall()
    lines = [r[0] for r in rows]
    return {
        "planning_time_ms": _extract_plan_time_ms(lines),
        "execution_time_ms": _extract_exec_time_ms(lines),
        "plan": "\n".join(lines),
    }


def run_benchmark(database_url: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    db_url = database_url or settings.database_url
    engine = create_engine(db_url, future=True)

    indexes_sql = (PROJECT_ROOT / "database" / "indexes.sql").read_text(encoding="utf-8")

    results: list[dict[str, Any]] = []
    with engine.begin() as conn:
        row_count = int(conn.execute(text("SELECT COUNT(*) FROM deliveries")).scalar() or 0)

        # 1. Drop secondary indexes to measure unindexed baseline
        for idx in INDEX_NAMES:
            conn.execute(text(f"DROP INDEX IF EXISTS {idx}"))
        conn.execute(text("ANALYZE deliveries"))
        conn.execute(text("ANALYZE predictions"))

        before_runs = {}
        for q in BENCHMARK_QUERIES:
            # Run once to warm shared buffers, then record second run to avoid cold-cache skew
            _run_explain(conn, q["sql"])
            before_runs[q["name"]] = _run_explain(conn, q["sql"])

        # 2. Apply indexes from database/indexes.sql
        for stmt in [s.strip() for s in indexes_sql.split(";") if s.strip()]:
            conn.execute(text(stmt))
        conn.execute(text("ANALYZE deliveries"))
        conn.execute(text("ANALYZE predictions"))

        after_runs = {}
        for q in BENCHMARK_QUERIES:
            _run_explain(conn, q["sql"])
            after_runs[q["name"]] = _run_explain(conn, q["sql"])

        for q in BENCHMARK_QUERIES:
            b = before_runs[q["name"]]
            a = after_runs[q["name"]]
            b_ms = b["execution_time_ms"] or 0.0
            a_ms = a["execution_time_ms"] or 0.0
            speedup = round(b_ms / a_ms, 2) if a_ms > 0 else None
            results.append(
                {
                    "name": q["name"],
                    "description": q["description"],
                    "sql": " ".join(q["sql"].split()),
                    "before": b,
                    "after": a,
                    "speedup_x": speedup,
                }
            )

    report = {
        "row_count_deliveries": row_count,
        "benchmarks": results,
    }

    out_json = PROJECT_ROOT / "database" / "explain_analyze_results.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [f"PostgreSQL EXPLAIN (ANALYZE, BUFFERS) Benchmark (deliveries rows = {row_count})\n"]
    for item in results:
        lines.append(f"=== {item['name']} ===")
        lines.append(f"Before Execution Time: {item['before']['execution_time_ms']} ms")
        lines.append(f"After  Execution Time: {item['after']['execution_time_ms']} ms (Speedup: {item['speedup_x']}x)")
        lines.append("--- BEFORE PLAN ---")
        lines.append(item["before"]["plan"])
        lines.append("--- AFTER PLAN ---")
        lines.append(item["after"]["plan"])
        lines.append("")

    out_txt = PROJECT_ROOT / "database" / "explain_analyze_report.txt"
    out_txt.write_text("\n".join(lines), encoding="utf-8")
    return report


def main() -> None:
    report = run_benchmark()
    print(f"Benchmark completed on {report['row_count_deliveries']} delivery rows:")
    for item in report["benchmarks"]:
        print(
            f"  - {item['name']}: before={item['before']['execution_time_ms']} ms, "
            f"after={item['after']['execution_time_ms']} ms ({item['speedup_x']}x)"
        )


if __name__ == "__main__":
    main()
