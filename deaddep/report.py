"""HTML report generator."""
import os
from datetime import datetime
from deaddep.models import ProjectReport, UnusedResult


def _size_class(pct: int) -> str:
    if pct >= 90:
        return "green"
    if pct >= 70:
        return "yellow"
    return "red"


def generate_html(report: ProjectReport, output_path: str = None) -> str:
    if output_path is None:
        output_path = os.path.join(report.project_path, "deaddep-report.html")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pct = report.health_pct

    eco_cards = ""
    for eco in report.ecosystems:
        unused_rows = ""
        for ur in eco.unused_deps:
            unused_rows += f"""
            <tr class="unused-row">
                <td><span class="badge badge-unused">unused</span></td>
                <td class="dep-name">{ur.dep.name}</td>
                <td class="ver">{ur.dep.version}</td>
                <td class="reason">{ur.reason}</td>
            </tr>"""
        for ur in eco.dev_unused_deps:
            unused_rows += f"""
            <tr class="dev-unused-row">
                <td><span class="badge badge-dev">dev</span></td>
                <td class="dep-name">{ur.dep.name}</td>
                <td class="ver">{ur.dep.version}</td>
                <td class="reason">{ur.reason}</td>
            </tr>"""

        if not unused_rows:
            unused_rows = '<tr><td colspan="4" class="all-used">All dependencies are used</td></tr>'

        eco_cards += f"""
        <div class="eco-card">
            <div class="eco-header">
                <span class="eco-icon">{_eco_icon(eco.ecosystem)}</span>
                <span class="eco-name">{eco.ecosystem}</span>
                <span class="eco-file">{eco.dep_file}</span>
                <span class="eco-stat">{eco.used_count}/{eco.total_deps} used</span>
            </div>
            <table class="dep-table">
                <thead><tr><th>Status</th><th>Package</th><th>Version</th><th>Reason</th></tr></thead>
                <tbody>{unused_rows}</tbody>
            </table>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DeadDep Report</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0f172a;color:#e2e8f0;line-height:1.6;min-height:100vh}}
.container{{max-width:900px;margin:0 auto;padding:24px}}
.header{{text-align:center;padding:40px 0 24px}}
.header h1{{font-size:28px;font-weight:700;color:#f8fafc}}
.header .sub{{color:#94a3b8;margin-top:4px;font-size:14px}}
.gauge{{display:flex;align-items:center;justify-content:center;gap:24px;margin:24px 0}}
.gauge-ring{{width:110px;height:110px;border-radius:50%;display:flex;align-items:center;justify-content:center;
    font-size:40px;font-weight:800;color:white;
    background:conic-gradient({_size_class(pct) == 'green' and '#16a34a' or _size_class(pct) == 'yellow' and '#ca8a04' or '#dc2626'} {pct}%, #1e293b 0%);
    box-shadow:0 0 30px {_size_class(pct) == 'green' and '#16a34a40' or _size_class(pct) == 'yellow' and '#ca8a0440' or '#dc262640'};position:relative}}
.gauge-inner{{width:86px;height:86px;border-radius:50%;background:#0f172a;display:flex;align-items:center;justify-content:center}}
.gauge-label{{text-align:center;color:#94a3b8;font-size:13px}}
.chips{{display:flex;gap:6px;flex-wrap:wrap;justify-content:center;margin:16px 0}}
.chip{{padding:6px 14px;border-radius:20px;font-size:13px;font-weight:600;background:#1e293b;color:#cbd5e1}}
.chip-red{{background:#450a0a;color:#fca5a5}}
.eco-card{{background:#1e293b;border-radius:10px;overflow:hidden;border:1px solid #334155;margin:16px 0}}
.eco-header{{padding:14px 20px;display:flex;align-items:center;gap:10px;font-weight:600;border-bottom:1px solid #334155}}
.eco-icon{{font-size:20px}}
.eco-name{{font-size:15px;color:#f8fafc}}
.eco-file{{font-size:12px;color:#64748b;font-family:monospace;margin-left:auto}}
.eco-stat{{font-size:13px;color:#94a3b8;padding:3px 10px;background:#0f172a;border-radius:12px}}
.dep-table{{width:100%;border-collapse:collapse;font-size:13px}}
.dep-table th{{text-align:left;padding:8px 16px;color:#64748b;font-weight:600;font-size:11px;text-transform:uppercase;border-bottom:1px solid #334155}}
.dep-table td{{padding:8px 16px;border-bottom:1px solid #1e293b}}
.dep-name{{font-weight:600;color:#e2e8f0;font-family:monospace}}
.ver{{color:#64748b;font-family:monospace;font-size:12px}}
.reason{{color:#94a3b8;font-size:12px}}
.badge{{padding:2px 8px;border-radius:4px;font-size:10px;font-weight:700;text-transform:uppercase}}
.badge-unused{{background:#450a0a;color:#f87171}}
.badge-dev{{background:#1e1b4b;color:#a78bfa}}
.all-used{{color:#16a34a;text-align:center;padding:20px;font-size:14px}}
.unused-row{{background:#1c1017}}
.dev-unused-row{{background:#13102a}}
.footer{{text-align:center;padding:32px 0;color:#475569;font-size:12px}}
</style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>DeadDep Report</h1>
        <div class="sub">{os.path.basename(report.project_path)} &middot; {now}</div>
    </div>
    <div class="gauge">
        <div class="gauge-ring"><div class="gauge-inner">{pct}%</div></div>
        <div class="gauge-label">Dependencies<br>Actually Used</div>
    </div>
    <div class="chips">
        <span class="chip">{report.total_declared} declared</span>
        <span class="chip">{report.total_used} used</span>
        <span class="chip chip-red">{report.total_unused} unused</span>
    </div>
    {eco_cards}
    <div class="footer">Generated by DeadDep v1.0.0 &middot; Dead dependency detection across languages</div>
</div>
</body>
</html>"""

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    return output_path


def _eco_icon(eco: str) -> str:
    return {"npm": "📦", "pip": "🐍", "go": "🔵", "ruby": "💎", "java": "☕"}.get(eco, "📁")
