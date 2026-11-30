#!/usr/bin/env python3
"""VYBE candidate slang discovery: Google Trends RSS + Wiktionary definitions."""
import json, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / 'words.json'
UA = 'VYBE-Word-Discovery/1.0 (GitHub Actions)'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', 'replace')

def trend_titles():
    titles = []
    for geo in ('IN', 'US'):
        url = f'https://trends.google.com/trending/rss?geo={geo}'
        try:
            root = ET.fromstring(fetch(url))
            titles.extend(x.text or '' for x in root.findall('.//item/title'))
            print(f'Fetched Google Trends {geo}')
        except Exception as e:
            print(f'Trends {geo} fetch failed: {e}')
    return titles

def candidates(titles):
    found = set()
    for title in titles:
        words = re.findall(r"[A-Za-z][A-Za-z'-]{1,24}", title.lower())
        for w in words:
            if len(w) >= 3: found.add(w)
        for i in range(len(words)-1):
            phrase = words[i] + ' ' + words[i+1]
            if len(phrase) <= 32: found.add(phrase)
    return sorted(found)

def wiktionary(term):
    url = 'https://en.wiktionary.org/api/rest_v1/page/definition/' + urllib.parse.quote(term, safe='')
    try:
        data = json.loads(fetch(url))
        for lang in data.get('en', []):
            for d in lang.get('definitions', []):
                desc = re.sub(r'<[^>]+>', '', d.get('definition', '')).strip()
                if desc: return desc[:300]
    except Exception:
        return ''

def main():
    try: existing = json.loads(FEED.read_text(encoding='utf-8')) if FEED.exists() else []
    except Exception:
        print('ERROR: words.json is not valid JSON; leaving it untouched.'); return
    if isinstance(existing, dict):
        entries = existing.get('words', [])
        container = existing
    elif isinstance(existing, list):
        entries, container = existing, None
    else:
        print('ERROR: Unsupported words.json format; leaving it untouched.'); return
    known = {str(x.get('word','')).lower() for x in entries if isinstance(x, dict)}
    new_items = []
    for term in candidates(trend_titles()):
        if term in known or len(new_items) >= 30: continue
        meaning = wiktionary(term)
        if not meaning: continue
        new_items.append({'word': term, 'meaning': meaning, 'category': 'Trends', 'example': '', 'status': 'candidate', 'needsReview': True, 'source': 'Google Trends + Wiktionary'})
    if new_items:
        entries.extend(new_items)
        if container is not None: container['words'] = entries
        FEED.write_text(json.dumps(container if container is not None else entries, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'Added {len(new_items)} candidate entries to words.json')
    else: print('No new defined candidates found; feed unchanged.')
if __name__ == '__main__': main()
