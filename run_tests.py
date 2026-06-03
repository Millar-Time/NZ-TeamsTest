"""
Teams Lobby Test Rig — Main Test Runner
Orchestrates anonymous browser joins and lobby verification across multiple browsers.
"""

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

load_dotenv()
console = Console()

MEETINGS_FILE = "meetings.json"
RESULTS_FILE = "results/results.json"
EVIDENCE_DIR = "evidence"
AUTH_STATE_FILE = "organizer_auth.json"

# Browser configurations
BROWSER_CONFIGS = {
    "chromium_desktop": {
        "browser_type": "chromium",
        "viewport": {"width": 1920, "height": 1080},
        "device": None,
        "label": "Chromium Desktop",
    },
    "webkit_desktop": {
        "browser_type": "webkit",
        "viewport": {"width": 1920, "height": 1080},
        "device": None,
        "label": "WebKit (Safari)",
    },
    "mobile_iphone": {
        "browser_type": "chromium",
        "viewport": None,
        "device": "iPhone 13",
        "label": "Mobile iPhone",
    },
    "mobile_android": {
        "browser_type": "chromium",
        "viewport": None,
        "device": "Pixel 5",
        "label": "Mobile Android",
    },
}


def load_meetings(day=None, count=None):
    """Load meetings from JSON, optionally filtered by day and limited by count."""
    if not os.path.exists(MEETINGS_FILE):
        console.print(f"[red]❌ {MEETINGS_FILE} not found. Run generate_meetings.py first.[/red]")
        sys.exit(1)

    with open(MEETINGS_FILE, "r") as f:
        meetings = json.load(f)

    if day:
        meetings = [m for m in meetings if m.get("day") == day]

    if count:
        meetings = meetings[:count]

    return meetings


def load_existing_results():
    """Load existing results for resume support."""
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, "r") as f:
            return json.load(f)
    return []


def save_results(results):
    """Save results to JSON."""
    os.makedirs(os.path.dirname(RESULTS_FILE), exist_ok=True)
    with open(RESULTS_FILE, "w") as f:
        json.dump(results, f, indent=2, default=str)


async def find_and_click(page, selectors, timeout=10000):
    """Try multiple selectors and click the first one found."""
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if await element.is_visible(timeout=2000):
                await element.click()
                return True
        except Exception:
            continue

    # Final attempt: wait longer for any of them
    combined = ", ".join(selectors[:3])
    try:
        await page.locator(combined).first.click(timeout=timeout)
        return True
    except Exception:
        return False


async def find_element(page, selectors, timeout=10000):
    """Try multiple selectors and return the first visible element."""
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if await element.is_visible(timeout=min(timeout, 3000)):
                return element
        except Exception:
            continue
    return None


