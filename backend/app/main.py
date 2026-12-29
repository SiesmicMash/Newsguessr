from fastapi import FastAPI
from pydantic import BaseModel
import spacy
import re

app = FastAPI(title="Newsguessr Redactor")

# Load the spaCy model once when the server starts (loading is slow, so we
# don't want to do it on every request).
nlp = spacy.load("en_core_web_sm")


PLACEHOLDER = "###"
# Entity types that can give away which country an article is from.
#   GPE  = countries, cities, states   (e.g. "Canada", "Paris")
#   LOC  = other locations             (e.g. "the Alps")
#   NORP = nationalities, groups       (e.g. "Canadian", "French")
#   FAC  = buildings, airports, etc.   (e.g. "Heathrow")
#   ORG  = organizations              (e.g. "Bundesbank")
#   PERSON, EVENT, LANGUAGE
REDACT_LABELS = {"GPE", "LOC", "NORP", "FAC", "ORG", "PERSON", "EVENT", "LANGUAGE"}

URL = re.compile(r"\[?\s*(?:https?://|www\.)[^\s\]]+\s*\]?")

BOILERPLATE = re.compile(r"\n*The best public interest journalism.*", re.S)

#Global brands
KEEP = {"tiktok", "instagram", "facebook", "youtube", "google", "apple", "amazon",
        "twitter", "x", "netflix", "microsoft", "meta", "whatsapp", "spotify",
        "nasa", "un", "nato", "eu", "who", "the guardian", "guardian", "reuters"}

TIMEZONE = re.compile(r"\b(?:BST|GMT|UTC|EST|EDT|PST|PDT|AEST|AEDT|NZST|CET|IST)\b")
CURRENCY = re.compile(r"[£€¥$]")

SUFFIX = r"(?:['’]s|s['’]?)?"

# Capatalized words stuck to a hidden term are probably part of the same name, e.g. "United Healthcare Fund" -> "### Healthcare Fund"
NOT_NAME_WORDS = {"I", "The", "A", "An", "In", "On", "At", "And", "But", "Or", "Monday",
                  "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
ABSORB = re.compile(rf"{re.escape(PLACEHOLDER)}((?:[ \t]+[A-Z][\w'’-]*){{1,2}})")

def absorb_name_tails(text: str) -> str:
    def repl(m: re.Match) -> str:
        words = m.group(1).split()
        kept = []
        for i, w in enumerate(words):
            if w.rstrip("''s") in NOT_NAME_WORDS or w in NOT_NAME_WORDS:
                kept = words[i:]
                break
        return PLACEHOLDER + (" " + " ".join(kept) if kept else "")
    return ABSORB.sub(repl, text)

def strip_urls(text: str) -> str:
    """Remove URLs from the text."""
    return re.sub(r"[ \t]{2,}", " ", URL.sub("", text))

def find_terms(text: str) -> list[str]:
    doc = nlp(text)
    terms: list[str] = []
    seen: set[str] = set()  # to avoid duplicates
    for ent in doc.ents:
        if ent.label_ not in REDACT_LABELS:
            continue
        term = ent.text.strip()
        term = re.sub(r"^(?:the|The)\s+", "", term) # "the UK" -> "UK"
        term = re.sub(r"['’]s$", "", term)

        if len(term) < 2 or term.lower() in seen or term.lower() in KEEP:
            continue
        seen.add(term.lower())
        terms.append(term)

        # hide surnames if the entity is a person and the name has multiple words
        if ent.label_ == "PERSON" and " " in term:
            surname = term.split()[-1]
            if len(surname) > 2 and surname[0].isupper() and surname.lower() not in seen:
                seen.add(surname.lower())
                terms.append(surname)
    
    return terms

def redact_text(text: str) -> tuple[str, list[str]]:
    """Return (redacted_text, removed_terms) where location-revealing entities are replaced with placeholders."""

    text = BOILERPLATE.sub("", strip_urls(text))
    terms = find_terms(text)

    #Longest first so in "United States" -> United is replaced before States
    for term in sorted(terms, key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(term)}{SUFFIX}(?!\w)")
        text = pattern.sub(PLACEHOLDER, text)
    text = absorb_name_tails(text)
    text = TIMEZONE.sub(PLACEHOLDER, text)
    text = CURRENCY.sub("", text)
    text = re.sub(rf"{re.escape(PLACEHOLDER)}(?:[ \t])+{re.escape(PLACEHOLDER)}+", PLACEHOLDER, text)
    return text, terms

class RedactRequest(BaseModel):
    """Shape of the JSON body the endpoint expects."""
    text: str


class RedactResponse(BaseModel):
    """Shape of the JSON the endpoint returns."""
    content: str
    names: list[str]




@app.post("/redact", response_model=RedactResponse)
def redact(req: RedactRequest):
    content, names = redact_text(req.text)
    return RedactResponse (content=content, names=names)


@app.get("/health")
def health():
    return {"status": "ok"}