import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SHOWS_FILE = Path("shows.json")
SOURCE_URL = "https://en.concerts-metal.com/v-28__Vancouver.html"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; MetalRadarBot/1.0; +https://github.com/)"
}


def load_existing():
    if SHOWS_FILE.exists():
        data = json.loads(SHOWS_FILE.read_text(encoding="utf-8"))
        return data.get("shows", [])
    return []


def prune_past_shows(shows):
    today = date.today().isoformat()
    return [s for s in shows if s.get("date", "") >= today]


def fetch_concerts_metal():
    """Best-effort fetch from Concerts-Metal Vancouver calendar."""
    found = []
    try:
        resp = requests.get(SOURCE_URL, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except Exception as exc:
        print(f"Fetch skipped ({exc}); keeping existing shows.")
        return found

    soup = BeautifulSoup(resp.text, "html.parser")
    date_pattern = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")

    for row in soup.select("tr"):
        text = " ".join(row.get_text(" ", strip=True).split())
        m = date_pattern.search(text)
        if not m:
            continue

        day, month, year = m.groups()
        iso_date = f"{year}-{month}-{day}"

        links = [a.get_text(" ", strip=True) for a in row.select("a") if a.get_text(strip=True)]
        if not links:
            continue

        band = links[0]
        venue = links[1] if len(links) > 1 else "Vancouver Venue"
        slug = re.sub(r"[^a-z0-9]+", "-", band.lower()).strip("-")[:32]
        show_id = f"van-{iso_date}-{slug}"

        found.append(
            {
                "id": show_id,
                "band": band,
                "date": iso_date,
                "city": "Vancouver",
                "venue": venue,
                "genre": "Metal",
                "tour": "",
                "ticketStatus": "Check Venue",
                "doors": "19:00",
                "notes": "Auto-fetched from Concerts-Metal.com; verify details on venue site.",
                "tags": ["Auto"],
            }
        )

    return found


def main():
    existing = load_existing()
    kept = prune_past_shows(existing)

    # Deduplicate by (date, band lowercased) so hand-curated entries stay intact
    seen = {(s.get("date"), s.get("band", "").strip().lower()) for s in kept}

    fetched = prune_past_shows(fetch_concerts_metal())
    added = 0
    for show in fetched:
        key = (show["date"], show["band"].strip().lower())
        if key not in seen:
            kept.append(show)
            seen.add(key)
            added += 1

    kept.sort(key=lambda s: (s.get("date", ""), s.get("band", "")))

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "shows": kept,
    }
    SHOWS_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Done. Kept {len(kept)} upcoming shows (added {added} new).")


if __name__ == "__main__":
    main()