async def anonymous_join(context, join_url, display_name, timeout_seconds):
    """
    Perform anonymous join flow:
    1. Open join URL
    2. Click "Continue on this browser"
    3. Enter display name
    4. Click Join
    5. Verify lobby state
    """
    from selectors import (
        JOIN_ON_WEB_SELECTORS,
        DISPLAY_NAME_INPUT,
        JOIN_BUTTON,
        CAMERA_TOGGLE,
        MIC_TOGGLE,
        LOBBY_WAITING_INDICATORS,
        SOMETHING_WENT_WRONG,
        BROWSER_NOT_SUPPORTED,
    )

    page = await context.new_page()
    result = {
        "success": False,
        "reached_lobby": False,
        "lobby_message": None,
        "time_to_lobby_ms": None,
        "error": None,
    }

    try:
        start_time = time.time()

        # Navigate to join URL
        await page.goto(join_url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)

        # Check for browser not supported
        error_el = await find_element(page, BROWSER_NOT_SUPPORTED, timeout=3000)
        if error_el:
            result["error"] = "browser_not_supported"
            return result, page

        # Check for something went wrong
        error_el = await find_element(page, SOMETHING_WENT_WRONG, timeout=3000)
        if error_el:
            result["error"] = "something_went_wrong"
            return result, page

        # Click "Continue on this browser" / "Join on web"
        clicked = await find_and_click(page, JOIN_ON_WEB_SELECTORS, timeout=15000)
        if not clicked:
            result["error"] = "join_on_web_link_not_found"
            return result, page

        await page.wait_for_timeout(3000)

        # Enter display name
        name_filled = False
        for selector in DISPLAY_NAME_INPUT:
            try:
                el = page.locator(selector).first
                if await el.is_visible(timeout=5000):
                    await el.clear()
                    await el.fill(display_name)
                    name_filled = True
                    break
            except Exception:
                continue

        if not name_filled:
            result["error"] = "display_name_input_not_found"
            return result, page

        # Toggle off camera and mic (best effort)
        await find_and_click(page, CAMERA_TOGGLE, timeout=3000)
        await page.wait_for_timeout(500)
        await find_and_click(page, MIC_TOGGLE, timeout=3000)
        await page.wait_for_timeout(1000)

        # Click Join
        clicked = await find_and_click(page, JOIN_BUTTON, timeout=10000)
        if not clicked:
            result["error"] = "join_button_not_found"
            return result, page

        # Wait for lobby state
        lobby_el = await find_element(
            page, LOBBY_WAITING_INDICATORS, timeout=timeout_seconds * 1000
        )

        if lobby_el:
            elapsed_ms = int((time.time() - start_time) * 1000)
            result["success"] = True
            result["reached_lobby"] = True
            result["time_to_lobby_ms"] = elapsed_ms
            try:
                result["lobby_message"] = await lobby_el.text_content()
            except Exception:
                result["lobby_message"] = "detected"
        else:
            result["error"] = "lobby_state_not_detected"

    except Exception as e:
        result["error"] = f"exception: {str(e)[:200]}"

    return result, page


async def verify_organizer_sees_lobby(organizer_page, expected_name, timeout_seconds):
    """
    Check if the organizer can see the anonymous user in the lobby.
    """
    from selectors import PEOPLE_BUTTON, LOBBY_SECTION

    result = {
        "success": False,
        "user_visible_in_lobby": False,
        "time_to_appear_ms": None,
    }

    try:
        start_time = time.time()

        # Click People button to open participants panel
        await find_and_click(organizer_page, PEOPLE_BUTTON, timeout=5000)
        await organizer_page.wait_for_timeout(2000)

        # Look for lobby section
        lobby_found = await find_element(organizer_page, LOBBY_SECTION, timeout=timeout_seconds * 1000)

        if lobby_found:
            # Look for the specific user name in the lobby section
            user_locator = organizer_page.locator(f"text={expected_name}").first
            try:
                await user_locator.wait_for(state="visible", timeout=timeout_seconds * 1000)
                elapsed_ms = int((time.time() - start_time) * 1000)
                result["success"] = True
                result["user_visible_in_lobby"] = True
                result["time_to_appear_ms"] = elapsed_ms
            except Exception:
                result["success"] = True  # Lobby section exists but user not seen
                result["user_visible_in_lobby"] = False
        else:
            result["success"] = False

    except Exception as e:
        result["error"] = f"exception: {str(e)[:200]}"

    return result


