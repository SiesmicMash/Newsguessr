import json
import random
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

from app.main import redact_text

DATA_DIR = Path(__file__).parent.parent / "data"

TOKEN = re.compile(r"###|\w+|[^\w\s]")

URL = re.compile(r"https?://\S+")
CURRENCY = re.compile(r"[£€¥$]")
TIMEZONE = re.compile(r"\b(?:BST|GMT|UTC|EST|EDT|PST|PDT|AEST|AEDT|NZST|CET|IST)\b")

def load(name):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return {article["id"]: article for article in json.load(f)}

def manual_terms(original, cesored):
    a = TOKEN.findall(original)
    b = TOKEN.findall(cesored)
    terms = set()
    mathcher = SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in mathcher.get_opcodes():
        if tag == "replace" and all(t == "###" for t in b[j1:j2]):
            terms.update(t for t in a[i1:i2] if t.isalnum() and not t.islower())
    return terms

def extra_clues(text):
    return {
        "urls": len(URL.findall(text)),
        "currency": sorted(set(CURRENCY.findall(text))),
        "timezones": sorted(set(TIMEZONE.findall(text))),
    }

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    originals = load("articles.json")
    censored = load("censored_articles.json")
    ids = sorted(set(originals) & set(censored))
    print(f"{len(ids)} articles have both an original and a manual version \n")

    random.seed(1)

    for article_id in random.sample(ids, n):
        original = originals[article_id]
        manual_body = censored[article_id]["body"]

        redacted, removed = redact_text(original["body"])
        manual = manual_terms(original["body"], manual_body)
        manual_lower = {t.lower() for t in manual}
        redacted_words = {t.lower() for t in TOKEN.findall(redacted)}

        leaked = sorted(t for t in manual if t.lower() in redacted_words)
        over = sorted(
            {
                term
                for term in removed
                if not any(w in manual_lower for w in TOKEN.findall(term.lower()))
            }
        )
    
    
        print("=" * 80)
        print(f"#{article_id}  {original['title']}")
        print(f"url field: {original['url']}")
        print("\n--- MANUAL (first 600 chars) ---")
        print(manual_body[:600])
        print("\n--- AUTOMATIC (first 600 chars) ---")
        print(redacted[:600])
        print(f"\nLEAKED (humans removed, we kept): {leaked[:25]}")
        print(f"OVER-REDACTED (we removed, humans kept): {over[:25]}")
        print(f"OTHER CLUES still in auto text: {extra_clues(redacted)}\n")

if __name__ == "__main__":
    main()