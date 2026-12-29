from fastapi.testclient import TestClient
 
from app.main import app, redact_text
 
client = TestClient(app)
 
 
def test_removes_place_and_person():
    redacted, removed = redact_text("Justin Trudeau spoke in Ottawa on Tuesday.")
    assert "Ottawa" not in redacted
    assert "Trudeau" not in redacted
    assert "Ottawa" in removed
 
 
def test_leaves_plain_text_alone():
    text = "The weather was mild and the market was busy."
    redacted, removed = redact_text(text)
    assert redacted == text
    assert removed == []
 
 
def test_strips_urls_and_link_brackets():
    redacted, _ = redact_text("See [https://www.theguardian.com/world/2025/x] for more.")
    assert "http" not in redacted
    assert "[" not in redacted
 
 
def test_propagates_term_to_every_mention():
    text = "Mayor Maria Silva spoke in Madrid. Later, Silva left Madrid's city hall."
    redacted, _ = redact_text(text)
    assert "Silva" not in redacted
    assert "Madrid" not in redacted
 
 
def test_keeps_global_brands():
    redacted, _ = redact_text("She posted on TikTok from Lisbon.")
    assert "TikTok" in redacted
    assert "Lisbon" not in redacted
 
 
def test_hides_currency_symbols_and_timezone_tags():
    redacted, _ = redact_text("11.06pm BST: it cost £5.")
    assert "BST" not in redacted
    assert "£" not in redacted
 
 
def test_absorbs_rest_of_a_partly_caught_name():
    redacted, _ = redact_text("The Jewish United Fund said Tuesday that it met Maria Silva in Ottawa.")
    assert "United" not in redacted
    assert "Fund" not in redacted
    assert "Tuesday" in redacted
 
 
def test_endpoint_returns_content_and_names():
    r = client.post("/redact", json={"text": "Justin Trudeau spoke in Ottawa."})
    assert r.status_code == 200
    body = r.json()
    assert "Ottawa" not in body["content"]
    assert "Ottawa" in body["names"]
 
 
def test_health():
    assert client.get("/health").json() == {"status": "ok"}