async def organizer_join_meeting(context, join_url):
    """Join a meeting as the authenticated organizer."""
    from selectors import JOIN_ON_WEB_SELECTORS, JOIN_BUTTON

    page = await context.new_page()

    try:
        await page.goto(join_url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(3000)

        # Organizer may get a different flow (pre-join screen directly)
        # Try clicking Join button directly first
        clicked = await find_and_click(page, JOIN_BUTTON, timeout=10000)
        if not clicked:
            # May need to click "Continue on this browser" first
            await find_and_click(page, JOIN_ON_WEB_SELECTORS, timeout=10000)
            await page.wait_for_timeout(3000)
            await find_and_click(page, JOIN_BUTTON, timeout=10000)

        # Wait for meeting to be active
        await page.wait_for_timeout(5000)
        return page

    except Exception as e:
        console.print(f"  [red]Organizer join failed: {e}[/red]")
        return page


async def run_single_test(playwright, meeting, browser_key, config, args):
    """Run a single test: organizer joins, anonymous joins, verify lobby."""
    from playwright.async_api import async_playwright

    meeting_id = meeting["meeting_id"]
    join_url = meeting["join_url"]
    meeting_num = meeting["meeting_number"]
    display_name = f"TestUser_{meeting_num:03d}_{browser_key}"

    browser_config = BROWSER_CONFIGS[browser_key]
    result = {
        "meeting_id": meeting_id,
        "meeting_number": meeting_num,
        "join_url": join_url,
        "browser": browser_key,
        "display_name": display_name,
        "anonymous_join": None,
        "organizer_verification": None,
        "discrepancy": False,
        "error": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    try:
        # Launch browser for anonymous user
        browser_type = getattr(playwright, browser_config["browser_type"])
        anon_browser = await browser_type.launch(headless=not args.headed)

        # Create anonymous context (no auth)
        context_args = {}
        if browser_config["device"]:
            device = playwright.devices[browser_config["device"]]
            context_args.update(device)
        elif browser_config["viewport"]:
            context_args["viewport"] = browser_config["viewport"]

        context_args["permissions"] = []
        anon_context = await anon_browser.new_context(**context_args)

        # Launch organizer browser (with saved auth state)
        if not args.skip_verification and os.path.exists(AUTH_STATE_FILE):
            org_browser = await playwright.chromium.launch(headless=not args.headed)
            org_context = await org_browser.new_context(
                storage_state=AUTH_STATE_FILE,
                viewport={"width": 1920, "height": 1080},
            )

            # Organizer joins meeting first
            org_page = await organizer_join_meeting(org_context, join_url)
        else:
            org_browser = None
            org_context = None
            org_page = None

        # Anonymous user joins
        anon_result, anon_page = await anonymous_join(
            anon_context, join_url, display_name, args.timeout
        )
        result["anonymous_join"] = anon_result

        # Verify organizer sees user in lobby
        if anon_result["reached_lobby"] and org_page and not args.skip_verification:
            org_result = await verify_organizer_sees_lobby(
                org_page, display_name, args.timeout
            )
            result["organizer_verification"] = org_result

            # Check for discrepancy
            if anon_result["reached_lobby"] and not org_result.get("user_visible_in_lobby"):
                result["discrepancy"] = True

            # Screenshot evidence
            os.makedirs(EVIDENCE_DIR, exist_ok=True)
            screenshot_path = f"{EVIDENCE_DIR}/{meeting_num:03d}_{browser_key}.png"
            try:
                await org_page.screenshot(path=screenshot_path)
                result["organizer_verification"]["screenshot"] = screenshot_path
            except Exception:
                pass

        # Screenshot anonymous side too
        if anon_result["reached_lobby"]:
            anon_screenshot = f"{EVIDENCE_DIR}/{meeting_num:03d}_{browser_key}_anon.png"
            try:
                await anon_page.screenshot(path=anon_screenshot)
                result["anonymous_join"]["screenshot"] = anon_screenshot
            except Exception:
                pass

        # Cleanup
        await anon_page.close()
        await anon_context.close()
        await anon_browser.close()

        if org_page:
            await org_page.close()
            await org_context.close()
            await org_browser.close()

    except Exception as e:
        result["error"] = f"test_exception: {str(e)[:200]}"

    return result


async def run_tests_async(args):
    """Main async test runner."""
    from playwright.async_api import async_playwright

    meetings = load_meetings(day=args.day, count=args.count)
    if not meetings:
        console.print("[red]❌ No meetings to test.[/red]")
        return

    # Determine browsers to test
    if args.browser == "all":
        browsers = list(BROWSER_CONFIGS.keys())
    else:
        browsers = [args.browser]

    total_tests = len(meetings) * len(browsers)
    console.print(f"\n[bold]🧪 Teams Lobby Test Rig[/bold]")
    console.print(f"   Meetings: {len(meetings)} | Browsers: {len(browsers)} | Total tests: {total_tests}")
    console.print(f"   Parallel workers: {args.parallel} | Timeout: {args.timeout}s")
    if args.skip_verification:
        console.print(f"   [yellow]⚠️  Lobby verification SKIPPED (--skip-verification)[/yellow]")
    console.print()

    all_results = load_existing_results()
    completed_keys = {(r["meeting_id"], r["browser"]) for r in all_results}

    passed = 0
    failed = 0
    discrepancies = 0

    async with async_playwright() as playwright:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TextColumn("✅{task.fields[passed]} ❌{task.fields[failed]} ⚠️{task.fields[disc]}"),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "Running tests", total=total_tests, passed=0, failed=0, disc=0
            )

            # Process with concurrency limit
            semaphore = asyncio.Semaphore(args.parallel)

            async def run_with_semaphore(meeting, browser_key):
                async with semaphore:
                    return await run_single_test(
                        playwright, meeting, browser_key, BROWSER_CONFIGS[browser_key], args
                    )

            for meeting in meetings:
                for browser_key in browsers:
                    # Skip already-completed tests
                    if (meeting["meeting_id"], browser_key) in completed_keys:
                        progress.advance(task)
                        continue

                    result = await run_with_semaphore(meeting, browser_key)
                    all_results.append(result)

                    # Update counters
                    if result.get("anonymous_join", {}).get("success"):
                        passed += 1
                    else:
                        failed += 1
                    if result.get("discrepancy"):
                        discrepancies += 1

                    progress.update(task, advance=1, passed=passed, failed=failed, disc=discrepancies)

                    # Save periodically
                    if len(all_results) % 10 == 0:
                        save_results(all_results)

    # Final save
    save_results(all_results)

    # Print summary
    console.print(f"\n{'━' * 60}")
    console.print(f"[bold]📊 Test Run Complete[/bold]\n")

    summary = Table(show_header=True, header_style="bold")
    summary.add_column("Metric", width=30)
    summary.add_column("Value", width=15)
    summary.add_row("Total tests run", str(passed + failed))
    summary.add_row("Passed", f"[green]{passed}[/green]")
    summary.add_row("Failed", f"[red]{failed}[/red]")
    summary.add_row("Discrepancies", f"[yellow]{discrepancies}[/yellow]")
    summary.add_row("Pass rate", f"{(passed / max(passed + failed, 1)) * 100:.1f}%")
    console.print(summary)

    console.print(f"\n[dim]Results saved to {RESULTS_FILE}[/dim]")
    console.print(f"[dim]Screenshots in {EVIDENCE_DIR}/[/dim]\n")

    if discrepancies > 0:
        console.print(f"[yellow]⚠️  {discrepancies} DISCREPANCIES detected — anonymous user in lobby but NOT visible to organizer[/yellow]\n")


def check_selectors():
    """Quick selector validation against a live Teams page."""
    console.print("\n[bold]🔍 Selector Health Check[/bold]\n")
    console.print("[yellow]Not yet implemented — run a single headed test to visually verify:[/yellow]")
    console.print("  python run_tests.py --count 1 --headed\n")


def main():
    parser = argparse.ArgumentParser(description="Teams Lobby Test Rig — Test Runner")
    parser.add_argument("--count", type=int, default=None, help="Number of meetings to test (default: all)")
    parser.add_argument("--browser", default="all",
                        choices=["all", "chromium_desktop", "webkit_desktop", "mobile_iphone", "mobile_android"],
                        help="Browser to test with")
    parser.add_argument("--day", type=int, default=None, choices=[1, 2, 3], help="Test only meetings for this day")
    parser.add_argument("--headed", action="store_true", help="Show browser windows")
    parser.add_argument("--parallel", type=int, default=2, help="Concurrent browser sessions")
    parser.add_argument("--timeout", type=int, default=60, help="Seconds to wait for lobby verification")
    parser.add_argument("--skip-verification", action="store_true", help="Skip organizer lobby check")
    parser.add_argument("--retry-failed", action="store_true", help="Re-run only previously failed tests")
    parser.add_argument("--check-selectors", action="store_true", help="Validate selectors against live Teams")

    args = parser.parse_args()

    if args.check_selectors:
        check_selectors()
        return

    asyncio.run(run_tests_async(args))


if __name__ == "__main__":
    main()
