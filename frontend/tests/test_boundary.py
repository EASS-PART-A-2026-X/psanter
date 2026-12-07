"""The frontend's boundary: one module, api.ts, talks to the backend, and the page
talks to nothing else. A new fetch() in a component, or a request to another
service, fails here instead of slipping into the code unnoticed.
"""

import pathlib
import re

from conftest import API, DEMOS, URL
from playwright.sync_api import expect

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"
SOURCES = sorted(SRC.rglob("*.ts*"))  # in subfolders too

# Every way a browser page can send a request or read its address setting.
NETWORK = re.compile(
    r"\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|import\.meta\.env"
)


def test_the_source_files_are_found():
    names = [source.name for source in SOURCES]
    assert "api.ts" in names and "App.tsx" in names, names


def test_only_api_ts_talks_to_the_network():
    found = {
        source.name: NETWORK.findall(source.read_text())
        for source in SOURCES
        if NETWORK.search(source.read_text())
    }
    assert set(found) == {"api.ts"}, found


def test_no_component_writes_raw_html():
    # React shows {values} as text. These are the ways around that.
    raw = re.compile(r"dangerouslySetInnerHTML|innerHTML|outerHTML|document\.write")
    assert [s.name for s in SOURCES if raw.search(s.read_text())] == []


def test_the_page_sends_requests_only_to_the_backend(app):
    sent = []
    app.page.on("request", lambda request: sent.append(request.url))
    # Every part of the page that talks to the backend: list, save as new, update,
    # delete, and a new chord map.
    app.name.fill("Boundary")
    app.save.get_by_role("button", name="Save as new").click()
    expect(app.notice).to_have_text("Added Boundary.")
    app.load("Soft rain")
    app.set_number("density", 4)
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to Soft rain.")
    app.save.get_by_role("button", name="Delete Storm warning").click()
    app.save.get_by_role("button", name="Confirm: delete Storm warning").click()
    expect(app.notice).to_have_text("Deleted Storm warning.")
    app.page.reload()
    expect(app.tickets).to_have_count(len(DEMOS))

    to_backend = [url for url in sent if url.startswith(API + "/")]
    elsewhere = [url for url in sent if not url.startswith((API + "/", URL + "/"))]
    assert elsewhere == []
    assert any("/presets" in url for url in to_backend)
    assert any("/chord-map" in url for url in to_backend)
