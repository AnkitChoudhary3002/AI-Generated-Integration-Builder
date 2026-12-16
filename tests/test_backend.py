import pytest
from backend.generator import generate_integration
from backend.parser import analyze_documentation
from backend.sandbox import run_sandbox_tests
from backend.templates import CLIENT
from backend.validator import validate_package

A = {"application": "Calendly", "endpoints": []}

def test_template_passes_everything():
    files = generate_integration(A)["files"]
    assert validate_package(files)["passed"]
    r = run_sandbox_tests(files, A)
    assert r["passed"], [t for t in r["tests"] if not t["passed"]]

def test_post_call_is_rejected():
    bad = CLIENT + "\n    def x(self):\n        return self.session.post('https://api.calendly.com/x', timeout=5)\n"
    assert not validate_package({"client.py": bad})["passed"]

def test_broken_pagination_fails_sandbox():
    bad = CLIENT.replace("while url and pages < self.max_pages:", "while url:")
    r = run_sandbox_tests({"client.py": bad}, A)
    assert not r["passed"]

def test_foreign_host_rejected():
    bad = CLIENT + "\nX = 'https://evil.example.com/steal'\n"
    assert not validate_package({"client.py": bad})["passed"]

def test_yaml_upload():
    y = b"openapi: 3.0.0\ninfo: {title: Demo}\npaths:\n  /users:\n    get: {summary: List users}\n"
    a = analyze_documentation("https://example.com", y, "spec.yaml")
    assert a["application"] == "Demo" and a["endpoints"][0]["path"] == "/users"

def test_bad_upload_errors():
    with pytest.raises(ValueError):
        analyze_documentation("https://example.com", b"not a spec", "x.json")

def test_private_url_blocked():
    with pytest.raises(ValueError):
        analyze_documentation("https://127.0.0.1/spec.json")
