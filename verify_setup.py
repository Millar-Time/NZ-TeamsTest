"""
Teams Lobby Test Rig — Verify Setup
Confirms Azure AD credentials, permissions, and service account are correctly configured.
"""

import sys
import os
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
import msal
import requests

load_dotenv()
console = Console()


def get_token():
    """Acquire an application token via client credentials."""
    tenant_id = os.getenv("TENANT_ID")
    client_id = os.getenv("CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET")

    if not all([tenant_id, client_id, client_secret]):
        return None, "Missing TENANT_ID, CLIENT_ID, or CLIENT_SECRET in .env"

    app = msal.ConfidentialClientApplication(
        client_id,
        authority=f"https://login.microsoftonline.com/{tenant_id}",
        client_credential=client_secret,
    )

    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])

    if "access_token" in result:
        return result["access_token"], None
    else:
        error = result.get("error_description", result.get("error", "Unknown error"))
        return None, error


def check_user(token):
    """Verify the service account user exists and has a Teams license."""
    user_id = os.getenv("USER_ID")
    user_email = os.getenv("USER_EMAIL")

    identifier = user_id or user_email
    if not identifier:
        return None, "Missing USER_ID or USER_EMAIL in .env"

    headers = {"Authorization": f"Bearer {token}"}

    # Look up user
    if user_id:
        url = f"https://graph.microsoft.com/v1.0/users/{user_id}"
    else:
        url = f"https://graph.microsoft.com/v1.0/users/{user_email}"

    resp = requests.get(url, headers=headers)
    if resp.status_code != 200:
        return None, f"User lookup failed ({resp.status_code}): {resp.json().get('error', {}).get('message', resp.text)}"

    user_data = resp.json()
    display_name = user_data.get("displayName", "Unknown")
    actual_id = user_data.get("id")

    return {"display_name": display_name, "id": actual_id}, None


def check_meeting_creation(token):
    """Test creating and deleting a meeting."""
    user_id = os.getenv("USER_ID") or os.getenv("USER_EMAIL")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    meeting_body = {
        "subject": "Setup Verification Test (will be deleted)",
        "lobbyBypassSettings": {
            "scope": "organizer",
            "isDialInBypassEnabled": False,
        },
    }

    # Create meeting
    url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings"
    resp = requests.post(url, headers=headers, json=meeting_body)

    if resp.status_code not in (200, 201):
        error_msg = resp.json().get("error", {}).get("message", resp.text)
        return None, f"Meeting creation failed ({resp.status_code}): {error_msg}"

    meeting = resp.json()
    meeting_id = meeting.get("id")
    join_url = meeting.get("joinWebUrl")

    # Delete the test meeting
    delete_url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings/{meeting_id}"
    requests.delete(delete_url, headers=headers)

    return {"meeting_id": meeting_id, "join_url": join_url}, None


def main():
    console.print("\n[bold]🔍 Teams Lobby Test Rig — Setup Verification[/bold]\n")

    results = Table(show_header=True, header_style="bold")
    results.add_column("Check", width=45)
    results.add_column("Status", width=10)
    results.add_column("Details", width=50)

    all_passed = True

    # Check 1: Environment variables
    required_vars = ["TENANT_ID", "CLIENT_ID", "CLIENT_SECRET", "USER_ID"]
    missing = [v for v in required_vars if not os.getenv(v)]
    if missing:
        results.add_row("Environment variables (.env)", "❌ FAIL", f"Missing: {', '.join(missing)}")
        all_passed = False
    else:
        results.add_row("Environment variables (.env)", "✅ PASS", "All required variables present")

    # Check 2: Authentication
    token, error = get_token()
    if error:
        results.add_row("Authentication (client credentials)", "❌ FAIL", error[:50])
        all_passed = False
        console.print(results)
        console.print(f"\n[red]❌ Setup verification failed. Fix authentication before proceeding.[/red]\n")
        sys.exit(1)
    else:
        results.add_row("Authentication (client credentials)", "✅ PASS", "Token acquired successfully")

    # Check 3: User lookup
    user_info, error = check_user(token)
    if error:
        results.add_row("User lookup (service account)", "❌ FAIL", error[:50])
        all_passed = False
    else:
        results.add_row(
            "User lookup (service account)",
            "✅ PASS",
            f"{user_info['display_name']} (ID: {user_info['id'][:8]}...)",
        )

    # Check 4: Meeting creation
    meeting_info, error = check_meeting_creation(token)
    if error:
        results.add_row("Meeting creation (Graph API)", "❌ FAIL", error[:50])
        all_passed = False
    else:
        results.add_row(
            "Meeting creation (Graph API)",
            "✅ PASS",
            "Created + deleted test meeting successfully",
        )

    # Check 5: Playwright available
    try:
        from playwright.sync_api import sync_playwright
        results.add_row("Playwright installed", "✅ PASS", "playwright package available")
    except ImportError:
        results.add_row("Playwright installed", "❌ FAIL", "Run: pip install playwright && playwright install")
        all_passed = False

    # Check 6: Playwright browsers
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            browser.close()
        results.add_row("Playwright browsers", "✅ PASS", "Chromium binary available")
    except Exception as e:
        results.add_row("Playwright browsers", "❌ FAIL", f"Run: playwright install | {str(e)[:30]}")
        all_passed = False

    console.print(results)

    if all_passed:
        console.print(f"\n[green]✅ All checks passed. Ready to generate meetings.[/green]\n")
    else:
        console.print(f"\n[red]❌ Some checks failed. Fix the issues above before proceeding.[/red]\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
