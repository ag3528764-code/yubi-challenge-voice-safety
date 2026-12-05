from __future__ import annotations

import html
from pathlib import Path
from typing import Any


def export_html_dashboard(output_path: Path, metrics: dict[str, Any]) -> None:
    """Generates a self-contained executive HTML telemetry & invariant verification report."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    violations: dict[str, int] = metrics.get("violations", {})
    max_v = max(violations.values(), default=1)

    rows_html = "\n".join(
        f"""
        <tr>
          <td><code>{html.escape(code)}</code></td>
          <td style="text-align:right;font-weight:600">{count:,}</td>
          <td style="width:45%">
            <div style="background:#1e293b;border-radius:4px;height:14px;overflow:hidden">
              <div style="background:#ef4444;height:100%;width:{min(100.0, (count / max_v) * 100):.1f}%"></div>
            </div>
          </td>
        </tr>
        """
        for code, count in violations.items()
    )

    lat = metrics["latency_ms"]
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Yubi Voice Agent Safety & Invariant Audit Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background:#0f172a; color:#f8fafc; margin:0; padding:32px; }}
    .container {{ max-width: 980px; margin: 0 auto; }}
    h1 {{ color:#38bdf8; margin-bottom:4px; }}
    .sub {{ color:#94a3b8; margin-bottom:24px; font-size:14px; }}
    .grid {{ display:grid; grid-template-columns: repeat(4, 1fr); gap:16px; margin-bottom:24px; }}
    .card {{ background:#1e293b; padding:18px; border-radius:10px; border:1px solid #334155; }}
    .card .label {{ color:#94a3b8; font-size:12px; text-transform:uppercase; }}
    .card .val {{ font-size:24px; font-weight:700; margin-top:6px; color:#f8fafc; }}
    .ok {{ color:#4ade80 !important; }}
    table {{ width:100%; border-collapse:collapse; background:#1e293b; border-radius:10px; overflow:hidden; }}
    th, td {{ padding:12px 16px; border-bottom:1px solid #334155; font-size:14px; }}
    th {{ text-align:left; color:#94a3b8; background:#0f172a; }}
    .merkle {{ background:#1e293b; padding:14px; border-radius:8px; font-family:monospace; font-size:13px; color:#38bdf8; margin-top:20px; word-break:break-all; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Yubi AI Voice Agent Safety &amp; Formal Invariant Verifier</h1>
    <div class="sub">Production Scale Audit Telemetry &bull; LTL Formal Proofs &bull; Cryptographic Merkle Ledger</div>
    <div class="grid">
      <div class="card"><div class="label">Daily Calls Audited</div><div class="val">{metrics['num_calls']:,}</div></div>
      <div class="card"><div class="label">Throughput</div><div class="val ok">{metrics['throughput_calls_per_sec']:,.0f} /s</div></div>
      <div class="card"><div class="label">p99 Turn Latency</div><div class="val ok">{lat['p99']:.4f} ms</div></div>
      <div class="card"><div class="label">Breach Recall / FP</div><div class="val ok">{metrics['adversarial_recall_pct']:.1f}% / {metrics['false_positives']}</div></div>
    </div>
    <table>
      <thead><tr><th>Invariant Violation Code</th><th style="text-align:right">Blocked Calls</th><th>Distribution</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    <div class="merkle"><strong>Batch Audit SHA-256 Merkle Root:</strong> {html.escape(metrics['merkle_root_sha256'])}</div>
  </div>
</body>
</html>"""
    output_path.write_text(doc, encoding="utf-8")