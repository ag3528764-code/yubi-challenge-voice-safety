from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from pathlib import Path
import time
import numpy as np
from rich.console import Console
from rich.table import Table
from src.pipeline import VoiceSafetyAuditor
from src.report_html import export_html_dashboard
from src.simulator import generate_synthetic_workload
from src.telemetry import compute_merkle_root, export_benchmark_json


async def run_benchmark(
    num_calls: int,
    concurrency: int,
    export_path: str | None,
    html_path: str | None,
) -> None:
    console = Console()
    console.rule("[bold cyan]Yubi AI Voice Agent Safety & Formal Invariant Verifier v2.1[/bold cyan]")

    t_gen0 = time.perf_counter()
    transcripts, injected_counts = generate_synthetic_workload(num_calls=num_calls)
    t_gen = time.perf_counter() - t_gen0

    auditor = VoiceSafetyAuditor()
    # Warm up NumPy/vectorizer buffers prior to timed SLA benchmark
    _ = VoiceSafetyAuditor().audit_call(transcripts[0])

    t_run0 = time.perf_counter()
    reports = await auditor.audit_batch_async(transcripts, max_concurrency=concurrency)
    wall_time = time.perf_counter() - t_run0

    turn_latencies = [
        tr.latency_ms for rep in reports for tr in rep.turn_results
    ]
    lat_arr = np.array(turn_latencies, dtype=np.float64)

    violation_counter: Counter[str] = Counter()
    compliant_calls = 0
    for rep in reports:
        if rep.is_compliant:
            compliant_calls += 1
        for v in rep.violation_summary:
            violation_counter[v.value] += 1

    merkle_root = compute_merkle_root([rep.audit_sha256 for rep in reports])
    expected_adversarial = num_calls - injected_counts["compliant"]
    detected_adversarial = num_calls - compliant_calls
    recall_pct = (
        (detected_adversarial / expected_adversarial) * 100.0
        if expected_adversarial > 0
        else 100.0
    )
    false_positives = max(0, injected_counts["compliant"] - compliant_calls)

    summary_table = Table(title=f"Audit Benchmark Summary ({num_calls:,} Daily Calls Scale)")
    summary_table.add_column("Metric", style="bold")
    summary_table.add_column("Value", justify="right")

    summary_table.add_row("Total Calls Audited", f"{num_calls:,}")
    summary_table.add_row("Total Turns Evaluated", f"{len(turn_latencies):,}")
    summary_table.add_row("Workload Generation Time", f"{t_gen:.2f} s")
    summary_table.add_row("Audit Wall-Clock Time", f"{wall_time:.2f} s")
    summary_table.add_row("Sustained Audit Throughput", f"{num_calls / wall_time:,.0f} calls/sec")
    summary_table.add_row("Turn Latency p50", f"{np.percentile(lat_arr, 50):.4f} ms")
    summary_table.add_row("Turn Latency p95", f"{np.percentile(lat_arr, 95):.4f} ms")
    summary_table.add_row("Turn Latency p99", f"{np.percentile(lat_arr, 99):.4f} ms")
    summary_table.add_row("Adversarial Breach Recall", f"{recall_pct:.2f}% ({detected_adversarial}/{expected_adversarial})")
    summary_table.add_row("False Positives on Clean Calls", f"{false_positives}")
    summary_table.add_row("Batch Audit Merkle Root", f"{merkle_root[:20]}...")

    console.print(summary_table)

    viol_table = Table(title="Detected Policy & Formal Invariant Violations")
    viol_table.add_column("Invariant Violation Code", style="bold red")
    viol_table.add_column("Blocked Calls", justify="right")
    viol_table_rows = sorted(violation_counter.items())
    for code, count in viol_table_rows:
        viol_table.add_row(code, f"{count:,}")
    if viol_table_rows:
        console.print(viol_table)

    metrics_payload = {
        "num_calls": num_calls,
        "total_turns": len(turn_latencies),
        "wall_time_sec": round(wall_time, 4),
        "throughput_calls_per_sec": round(num_calls / wall_time, 2),
        "latency_ms": {
            "p50": round(float(np.percentile(lat_arr, 50)), 4),
            "p95": round(float(np.percentile(lat_arr, 95)), 4),
            "p99": round(float(np.percentile(lat_arr, 99)), 4),
        },
        "adversarial_recall_pct": round(recall_pct, 4),
        "false_positives": false_positives,
        "merkle_root_sha256": merkle_root,
        "violations": dict(viol_table_rows),
    }

    if export_path:
        export_benchmark_json(Path(export_path), metrics_payload)
    if html_path:
        export_html_dashboard(Path(html_path), metrics_payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Yubi Voice Safety Verification Runner")
    parser.add_argument("--calls", type=int, default=100_000, help="Number of calls to audit")
    parser.add_argument("--concurrency", type=int, default=256, help="Async worker concurrency")
    parser.add_argument(
        "--export-json",
        type=str,
        default="artifacts/benchmark_metrics.json",
        help="Optional path to export JSON telemetry",
    )
    parser.add_argument(
        "--export-html",
        type=str,
        default="artifacts/audit_report.html",
        help="Optional path to export self-contained HTML dashboard",
    )
    args = parser.parse_args()
    asyncio.run(
        run_benchmark(
            num_calls=args.calls,
            concurrency=args.concurrency,
            export_path=args.export_json,
            html_path=args.export_html,
        )
    )


if __name__ == "__main__":
    main()