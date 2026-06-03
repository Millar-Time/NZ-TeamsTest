"""
Teams Lobby Test Rig — Report Generator
Produces a human-readable summary report from test results.
"""

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

from rich.console import Console
from rich.table import Table

console = Console()

RESULTS_FILE = "results/results.json"
REPORT_FILE = "results/report.md"


def load_results():
    """Load test results."""
    if not os.path.exists(RESULTS_FILE):
        console.print(f"[red]❌ {RESULTS_FILE} not found. Run tests first.[/red]")
        sys.exit(1)

    with open(RESULTS_FILE, "r") as f:
        return json.load(f)


def generate_report(results):
    """Generate a markdown report from results."""
    total = len(results)
    if total == 0:
        return "# Test Report\n\nNo results to report.\n"

    # Categorize results
    passed = [r for r in results if r.get("anonymous_join", {}).get("success")]
    failed = [r for r in results if not r.get("anonymous_join", {}).get("success")]
    discrepancies = [r for r in results if r.get("discrepancy")]

    # Per-browser breakdown
    browser_stats = defaultdict(lambda: {"total": 0, "passed": 0, "failed": 0, "discrepancies": 0})
    for r in results:
        browser = r.get("browser", "unknown")
        browser_stats[browser]["total"] += 1
        if r.get("anonymous_join", {}).get("success"):
            browser_stats[browser]["passed"] += 1
        else:
            browser_stats[browser]["failed"] += 1
        if r.get("discrepancy"):
            browser_stats[browser]["discrepancies"] += 1

    # Error categorization
    error_counts = Counter()
    for r in failed:
        error = r.get("anonymous_join", {}).get("error") or r.get("error") or "unknown"
        # Simplify exception messages
        if error.startswith("exception:"):
            error = "exception"
        elif error.startswith("test_exception:"):
            error = "test_exception"
        error_counts[error] += 1

    # Latency stats
    lobby_latencies = [
        r["anonymous_join"]["time_to_lobby_ms"]
        for r in passed
        if r.get("anonymous_join", {}).get("time_to_lobby_ms")
    ]
    org_latencies = [
        r["organizer_verification"]["time_to_appear_ms"]
        for r in results
        if r.get("organizer_verification", {}).get("time_to_appear_ms")
    ]

    # Build report
    report = []
    report.append("# Teams Lobby Test Report")
    report.append(f"\n**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"\n---\n")

    # Summary
    report.append("## Summary\n")
    report.append(f"| Metric | Value |")
    report.append(f"|--------|-------|")
    report.append(f"| Total tests | {total} |")
    report.append(f"| Passed | {len(passed)} |")
    report.append(f"| Failed | {len(failed)} |")
    report.append(f"| **Discrepancies** | **{len(discrepancies)}** |")
    report.append(f"| Pass rate | {len(passed) / total * 100:.1f}% |")
    report.append("")

    # Browser breakdown
    report.append("## Results by Browser\n")
    report.append("| Browser | Total | Passed | Failed | Discrepancies | Pass Rate |")
    report.append("|---------|-------|--------|--------|---------------|-----------|")
    for browser, stats in sorted(browser_stats.items()):
        from run_tests import BROWSER_CONFIGS
        label = BROWSER_CONFIGS.get(browser, {}).get("label", browser)
        rate = stats["passed"] / max(stats["total"], 1) * 100
        report.append(
            f"| {label} | {stats['total']} | {stats['passed']} | "
            f"{stats['failed']} | {stats['discrepancies']} | {rate:.1f}% |"
        )
    report.append("")

    # Latency
    if lobby_latencies:
        avg_lobby = sum(lobby_latencies) / len(lobby_latencies)
        max_lobby = max(lobby_latencies)
        min_lobby = min(lobby_latencies)
        report.append("## Latency\n")
        report.append("| Metric | Anonymous → Lobby | Organizer Sees User |")
        report.append("|--------|-------------------|---------------------|")
        report.append(f"| Average | {avg_lobby:.0f}ms | {sum(org_latencies) / max(len(org_latencies), 1):.0f}ms |")
        report.append(f"| Min | {min_lobby:.0f}ms | {min(org_latencies) if org_latencies else 'N/A'}ms |")
        report.append(f"| Max | {max_lobby:.0f}ms | {max(org_latencies) if org_latencies else 'N/A'}ms |")
        report.append("")

    # Error breakdown
    if error_counts:
        report.append("## Failure Categories\n")
        report.append("| Error | Count | Description |")
        report.append("|-------|-------|-------------|")
        error_descriptions = {
            "join_on_web_link_not_found": "Teams interstitial page selector changed",
            "display_name_input_not_found": "Pre-join screen didn't load or selector changed",
            "join_button_not_found": "Join button selector changed",
            "lobby_state_not_detected": "Joined but lobby indicator not found (may have been auto-admitted)",
            "browser_not_supported": "Teams rejected the browser",
            "something_went_wrong": "Teams displayed an error page",
            "exception": "Unexpected Playwright exception",
            "test_exception": "Test framework error",
        }
        for error, count in error_counts.most_common():
            desc = error_descriptions.get(error, "—")
            report.append(f"| `{error}` | {count} | {desc} |")
        report.append("")

    # Discrepancy details
    if discrepancies:
        report.append("## ⚠️ Discrepancies (Critical Findings)\n")
        report.append("These are cases where the anonymous user was told they are 'waiting in the lobby' ")
        report.append("but the organizer could NOT see them in the lobby list.\n")
        report.append("| Meeting # | Browser | Timestamp | Anonymous Msg | Screenshot |")
        report.append("|-----------|---------|-----------|---------------|------------|")
        for r in discrepancies:
            num = r.get("meeting_number", "?")
            browser = r.get("browser", "?")
            ts = r.get("timestamp", "?")[:19]
            msg = r.get("anonymous_join", {}).get("lobby_message", "—")[:40]
            screenshot = r.get("organizer_verification", {}).get("screenshot", "—")
            report.append(f"| #{num:03d} | {browser} | {ts} | {msg} | {screenshot} |")
        report.append("")

    # Recommendations
    report.append("## Recommendations\n")
    if len(discrepancies) > 0:
        report.append(f"- ⚠️ **{len(discrepancies)} discrepancies detected** — investigate whether this is a ")
        report.append(f"  timing issue (increase timeout) or a genuine lobby visibility bug\n")
    if error_counts.get("browser_not_supported", 0) > 0:
        report.append(f"- WebKit/Safari had browser compatibility issues — consider testing with real Safari via BrowserStack\n")
    if error_counts.get("join_on_web_link_not_found", 0) > 0:
        report.append(f"- Teams UI selectors may have changed — update `selectors.py` and re-run\n")
    if len(failed) == 0 and len(discrepancies) == 0:
        report.append("- ✅ All tests passed with no discrepancies. Lobby join flow is working as expected.\n")

    return "\n".join(report)


def main():
    console.print("\n[bold]📊 Teams Lobby Test Rig — Report Generator[/bold]\n")

    results = load_results()
    console.print(f"[dim]Loaded {len(results)} test results[/dim]\n")

    report_content = generate_report(results)

    # Save report
    os.makedirs(os.path.dirname(REPORT_FILE), exist_ok=True)
    with open(REPORT_FILE, "w") as f:
        f.write(report_content)

    console.print(f"[green]✅ Report saved to {REPORT_FILE}[/green]\n")

    # Also print summary to console
    total = len(results)
    passed = len([r for r in results if r.get("anonymous_join", {}).get("success")])
    failed = total - passed
    discrepancies = len([r for r in results if r.get("discrepancy")])

    summary = Table(show_header=True, header_style="bold")
    summary.add_column("Metric", width=25)
    summary.add_column("Value", width=15)
    summary.add_row("Total tests", str(total))
    summary.add_row("Passed", f"[green]{passed}[/green]")
    summary.add_row("Failed", f"[red]{failed}[/red]")
    summary.add_row("Discrepancies", f"[bold yellow]{discrepancies}[/bold yellow]")
    summary.add_row("Pass rate", f"{passed / max(total, 1) * 100:.1f}%")
    console.print(summary)
    console.print()


if __name__ == "__main__":
    main()
