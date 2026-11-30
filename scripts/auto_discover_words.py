#!/usr/bin/env python3
"""
VYBE candidate word discovery.
Fetches recent public Reddit posts from selected communities, extracts repeated
phrases, and adds unseen terms as review-needed candidates to words.json.
It does NOT claim a phrase is verified slang or a statistically rising trend.
"""
import json
import re
import urllib.request
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
WORDS_FILE = ROOT / "words.json"

SUBREDDITS = ["GenZ", "teenagers", "OutOfTheLoop", "TikTok"]
POST_LIMIT = 35
MIN_PHRASE_COUNT = 2
MAX_NEW_CANDIDATES = 30

STOP = set("""
a an the and or but if so because as at by for from in into of on onto to with
is are was were be been being am do does did doing have has had can could will
would should may might must this that these those it its it's i me my mine we our
you your he she they them their who what when where why how which while than then
not no yes just very really literally actually like love hate make made get got
go went come came say said see seen know think want need feel felt look use used
one more most much many some any all each every other own same new old good bad
great okay ok thing things people person guys girls boy girl friend friends
today tomorrow yesterday time year years week day night morning tonight life
lol lmao omg tbh imo im i'm i've idk ik i know btw brb rn fr ngl smh fyi
""".split())

def fetch_posts(sub):
    url = f"https://www.reddit.com/r/{sub}/rising.json?limit={POST_LIMIT}"
    req = urllib.request.Request(url, headers={"User-Agent": "VYBEWordRadar/1.0 (word discovery)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        posts = data.get("data", {}).get("children", [])
        return [p.get("data", {}) for p in posts]
    except Exception as exc:
        print(f"Source unavailable r/{sub}: {exc}")
        return []

def normalize(s):
    return re.sub(r"\s+", " ", s.strip().lower())

def tokenize(text):
    return re.findall(r"[a-z][a-z0-9']{2,}|#[a-z0-9_]+", text.lower())

def main():
    existing = []
    if WORDS_FILE.exists():
        try:
            existing = json.loads(WORDS_FILE.read_text(encoding="utf-8"))
            if not isinstance(existing, list):
                existing = []
        except Exception:
            print("words.json is not valid JSON; refusing to overwrite.")
            raise SystemExit(1)

    seen = {normalize(str(item.get("word", ""))) for item in existing if isinstance(item, dict)}
    counts = Counter()
    contexts = {}
    for sub in SUBREDDITS:
        for post in fetch_posts(sub):
            title = post.get("title", "")
            body = post.get("selftext", "")
            text = (title + " " + body)[:3000]
            words = tokenize(text)
            # Candidate single terms
            for w in words:
                clean = w.lstrip("#")
                if clean not in STOP and len(clean) >= 4 and clean.isalpha():
                    counts[clean] += 1
                    contexts.setdefault(clean, title[:180])
            # Candidate short phrases (2-3 words), count in post title/body
            for n in (2, 3):
                for i in range(len(words)-n+1):
                    phrase_words = [x.lstrip("#") for x in words[i:i+n]]
                    if any(x in STOP or not x.isalpha() or len(x) < 3 for x in phrase_words):
                        continue
                    phrase = " ".join(phrase_words)
                    if len(phrase) <= 28:
                        counts[phrase] += 1
                        contexts.setdefault(phrase, title[:180])

    candidates = [
        (term, count) for term, count in counts.items()
        if count >= MIN_PHRASE_COUNT and term not in seen
    ]
    candidates.sort(key=lambda x: (-x[1], x[0]))
    additions = []
    for term, count in candidates[:MAX_NEW_CANDIDATES]:
        additions.append({
            "word": term,
            "meaning": "Newly spotted phrase candidate. Meaning not verified yet—review before relying on it.",
            "category": "Trends",
            "example": contexts.get(term, ""),
            "emoji": "🔎",
            "addedAt": __import__("datetime").date.today().isoformat(),
            "source": "Reddit public rising posts",
            "status": "candidate"
        })
    if additions:
        existing.extend(additions)
        WORDS_FILE.write_text(json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Added {len(additions)} unverified candidates to words.json.")
    else:
        print("No new repeated candidates this run.")
    print("Note: This finds repeated phrases in recent Reddit rising posts; it is not a validated trend ranking.")

if __name__ == "__main__":
    main()
