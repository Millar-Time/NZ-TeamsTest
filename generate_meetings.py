"""
Teams Lobby Test Rig — Generate Meetings
Creates 500 online meetings via Microsoft Graph API spread over 3 days.
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import msal
import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn

load_dotenv()
console = Console()

MEETINGS_FILE = "meetings.json"


def get_token():
    """Acquire an application token via client credentials."""
    app = msal.ConfidentialClientApplication(
        os.getenv("CLIENT_ID"),
        authority=f"https://login.microsoftonline.com/{os.getenv('TENANT_ID')}",
        client_credential=os.getenv("CLIENT_SECRET"),
    )
    result = app.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
    if "access_token" not in result:
        console.print(f"[red]❌ Authentication failed: {result.get('error_description')}[/red]")
        sys.exit(1)
    return result["access_token"]


def load_existing_meetings():
    """Load previously created meetings to support idempotent re-runs."""
    if os.path.exists(MEETINGS_FILE):
        with open(MEETINGS_FILE, "r") as f:
            return json.load(f)
    return []


def save_meetings(meetings):
    """Write meetings to JSON file."""
    with open(MEETINGS_FILE, "w") as f:
        json.dump(meetings, f, indent=2, default=str)


def create_meeting(token, user_id, meeting_number, start_time):
    """Create a single online meeting via Graph API."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    end_time = start_time + timedelta(minutes=30)

    body = {
        "subject": f"Lobby Test #{meeting_number:03d}",
        "startDateTime": start_time.isoformat(),
        "endDateTime": end_time.isoformat(),
        "lobbyBypassSettings": {
            "scope": "organizer",
            "isDialInBypassEnabled": False,
        },
        "autoAdmittedUsers": "organizerAndCoOrganizers",
        "allowedPresenters": "organizer",
        "isEntryExitAnnounced": True,
    }

    url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings"

    for attempt in range(5):
        resp = requests.post(url, headers=headers, json=body)

        if resp.status_code in (200, 201):
            data = resp.json()
            return {
                "meeting_number": meeting_number,
                "meeting_id": data["id"],
                "join_url": data["joinWebUrl"],
                "subject": data["subject"],
                "scheduled_start": start_time.isoformat(),
                "scheduled_end": end_time.isoformat(),
                "thread_id": data.get("chatInfo", {}).get("threadId"),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        elif resp.status_code == 429:
            retry_after = int(resp.headers.get("Retry-After", 10))
            console.print(f"  [yellow]⏳ Rate limited. Waiting {retry_after}s...[/yellow]")
            time.sleep(retry_after)
        else:
            error = resp.json().get("error", {}).get("message", resp.text)
            if attempt < 4:
                time.sleep(2 ** attempt)
            else:
                console.print(f"  [red]❌ Meeting #{meeting_number} failed: {error}[/red]")
                return None

    return None


def main():
    total_meetings = int(os.getenv("TOTAL_MEETINGS", 500))
    test_days = int(os.getenv("TEST_DAYS", 3))
    meetings_per_day = total_meetings // test_days
    remainder = total_meetings % test_days

    console.print("\n[bold]📅 Teams Lobby Test Rig — Meeting Generator[/bold]\n")

    # Authenticate
    console.print("🔐 Authenticating to Microsoft Graph...")
    token = get_token()
    console.print("[green]✅ Token acquired successfully[/green]\n")

    user_id = os.getenv("USER_ID")
    if not user_id:
        console.print("[red]❌ USER_ID not set in .env[/red]")
        sys.exit(1)

    # Load existing meetings for idempotent re-runs
    existing = load_existing_meetings()
    existing_numbers = {m["meeting_number"] for m in existing}
    if existing:
        console.print(f"[dim]ℹ️  Found {len(existing)} existing meetings. Skipping those.[/dim]\n")

    # Calculate schedule: start tomorrow
    base_date = datetime.now(timezone.utc).replace(
        hour=9, minute=0, second=0, microsecond=0
    ) + timedelta(days=1)

    all_meetings = list(existing)
    failed_count = 0

    console.print(f"📅 Generating {total_meetings} meetings across {test_days} days\n")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        meeting_number = 1

        for day in range(test_days):
            day_count = meetings_per_day + (1 if day < remainder else 0)
            day_date = base_date + timedelta(days=day)
            task = progress.add_task(
                f"Day {day + 1} ({day_date.strftime('%Y-%m-%d')})",
                total=day_count,
            )

            for i in range(day_count):
                if meeting_number in existing_numbers:
                    progress.advance(task)
                    meeting_number += 1
                    continue

                # Stagger meetings 2 minutes apart within each day
                start_time = day_date + timedelta(minutes=i * 2)

                meeting = create_meeting(token, user_id, meeting_number, start_time)
                if meeting:
                    meeting["day"] = day + 1
                    all_meetings.append(meeting)
                else:
                    failed_count += 1

                progress.advance(task)
                meeting_number += 1

                # Rate limiting: ~2 requests/second
                time.sleep(0.5)

    # Save results
    save_meetings(all_meetings)

    console.print(f"\n[green]✅ {len(all_meetings)} meetings created successfully[/green]")
    if failed_count > 0:
        console.print(f"[yellow]⚠️  {failed_count} meetings failed (re-run to retry)[/yellow]")
    console.print(f"[dim]📄 Saved to {MEETINGS_FILE}[/dim]\n")


if __name__ == "__main__":
    main()
