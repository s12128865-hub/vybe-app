#!/usr/bin/env python3
"""VYBE slang candidate collector. Adds only dictionary definitions tagged as slang/informal."""
import json
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "words.json"
UA = "VYBE-Word-Discovery/2.0 (GitHub Actions)"
SLANG_TAGS = {"slang", "informal", "internet", "colloquial", "vulgar", "proverb", "idiomatic"}
STOPWORDS = {"the", "and", "for", "with", "from", "this", "that", "what", "when", "where", "who", "how", "you", "your", "they", "their", "have", "has", "had", "are", "was", "were", "will", "would", "could", "should", "not", "but", "all", "new", "one", "two", "three", "more", "most", "very", "into", "over", "after", "before", "about", "why", "its", "his", "her", "our", "out", "can", "get", "got", "now", "just", "like", "than", "then", "also", "only", "been", "being"}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as response:
        return response.read().decode("utf-8", "replace")


def trend_titles():
    titles = []
    for geo in ("IN", "US"):
        url = f"https://trends.google.com/trending/rss?geo={geo}"
        try:
            root = ET.fromstring(fetch(url))
            titles.extend((item.text or "") for item in root.findall(".//item/title"))
            print(f"Fetched Google Trends {geo}: {len(root.findall('.//item/title'))} titles")
        except Exception as error:
            print(f"Trends {geo} fetch failed: {error}")
    return titles


def extract_candidates(title_list):
    candidates = set()
    for title in title_list:
        tokens = re.findall(r"[A-Za-z][A-Za-z'-]{1,23}", title.lower())
        for token in tokens:
            if 3 <= len(token) <= 24:
                candidates.add(token)
        for index in range(len(tokens) - 1):
            phrase = f"{tokens[index]} {tokens[index + 1]}"
            if len(phrase) <= 32:
                candidates.add(phrase)
    candidates = {c for c in candidates if c not in STOPWORDS and not all(part in STOPWORDS for part in c.split())}
    return sorted(candidates, key=lambda c: (0 if " " in c else 1, -len(c), c))


def wiktionary_slang_definition(term):
    endpoint = "https://en.wiktionary.org/api/rest_v1/page/definition/" + urllib.parse.quote(term, safe="")
    try:
        data = json.loads(fetch(endpoint))
        for section in data.get("en", []):
            for definition in section.get("definitions", []):
                tags = {str(tag).lower() for tag in definition.get("tags", [])}
                # Avoid treating ordinary definitions of trending topics as slang.
                if not (tags & SLANG_TAGS):
                    continue
                text = re.sub(r"<[^>]*>", "", str(definition.get("definition", ""))).strip()
                if text:
                    return text[:280], sorted(tags)
    except Exception:
        pass
    return "", []


def normalize_feed(data):
    if isinstance(data, list):
        return data, None
    if isinstance(data, dict) and isinstance(data.get("words"), list):
        return data["words"], data
    raise ValueError("Unsupported words.json structure; feed left untouched")


def main():
    if not FEED.exists():
        print("ERROR: words.json not found; nothing changed.")
        return
    try:
        feed_data = json.loads(FEED.read_text(encoding="utf-8"))
        entries, wrapper = normalize_feed(feed_data)
    except Exception as error:
        print(f"ERROR: words.json could not be safely read: {error}; unchanged.")
        return

    known = {str(entry.get("word", "")).strip().casefold() for entry in entries if isinstance(entry, dict)}
    added = []
    scanned = extract_candidates(trend_titles())
    for term in scanned:
        if term.casefold() in known or len(added) >= 25:
            continue
        meaning, tags = wiktionary_slang_definition(term)
        if not meaning:
            continue
        added.append({
            "word": term,
            "meaning": meaning,
            "category": "Slang",
            "example": "",
            "status": "candidate",
            "needsReview": True,
            "source": "Wiktionary (slang-tagged definition) + Google Trends",
            "sourceTags": tags,
        })
        known.add(term.casefold())

    if not added:
        print(f"Checked {len(scanned)} candidates. No verified slang-tagged additions; words.json unchanged.")
        return

    entries.extend(added)
    output = wrapper if wrapper is not None else entries
    if wrapper is not None:
        output["words"] = entries
    FEED.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Added {len(added)} review-needed slang candidates to words.json.")


if __name__ == "__main__":
    main()
