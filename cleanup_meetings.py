"""
Teams Lobby Test Rig — Cleanup Meetings
Deletes all test meetings created by the generator.
"""

import json
import os
import sys
import time

import msal
import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.prompt import Confirm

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


def main():
    console.print("\n[bold]🗑️  Teams Lobby Test Rig — Cleanup[/bold]\n")

    if not os.path.exists(MEETINGS_FILE):
        console.print(f"[yellow]No {MEETINGS_FILE} found. Nothing to clean up.[/yellow]\n")
        return

    with open(MEETINGS_FILE, "r") as f:
        meetings = json.load(f)

    console.print(f"Found [bold]{len(meetings)}[/bold] meetings to delete.\n")

    if not Confirm.ask("Are you sure you want to delete all test meetings?"):
        console.print("[dim]Cancelled.[/dim]\n")
        return

    token = get_token()
    user_id = os.getenv("USER_ID")
    headers = {"Authorization": f"Bearer {token}"}

    deleted = 0
    failed = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Deleting meetings", total=len(meetings))

        for meeting in meetings:
            meeting_id = meeting["meeting_id"]
            url = f"https://graph.microsoft.com/v1.0/users/{user_id}/onlineMeetings/{meeting_id}"

            for attempt in range(3):
                resp = requests.delete(url, headers=headers)

                if resp.status_code in (204, 404):
                    deleted += 1
                    break
                elif resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 10))
                    time.sleep(retry_after)
                else:
                    if attempt == 2:
                        failed += 1
                    else:
                        time.sleep(2 ** attempt)

            progress.advance(task)
            time.sleep(0.3)

    # Remove the meetings file
    if failed == 0:
        os.remove(MEETINGS_FILE)
        console.print(f"\n[green]✅ All {deleted} meetings deleted. {MEETINGS_FILE} removed.[/green]\n")
    else:
        console.print(f"\n[yellow]⚠️  Deleted {deleted}, failed to delete {failed}. Re-run to retry.[/yellow]\n")


if __name__ == "__main__":
    main()
