#!/usr/bin/env python3
"""VYBE trend candidate updater using Google Trends RSS (India).
Adds newly seen trend titles as review-needed candidates. It does not infer slang meanings.
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import date


ROOT = Path(__file__).resolve().parents[1]
WORDS_FILE = ROOT / "words.json"
RSS_URLS = [
    "https://trends.google.com/trending/rss?geo=IN",
    "https://trends.google.com/trending/rss?geo=US",
]
MAX_NEW = 30

def get_rss(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; VYBETrendRadar/1.0)"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read()

def extract_titles(xml_bytes):
    root = ET.fromstring(xml_bytes)
    titles = []
    for item in root.findall(".//item"):
        title = item.findtext("title", default="").strip()
        if title:
            titles.append(title)
    return titles

def normalize(s):
    return " ".join(str(s).strip().lower().split())

def main():
    if WORDS_FILE.exists():
        try:
            current = json.loads(WORDS_FILE.read_text(encoding="utf-8"))
            if not isinstance(current, list):
                raise ValueError("words.json must be a JSON array")
        except Exception as exc:
            print(f"Cannot read existing words.json safely: {exc}")
            raise SystemExit(1)
    else:
        current = []

    known = {normalize(entry.get("word", "")) for entry in current if isinstance(entry, dict)}
    found = []
    for url in RSS_URLS:
        try:
            titles = extract_titles(get_rss(url))
            print(f"Fetched {len(titles)} trend titles from {url}")
            found.extend(titles)
        except Exception as exc:
            print(f"Source unavailable {url}: {exc}")

    additions = []
    seen_today = set()
    for title in found:
        key = normalize(title)
        if not key or key in known or key in seen_today:
            continue
        seen_today.add(key)
        additions.append({
            "word": title,
            "meaning": "Trending search topic candidate. Meaning/slang status not verified—review before publishing.",
            "category": "Trends",
            "example": "",
            "emoji": "📈",
            "addedAt": date.today().isoformat(),
            "source": "Google Trends RSS (India/US)",
            "status": "candidate"
        })
        if len(additions) >= MAX_NEW:
            break

    if additions:
        current.extend(additions)
        WORDS_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Added {len(additions)} new trend candidates to words.json.")
    else:
        print("No new trend candidates this run (or trend sources were unavailable).")
    print("Note: Google Trends topics are general search trends, not confirmed GenZ slang.")

if __name__ == "__main__":
    main()
