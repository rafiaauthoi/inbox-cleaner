import base64
import re
from typing import Optional
from googleapiclient.errors import HttpError
from rich.console import Console

console = Console()

def get_unsubscribe_header(service, msg_id: str) -> Optional[str]:
    """Extract the List-Unsubscribe header from an email."""
    try:
        msg = service.users().messages().get(
            userId="me", id=msg_id, format="metadata",
            metadataHeaders=["List-Unsubscribe", "From", "Subject"]
        ).execute()

        headers = msg.get("payload", {}).get("headers", [])
        header_map = {h["name"]: h["value"] for h in headers}

        return {
            "unsubscribe": header_map.get("List-Unsubscribe"),
            "from": header_map.get("From", "Unknown"),
            "subject": header_map.get("Subject", "No subject"),
            "id": msg_id,
        }
    except HttpError as e:
        console.print(f"[red]Error fetching message {msg_id}: {e}[/red]")
        return None


def search_subscription_emails(service, max_results: int = 100) -> list:
    """Search inbox for emails that have an unsubscribe header."""
    console.print("[cyan]Scanning your inbox for subscription emails...[/cyan]")

    try:
        results = service.users().messages().list(
            userId="me",
            q="unsubscribe in:inbox",
            maxResults=max_results,
        ).execute()

        messages = results.get("messages", [])
        if not messages:
            console.print("[yellow]No subscription emails found.[/yellow]")
            return []

        console.print(f"[green]Found {len(messages)} subscription emails. Analyzing...[/green]")
        return messages

    except HttpError as e:
        console.print(f"[red]Error searching emails: {e}[/red]")
        return []


def group_by_sender(service, messages: list) -> dict:
    """Group messages by sender and collect unsubscribe info."""
    senders = {}

    with console.status("[bold cyan]Reading email headers...[/bold cyan]"):
        for msg in messages:
            info = get_unsubscribe_header(service, msg["id"])
            if not info or not info["unsubscribe"]:
                continue

            sender = info["from"]
            if sender not in senders:
                senders[sender] = {
                    "from": sender,
                    "unsubscribe_header": info["unsubscribe"],
                    "message_ids": [],
                    "sample_subject": info["subject"],
                }
            senders[sender]["message_ids"].append(msg["id"])

    return senders


def trash_emails(service, message_ids: list) -> int:
    """Move a list of emails to trash."""
    trashed = 0
    for msg_id in message_ids:
        try:
            service.users().messages().trash(userId="me", id=msg_id).execute()
            trashed += 1
        except HttpError as e:
            console.print(f"[red]Failed to trash message {msg_id}: {e}[/red]")
    return trashed