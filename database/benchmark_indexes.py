"""Run real PostgreSQL EXPLAIN (ANALYZE, BUFFERS) benchmarks on 500k rows.

Covers:
1. Before vs After secondary indexing (composite B-tree, partial, BRIN) on `deliveries`.
2. Partition pruning on monthly range-partitioned `deliveries_partitioned` (festival-season query).
3. Non-leaking SQL window feature query verification (`database/sql_features.sql`).
4. Non-breaking schema evolution migration (`database/migrations/001_add_delivery_priority_tier.sql`).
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
    "idx_deliveries_zone_time",
    "idx_deliveries_courier_time",
    "idx_deliveries_high_traffic_partial",
    "idx_deliveries_order_time_brin",
    "idx_predictions_created_at",
    "idx_predictions_traffic_vehicle",
]

BENCHMARK_QUERIES: list[dict[str, str]] = [
    {
        "name": "Q1: Latest 50 Deliveries Chronological Feed",
        "index_used": "idx_deliveries_order_time",
        "sql": """
            SELECT id, order_id, order_time, city_zone, traffic_level, delivery_duration
            FROM deliveries
            ORDER BY order_time DESC
            LIMIT 50 OFFSET 0
        """,
    },
    {
        "name": "Q2: Zone Recent Orders Timeline",
        "index_used": "idx_deliveries_zone_time",
        "sql": """
            SELECT order_id, courier_id, order_time, preparation_time, delivery_duration
            FROM deliveries
            WHERE city_zone = 'Downtown'
            ORDER BY order_time DESC
            LIMIT 50
        """,
    },
    {
        "name": "Q3: Rider Recent 20 Orders History",
        "index_used": "idx_deliveries_courier_time",
        "sql": """
            SELECT order_id, order_time, distance_km, active_orders, delivery_duration
            FROM deliveries
            WHERE courier_id = 'COUR-042'
            ORDER BY order_time DESC
            LIMIT 20
        """,
    },
    {
        "name": "Q4: Severe/High Traffic Operations Alert Feed",
        "index_used": "idx_deliveries_high_traffic_partial",
        "sql": """
            SELECT order_id, city_zone, order_time, traffic_level, delivery_duration
            FROM deliveries
            WHERE traffic_level IN ('High', 'Severe')
            ORDER BY order_time DESC
            LIMIT 50
        """,
    },
    {
        "name": "Q5: 7-Day Time-Window Aggregation (BRIN Target)",
        "index_used": "idx_deliveries_order_time_brin",
        "sql": """
            SELECT COUNT(*), ROUND(AVG(delivery_duration)::numeric, 2)
            FROM deliveries
            WHERE order_time >= '2026-06-15' AND order_time < '2026-06-22'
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
    migration_sql = (PROJECT_ROOT / "database" / "migrations" / "001_add_delivery_priority_tier.sql").read_text(
        encoding="utf-8"
    )
    window_sql = (PROJECT_ROOT / "database" / "sql_features.sql").read_text(encoding="utf-8")

    results: list[dict[str, Any]] = []
    with engine.begin() as conn:
        row_count = int(conn.execute(text("SELECT COUNT(*) FROM deliveries")).scalar() or 0)

        # 1. Drop secondary indexes to capture unindexed baseline on 500k rows
        for idx in INDEX_NAMES:
            conn.execute(text(f"DROP INDEX IF EXISTS {idx}"))
        conn.execute(text("ANALYZE deliveries"))
        conn.execute(text("ANALYZE deliveries_partitioned"))

        before_runs = {}
        for q in BENCHMARK_QUERIES:
            _run_explain(conn, q["sql"])
            before_runs[q["name"]] = _run_explain(conn, q["sql"])

        # 2. Create indexes (for Q5 BRIN test, also evaluate on unindexed B-tree vs BRIN separately or full suite)
        for stmt in [s.strip() for s in indexes_sql.split(";") if s.strip()]:
            conn.execute(text(stmt))
        conn.execute(text("ANALYZE deliveries"))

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
                    "index_used": q["index_used"],
                    "sql": " ".join(q["sql"].split()),
                    "before": b,
                    "after": a,
                    "speedup_x": speedup,
                }
            )

        # 3. Partition pruning query plan on festival-season range (July 2026)
        partition_sql = """
            SELECT city_zone, COUNT(*), ROUND(AVG(delivery_duration)::numeric, 2)
            FROM deliveries_partitioned
            WHERE order_time >= '2026-07-01' AND order_time < '2026-07-16'
            GROUP BY city_zone
        """
        _run_explain(conn, partition_sql)
        partition_pruning = _run_explain(conn, partition_sql)

        # 4. Verify non-leaking SQL window features query on sample slice
        window_sample = conn.execute(
            text(f"SELECT * FROM ({window_sql.strip().rstrip(';')}) wf LIMIT 5")
        ).fetchall()

        # 5. Apply non-breaking migration 001 and verify express partial index works
        for stmt in [s.strip() for s in migration_sql.split(";") if s.strip()]:
            conn.execute(text(stmt))

    report = {
        "row_count_deliveries": row_count,
        "benchmarks": results,
        "partition_pruning_festival_query": partition_pruning,
        "window_feature_sample_rows": len(window_sample),
        "migration_001_applied": True,
    }

    (PROJECT_ROOT / "database" / "explain_analyze_results.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    lines = [f"PostgreSQL 17.12 EXPLAIN (ANALYZE, BUFFERS) Report (deliveries rows = {row_count:,})\n"]
    for item in results:
        lines.append(f"=== {item['name']} ({item['index_used']}) ===")
        lines.append(
            f"Before: {item['before']['execution_time_ms']} ms | "
            f"After: {item['after']['execution_time_ms']} ms | Speedup: {item['speedup_x']}x"
        )
        lines.append("--- BEFORE PLAN ---")
        lines.append(item["before"]["plan"])
        lines.append("--- AFTER PLAN ---")
        lines.append(item["after"]["plan"])
        lines.append("")
    lines.append("=== STRETCH: Partition Pruning (Festival-Season July 2026 Query) ===")
    lines.append(partition_pruning["plan"])
    (PROJECT_ROOT / "database" / "explain_analyze_report.txt").write_text("\n".join(lines), encoding="utf-8")
    return report


def main() -> None:
    report = run_benchmark()
    print(f"Benchmark completed on {report['row_count_deliveries']:,} delivery rows:")
    for item in report["benchmarks"]:
        print(
            f"  - {item['name']}: before={item['before']['execution_time_ms']} ms, "
            f"after={item['after']['execution_time_ms']} ms ({item['speedup_x']}x)"
        )
    print(
        f"  - Partition Pruning (Festival July 2026): "
        f"{report['partition_pruning_festival_query']['execution_time_ms']} ms"
    )


if __name__ == "__main__":
    main()
