"""
Teams Lobby Test Rig — Save Organizer Auth
Interactive script to capture and save the organizer's authenticated Teams session.
Run this once (or daily) to save browser cookies for lobby verification.
"""

import os
import sys

from dotenv import load_dotenv
from rich.console import Console

load_dotenv()
console = Console()

AUTH_STATE_FILE = "organizer_auth.json"


def main():
    console.print("\n[bold]🔐 Teams Lobby Test Rig — Save Organizer Session[/bold]\n")
    console.print("This will open a browser window. Please sign into Teams as the organizer.")
    console.print(f"[dim]Account: {os.getenv('ORGANIZER_EMAIL', '(not set in .env)')}[/dim]\n")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        console.print("[red]❌ Playwright not installed. Run: pip install playwright && playwright install[/red]")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
        )
        page = context.new_page()

        console.print("🌐 Opening Teams — please sign in...\n")
        page.goto("https://teams.microsoft.com")

        # Wait for Teams to fully load (user handles MFA manually)
        console.print("[yellow]⏳ Waiting for Teams to load...[/yellow]")
        console.print("[dim]   (Handle MFA if prompted. This may take a minute.)[/dim]\n")

        try:
            # Wait for Teams main UI indicators
            page.wait_for_selector(
                "[data-tid='app-bar'], "
                "[aria-label='Teams'], "
                "[data-tid='chat-list'], "
                "text=Chat, "
                "text=Teams, "
                "text=Calendar",
                timeout=300000,  # 5 minutes for manual sign-in + MFA
            )
        except Exception:
            console.print("[yellow]⚠️  Could not detect Teams UI. Saving session state anyway...[/yellow]")

        # Give an extra moment for cookies to settle
        page.wait_for_timeout(3000)

        # Save the authenticated state
        context.storage_state(path=AUTH_STATE_FILE)

        console.print(f"[green]✅ Session saved to {AUTH_STATE_FILE}[/green]")
        console.print("[dim]   Valid for approximately 24 hours. Re-run if expired.[/dim]\n")

        browser.close()


if __name__ == "__main__":
    main()
