import re
import httpx
from rich.console import Console

console = Console()


def extract_unsubscribe_url(header_value: str) -> str | None:
    """Extract HTTP unsubscribe URL from List-Unsubscribe header."""
    urls = re.findall(r'<(https?://[^>]+)>', header_value)
    return urls[0] if urls else None


def extract_mailto(header_value: str) -> str | None:
    """Extract mailto from List-Unsubscribe header as fallback."""
    mailto = re.findall(r'<(mailto:[^>]+)>', header_value)
    return mailto[0] if mailto else None


def attempt_http_unsubscribe(url: str) -> bool:
    """Send a POST (then GET) request to the unsubscribe URL."""
    try:
        response = httpx.post(url, timeout=10, follow_redirects=True)
        if response.status_code < 400:
            return True

        response = httpx.get(url, timeout=10, follow_redirects=True)
        return response.status_code < 400

    except httpx.RequestError as e:
        console.print(f"[red]Network error during unsubscribe: {e}[/red]")
        return False


def unsubscribe(header_value: str) -> dict:
    """
    Attempt to unsubscribe using the List-Unsubscribe header.
    Returns a dict with the result and method used.
    """
    url = extract_unsubscribe_url(header_value)

    if url:
        success = attempt_http_unsubscribe(url)
        return {
            "method": "http",
            "url": url,
            "success": success,
        }

    mailto = extract_mailto(header_value)
    if mailto:
        return {
            "method": "mailto",
            "url": mailto,
            "success": False,
            "note": "Mailto unsubscribe — open this link manually to unsubscribe.",
        }

    return {
        "method": "none",
        "url": None,
        "success": False,
        "note": "No usable unsubscribe link found in header.",
    }