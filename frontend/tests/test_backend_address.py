"""VITE_BACKEND_URL written in ways people get wrong. Each test starts its own
frontend with that setting on port 5184, and a backend on 8011 that allows it."""

import os
import subprocess
from urllib.parse import urlsplit

import pytest
from conftest import (
    DEMOS,
    VITE,
    Backend,
    answers,
    make_sure_free,
    start_server,
    wait_until,
)
from playwright.sync_api import expect

PAGE = "http://localhost:5184"
APP = f"{PAGE}/play/"  # the app on that frontend


@pytest.fixture
def frontend_with():
    started = []

    def start(backend_url: str):
        make_sure_free(5184)
        process = start_server(
            [str(VITE), "--host", "127.0.0.1", "--port", "5184"],
            cwd=VITE.parents[2],
            env={**os.environ, "VITE_BACKEND_URL": backend_url},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
        started.append(process)
        wait_until(
            lambda: answers(PAGE), "the second frontend to start", process=process
        )

    yield start
    for process in started:
        process.terminate()
        process.wait(timeout=10)
    if started:
        wait_until(lambda: not answers(PAGE), "the second frontend to stop")


def save_alert(page):
    """The Save panel's alert: the Play panel shows the same problem."""
    return page.get_by_role("region", name="Save").get_by_role("alert").locator("span")


@pytest.fixture
def backend_8011(tmp_path_factory):
    server = Backend(tmp_path_factory.mktemp("backend"), port=8011, origin=PAGE)
    yield server
    server.stop()


def test_a_slash_at_the_end_of_the_address_still_works(
    new_page, frontend_with, backend_8011
):
    frontend_with("http://localhost:8011/")
    page = new_page()
    page.goto(APP)
    expect(page.locator("ul.tickets > li")).to_have_count(len(DEMOS))


def test_an_address_without_http_says_it_cannot_reach(
    new_page, frontend_with, backend_8011
):
    frontend_with("localhost:8011")
    page = new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(APP)
    expect(save_alert(page)).to_have_text(
        "Can't reach the backend at localhost:8011. Start it (uv run fastapi dev in "
        "backend/), then try again."
    )
    assert errors == []


def test_an_address_that_is_not_the_backend_is_named(
    new_page, frontend_with, backend_8011
):
    frontend_with("http://localhost:5184")  # the frontend itself, by mistake
    page = new_page()
    page.goto(APP)
    expect(save_alert(page)).to_have_text(
        "The service at http://localhost:5184 did not answer like the Psanter backend. "
        "Check VITE_BACKEND_URL in frontend/.env."
    )


# In Docker the page is built with VITE_BACKEND_URL=/api, and its own server (nginx)
# forwards /api/... to the backend. Here Playwright plays that server's part.
NGINX_DOWN_PAGE = "<html><body><h1>502 Bad Gateway</h1>nginx</body></html>"


def through_the_pages_server(backend: Backend):
    def forward(route):
        path = urlsplit(route.request.url)
        url = (
            backend.api
            + path.path.removeprefix("/api")
            + (f"?{path.query}" if path.query else "")
        )
        route.fulfill(response=route.fetch(url=url))

    return forward


def is_api(url: str) -> bool:
    return urlsplit(url).path.startswith("/api/")


def test_behind_the_pages_own_server_both_addresses_work(
    new_page, frontend_with, backend_8011
):
    frontend_with("/api")
    for address in (PAGE, "http://127.0.0.1:5184"):  # one origin: no CORS to refuse
        page = new_page()
        page.route(is_api, through_the_pages_server(backend_8011))
        page.goto(f"{address}/play/")
        expect(page.locator("ul.tickets > li")).to_have_count(len(DEMOS))
        expect(page.locator(".keys")).to_be_visible()  # the chord map arrived too
        expect(page.get_by_role("alert")).to_have_count(0)
        # The test backend stops when the test ends. Close the page first, so no
        # request it still makes can reach a backend that is gone.
        page.close()


def test_behind_the_pages_own_server_a_stopped_backend_names_docker_compose(
    new_page, frontend_with, backend_8011
):
    frontend_with("/api")
    page = new_page()
    page.route(
        is_api,
        lambda route: route.fulfill(
            status=502, body=NGINX_DOWN_PAGE, content_type="text/html"
        ),
    )
    page.goto(APP)
    expect(save_alert(page)).to_have_text(
        "The backend is not answering (error 502). Start it (docker compose up), then "
        "try again."
    )


def test_behind_the_pages_own_server_127_0_0_1_is_not_called_the_wrong_address(
    new_page, frontend_with, backend_8011
):
    # Without a proxy, 127.0.0.1 is another origin the backend refuses. With one, a
    # call that fails means the page's own server is gone: start it.
    frontend_with("/api")
    page = new_page()
    page.route(is_api, lambda route: route.abort())
    page.goto("http://127.0.0.1:5184/play/")
    expect(save_alert(page)).to_have_text(
        "Can't reach the backend at /api. Start it (docker compose up), then try again."
    )
