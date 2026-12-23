from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_table_of_contents():
    sections = client.get("/api/documents").json()
    titles = {(s["document"], s["number"]): s["title"] for s in sections}
    assert titles[("wording", 3)] == "Trip Delay"
    assert titles[("manual", 9)] == "Repeat claims"
    assert len(titles) == 26


def test_search_finds_rules_under_general_headings():
    found = client.get("/api/documents/search", params={"query": "wild animals"}).json()
    top = found[0]
    assert (top["document"], top["number"]) == ("manual", 7)
    assert any("wild animal" in line.lower() for line in top["lines"])
    assert len(found) <= 5


def test_search_with_no_match():
    assert client.get("/api/documents/search", params={"query": "zz qq"}).json() == []


def test_read_section():
    section = client.get("/api/documents/manual/sections/10").json()
    assert section["title"] == "Meals without receipts"
    assert "$35 per traveler" in section["text"]
    assert client.get("/api/documents/manual/sections/99").status_code == 404
    assert client.get("/api/documents/novel/sections/1").status_code == 404


def test_instructions():
    instructions = client.get("/api/instructions").json()
    assert instructions["queue"].startswith("# The queue")
    assert instructions["claim"].startswith("# Working a claim")
