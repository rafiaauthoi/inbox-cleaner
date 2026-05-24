import sys
import questionary
from rich.console import Console
from rich.table import Table
from rich import box

from inbox_cleaner.auth import get_gmail_service
from inbox_cleaner.gmail import search_subscription_emails, group_by_sender, trash_emails
from inbox_cleaner.unsubscribe import unsubscribe

console = Console()


def print_banner():
    console.print("""
[bold cyan]
  _       _                 _____ _                            
 (_)     | |               / ____| |                           
  _ _ __ | |__   _____  __| |    | | ___  __ _ _ __   ___ _ __ 
 | | '_ \| '_ \ / _ \ \/ /| |    | |/ _ \/ _` | '_ \ / _ \ '__|
 | | | | | |_) | (_) >  < | |____| |  __/ (_| | | | |  __/ |   
 |_|_| |_|_.__/ \___/_/\_\ \_____|_|\___|\__,_|_| |_|\___|_|   
[/bold cyan]
[dim]Scan your inbox and unsubscribe from unwanted emails[/dim]
""")


def build_table(senders: dict) -> Table:
    table = Table(box=box.ROUNDED, show_lines=True)
    table.add_column("#", style="dim", width=4)
    table.add_column("Sender", style="cyan", no_wrap=False)
    table.add_column("Emails found", justify="center", style="magenta")
    table.add_column("Sample subject", style="dim", no_wrap=False)

    for i, (sender, data) in enumerate(senders.items(), 1):
        table.add_row(
            str(i),
            sender,
            str(len(data["message_ids"])),
            data["sample_subject"][:60],
        )
    return table


def run():
    print_banner()

    try:
        console.print("[bold]Connecting to Gmail...[/bold]")
        service = get_gmail_service()
        console.print("[green]Connected![/green]\n")
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        sys.exit(1)

    messages = search_subscription_emails(service)
    if not messages:
        sys.exit(0)

    senders = group_by_sender(service, messages)
    if not senders:
        console.print("[yellow]No emails with unsubscribe headers found.[/yellow]")
        sys.exit(0)

    console.print(f"\n[bold]Found [cyan]{len(senders)}[/cyan] senders with subscription emails:[/bold]\n")
    console.print(build_table(senders))

    sender_list = list(senders.keys())
    choices = [f"{i+1}. {s}" for i, s in enumerate(sender_list)]

    selected = questionary.checkbox(
        "\nSelect senders to unsubscribe from (Space to select, Enter to confirm):",
        choices=choices,
    ).ask()

    if not selected:
        console.print("[yellow]Nothing selected. Bye![/yellow]")
        sys.exit(0)

    action = questionary.select(
        "What do you want to do with selected senders?",
        choices=[
            "Unsubscribe + trash their emails",
            "Just trash their emails",
            "Just unsubscribe (keep emails)",
        ],
    ).ask()

    for choice in selected:
        idx = int(choice.split(".")[0]) - 1
        sender = sender_list[idx]
        data = senders[sender]

        console.print(f"\n[bold]Processing:[/bold] {sender}")

        if "unsubscribe" in action.lower():
            result = unsubscribe(data["unsubscribe_header"])
            if result["success"]:
                console.print(f"  [green]Unsubscribed via {result['method']}[/green]")
            elif result.get("note"):
                console.print(f"  [yellow]{result['note']}[/yellow]")
            else:
                console.print(f"  [red]Unsubscribe failed[/red]")

        if "trash" in action.lower():
            count = trash_emails(service, data["message_ids"])
            console.print(f"  [green]Trashed {count} email(s)[/green]")

    console.print("\n[bold green]All done! Your inbox is cleaner.[/bold green]\n")


if __name__ == "__main__":
    run()