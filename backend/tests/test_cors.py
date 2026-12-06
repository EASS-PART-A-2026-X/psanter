# The frontend's JavaScript runs in the browser, on another origin (scheme + host +
# port) than the backend. The browser only lets it read a reply that names its origin.
#   origin: the frontend's | another site's | none (curl)
#   request: a plain GET | a preflight (OPTIONS, sent before PATCH, DELETE or JSON)
#   reply: a success | an error the frontend must still be able to read (422, 404)
from app.main import FRONTEND_ORIGIN

OTHER_SITE = "http://localhost:5174"  # same host, another port: a different origin
ALLOW_ORIGIN = "access-control-allow-origin"


def preflight(client, origin: str, method: str):
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "content-type",
    }
    return client.options("/presets/1", headers=headers)


def test_default_origin_is_the_vite_dev_server():
    assert FRONTEND_ORIGIN == "http://localhost:5173"


def test_frontend_origin_is_named_in_the_reply(client):
    r = client.get("/presets", headers={"Origin": FRONTEND_ORIGIN})
    assert r.status_code == 200
    assert r.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN


def test_another_origin_is_not_named(client):
    # CORS is a browser rule, not a login: the reply is still sent, but a browser
    # on that site refuses to hand it to the page's JavaScript.
    r = client.get("/presets", headers={"Origin": OTHER_SITE})
    assert r.status_code == 200
    assert ALLOW_ORIGIN not in r.headers


def test_no_origin_means_no_cors_header(client):
    assert ALLOW_ORIGIN not in client.get("/presets").headers


def test_preflight_allows_every_method_the_frontend_uses(client):
    for method in ("GET", "POST", "PATCH", "DELETE"):
        r = preflight(client, FRONTEND_ORIGIN, method)
        assert r.status_code == 200, method
        assert r.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN
        assert method in r.headers["access-control-allow-methods"]
        assert "content-type" in r.headers["access-control-allow-headers"].lower()


def test_preflight_refuses_a_method_the_api_does_not_have(client):
    assert preflight(client, FRONTEND_ORIGIN, "PUT").status_code == 400


def test_preflight_from_another_origin_is_refused(client):
    r = preflight(client, OTHER_SITE, "PATCH")
    assert r.status_code == 400
    assert ALLOW_ORIGIN not in r.headers


def test_error_replies_can_be_read_by_the_frontend(client):
    headers = {"Origin": FRONTEND_ORIGIN}
    invalid = client.post("/presets", json={"name": ""}, headers=headers)
    assert invalid.status_code == 422
    assert invalid.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN
    missing = client.get("/presets/999", headers=headers)
    assert missing.status_code == 404
    assert missing.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN


def test_the_frontend_can_read_how_long_to_wait_after_too_many_sign_ins(guest):
    # Without Access-Control-Expose-Headers, the page's JavaScript gets null for
    # Retry-After, though the header is there.
    body = {"username": "nobody", "password": "wrong horse battery"}
    headers = {"Origin": FRONTEND_ORIGIN}
    for _ in range(5):
        guest.post("/auth/login", json=body, headers=headers)
    r = guest.post("/auth/login", json=body, headers=headers)
    assert r.status_code == 429
    assert r.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN
    assert r.headers["access-control-expose-headers"] == "Retry-After"
    assert r.headers["retry-after"]


def test_only_the_frontend_may_send_the_sign_in_cookie(client):
    # Development: the page (5173) and the API (8000) are two origins, so the browser
    # sends the cookie only if the reply allows credentials, and for one origin.
    r = client.get("/presets", headers={"Origin": FRONTEND_ORIGIN})
    assert r.headers["access-control-allow-credentials"] == "true"
    assert r.headers[ALLOW_ORIGIN] == FRONTEND_ORIGIN  # never "*" with credentials
    r = client.get("/presets", headers={"Origin": OTHER_SITE})
    assert ALLOW_ORIGIN not in r.headers
