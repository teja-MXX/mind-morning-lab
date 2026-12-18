from __future__ import annotations

import json
import os
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
CONTENT_PATH = ROOT / "data" / "today.json"


def page_url() -> str:
    configured = os.getenv("PAGES_URL", "").strip()
    if configured:
        return configured.rstrip("/") + "/"
    repository = os.getenv("GITHUB_REPOSITORY", "").strip()
    if repository and "/" in repository:
        owner, repo = repository.split("/", 1)
        return f"https://{owner}.github.io/{repo}/"
    raise ValueError("Set PAGES_URL or provide GITHUB_REPOSITORY to build the Pages URL.")


def main() -> None:
    content = json.loads(CONTENT_PATH.read_text(encoding="utf-8"))
    topic = os.environ["NTFY_TOPIC"].strip()
    if not topic or "/" in topic:
        raise ValueError("NTFY_TOPIC must be the topic name only, not a URL.")
    url = page_url()
    base_url = os.getenv("NTFY_BASE_URL", "https://ntfy.sh").rstrip("/")
    headers = {
        "Title": "Morning Mind Lab: Today's three readings",
        "Priority": "default",
        "Tags": "brain,book",
        "Click": url,
        "Actions": f"view, Open today's reading, {url}",
    }
    token = os.getenv("NTFY_ACCESS_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    message = (
        "Today's edition is ready.\n"
        "Fitness & food · Procrastination · Attention\n\n"
        f"Read all three formatted readings: {url}"
    )
    response = requests.post(
        f"{base_url}/{topic}", data=message.encode("utf-8"), headers=headers, timeout=30
    )
    response.raise_for_status()
    print(f"Sent ntfy notification linking to {url}")


if __name__ == "__main__":
    main()
