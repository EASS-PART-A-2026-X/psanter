"""Accounts: who is asking (authentication), and which presets they may see and
change (authorization). The rule: a guest sees the demo presets and changes nothing;
an account sees and changes exactly its own presets."""

from datetime import timedelta

import pytest
from sqlmodel import select

from app import auth
from app.models import Preset, User, UserSession
from app.seed import SEED, seed_if_empty

ACCOUNT = {"username": "Yam_333", "password": "correct horse battery"}
DEMOS = [row["name"] for row in SEED]
NEW = {"name": "Mine", "mode": "dark", "key": "A"}
SIGN_IN_FIRST = {"detail": "Sign in first"}
WRONG = {"detail": "Wrong username or password"}
NOT_FOUND = {"detail": "Preset not found"}


def names(client) -> list[str]:
    return [p["name"] for p in client.get("/presets").json()]


def accounts_named(session, username: str) -> list[User]:
    return list(session.exec(select(User).where(User.username == username)))


# --- signing up ---------------------------------------------------------------------
def test_sign_up_signs_in_and_starts_with_copies_of_the_demos(guest, session):
    seed_if_empty(session)
    r = guest.post("/auth/register", json=ACCOUNT)
    assert r.status_code == 201
    assert r.json() == {"username": "yam_333"}  # stored in lower case
    assert guest.get("/auth/me").json() == {"username": "yam_333"}
    assert names(guest) == DEMOS  # its own copies, not the shared demo rows
    [user] = accounts_named(session, "yam_333")
    owners = [p.owner_id for p in session.exec(select(Preset))]
    assert owners == [None] * 3 + [user.id] * 3  # 3 demos and 3 copies


def test_the_cookie_is_out_of_reach_of_scripts_and_other_sites(guest):
    r = guest.post("/auth/register", json=ACCOUNT)
    cookie = r.headers["set-cookie"].lower()
    assert cookie.startswith(f"{auth.COOKIE}=")
    assert "httponly" in cookie  # page JavaScript can't read it
    assert "samesite=lax" in cookie  # not sent with requests other sites start
    assert "path=/" in cookie
    assert f"max-age={30 * 24 * 60 * 60}" in cookie


def test_only_hashes_are_stored(guest, session):
    r = guest.post("/auth/register", json=ACCOUNT)
    token = r.cookies[auth.COOKIE]
    [user] = accounts_named(session, "yam_333")
    assert user.password_hash.startswith("$argon2id$")
    assert ACCOUNT["password"] not in user.password_hash
    sign_in = session.get(UserSession, auth.token_hash(token))
    assert sign_in.user_id == user.id
    assert session.get(UserSession, token) is None  # the token itself is not a key


@pytest.mark.parametrize("taken", ["Yam_333", "yam_333", "YAM_333"])
def test_a_taken_username_is_409_whatever_its_case(guest, session, taken):
    guest.post("/auth/register", json=ACCOUNT)
    r = guest.post("/auth/register", json={**ACCOUNT, "username": taken})
    assert r.status_code == 409
    assert r.json() == {"detail": "That username is taken"}
    assert len(accounts_named(session, "yam_333")) == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({**ACCOUNT, "username": "ya"}, id="username-too-short"),
        pytest.param({**ACCOUNT, "username": "y" * 31}, id="username-too-long"),
        pytest.param({**ACCOUNT, "username": "yam 333"}, id="username-with-a-space"),
        pytest.param({**ACCOUNT, "username": "yám"}, id="username-with-an-accent"),
        pytest.param({**ACCOUNT, "username": "yam@mail.com"}, id="an-email"),
        pytest.param({**ACCOUNT, "password": "1234567"}, id="password-7-characters"),
        pytest.param({**ACCOUNT, "password": "x" * 129}, id="password-129-characters"),
        pytest.param({"username": "yam_333"}, id="no-password"),
        pytest.param({**ACCOUNT, "email": "y@e.co"}, id="an-extra-field"),
    ],
)
def test_bad_sign_up_details_are_422_and_store_nothing(guest, session, body):
    before = session.exec(select(User)).all()
    assert guest.post("/auth/register", json=body).status_code == 422
    assert session.exec(select(User)).all() == before


def test_the_longest_and_shortest_allowed_values_are_accepted(guest):
    body = {"username": "y" * 30, "password": "x" * 128}
    assert guest.post("/auth/register", json=body).status_code == 201
    body = {"username": "yam", "password": "x" * 8}
    assert guest.post("/auth/register", json=body).status_code == 201


# --- signing in and out ---------------------------------------------------------------
def test_sign_in_with_the_right_password(guest):
    guest.post("/auth/register", json=ACCOUNT)
    guest.post("/auth/logout")
    r = guest.post("/auth/login", json={**ACCOUNT, "username": "YAM_333"})
    assert r.status_code == 200
    assert r.json() == {"username": "yam_333"}
    assert guest.get("/auth/me").status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {**ACCOUNT, "password": "wrong horse battery"}, id="wrong-password"
        ),
        pytest.param({**ACCOUNT, "username": "nobody"}, id="unknown-username"),
    ],
)
def test_a_failed_sign_in_never_says_which_part_was_wrong(guest, body):
    guest.post("/auth/register", json=ACCOUNT)
    guest.post("/auth/logout")
    r = guest.post("/auth/login", json=body)
    assert r.status_code == 401
    assert r.json() == WRONG
    assert auth.COOKIE not in r.cookies


def test_an_unknown_username_still_checks_a_hash(guest, monkeypatch):
    # Without this, a missing account would answer faster than a wrong password,
    # and the timing would tell which usernames exist.
    checked = []
    real_verify = auth.password_hash.verify
    monkeypatch.setattr(
        auth.password_hash,
        "verify",
        lambda password, stored: (
            checked.append(stored) or real_verify(password, stored)
        ),
    )
    guest.post("/auth/login", json={**ACCOUNT, "username": "nobody"})
    assert checked == [auth.DUMMY_HASH]


def test_spaces_in_a_password_are_part_of_it(guest):
    spaced = {**ACCOUNT, "password": "  spaced out password  "}
    guest.post("/auth/register", json=spaced)
    guest.post("/auth/logout")
    trimmed = {**spaced, "password": spaced["password"].strip()}
    assert guest.post("/auth/login", json=trimmed).status_code == 401
    assert guest.post("/auth/login", json=spaced).status_code == 200


def test_sign_out_ends_the_sign_in_on_the_server_too(guest, session):
    token = guest.post("/auth/register", json=ACCOUNT).cookies[auth.COOKIE]
    r = guest.post("/auth/logout")
    assert r.status_code == 204
    assert 'psanter_session=""' in r.headers["set-cookie"]  # the browser drops it
    assert session.get(UserSession, auth.token_hash(token)) is None
    guest.cookies.set(auth.COOKIE, token)  # a copy kept from before the sign-out
    assert guest.get("/auth/me").status_code == 401


def test_signing_out_twice_or_as_a_guest_is_harmless(guest):
    assert guest.post("/auth/logout").status_code == 204
    assert guest.post("/auth/logout").status_code == 204


def test_an_expired_sign_in_is_a_guest_and_is_removed(client, session):
    sign_in = session.exec(select(UserSession)).one()
    sign_in.expires_at = auth.utcnow() - timedelta(seconds=1)
    session.add(sign_in)
    session.commit()
    assert client.get("/auth/me").status_code == 401
    assert client.post("/presets", json=NEW).status_code == 401
    assert session.get(UserSession, sign_in.token_hash) is None


def test_an_unknown_token_is_a_guest(guest, session):
    seed_if_empty(session)
    guest.cookies.set(auth.COOKIE, "made-up")
    assert guest.get("/auth/me").json() == SIGN_IN_FIRST
    assert names(guest) == DEMOS


# --- guests: read the demos, change nothing --------------------------------------------
def test_a_guest_sees_only_the_demos_and_can_open_one(guest, client, session):
    seed_if_empty(session)
    client.post("/presets", json=NEW)  # an account's preset is not for guests
    assert names(guest) == DEMOS
    demo = guest.get("/presets").json()[0]
    assert guest.get(f"/presets/{demo['id']}").json() == demo


def test_a_guest_can_change_nothing(guest, session):
    seed_if_empty(session)
    demo_id = guest.get("/presets").json()[0]["id"]
    for r in (
        guest.post("/presets", json=NEW),
        guest.patch(f"/presets/{demo_id}", json={"density": 2}),
        guest.delete(f"/presets/{demo_id}"),
        guest.post("/presets/suggest", json={"description": "rainy night"}),
        guest.get("/auth/me"),
        guest.delete("/auth/me"),
    ):
        assert r.status_code == 401, r.request.url
        assert r.json() == SIGN_IN_FIRST
    assert names(guest) == DEMOS
    assert guest.get(f"/presets/{demo_id}").json()["density"] == SEED[0]["density"]


# --- accounts: exactly their own presets ---------------------------------------------
def test_an_account_cannot_see_or_change_another_accounts_preset(client, other):
    mine = client.post("/presets", json=NEW).json()
    for r in (
        other.get(f"/presets/{mine['id']}"),
        other.patch(f"/presets/{mine['id']}", json={"density": 2}),
        other.delete(f"/presets/{mine['id']}"),
    ):
        # 404, not 403: a stranger is not even told the id exists.
        assert r.status_code == 404
        assert r.json() == NOT_FOUND
    assert names(other) == []
    assert client.get(f"/presets/{mine['id']}").json() == mine  # untouched


def test_an_account_cannot_change_the_demos(client, session):
    seed_if_empty(session)
    demo_ids = [p.id for p in session.exec(select(Preset))]
    assert names(client) == []  # an account's list holds its own presets only
    for demo_id in demo_ids:
        assert client.get(f"/presets/{demo_id}").status_code == 404
        assert (
            client.patch(f"/presets/{demo_id}", json={"density": 2}).status_code == 404
        )
        assert client.delete(f"/presets/{demo_id}").status_code == 404
    assert {p.density for p in session.exec(select(Preset))} == {
        row["density"] for row in SEED
    }


def test_a_new_preset_belongs_to_whoever_made_it(client, other, session):
    mine = client.post("/presets", json=NEW).json()
    theirs = other.post("/presets", json={**NEW, "name": "Theirs"}).json()
    assert names(client) == ["Mine"]
    assert names(other) == ["Theirs"]
    assert (
        session.get(Preset, mine["id"]).owner_id
        != session.get(Preset, theirs["id"]).owner_id
    )


def test_an_owner_cannot_be_set_from_outside(client):
    assert client.post("/presets", json={**NEW, "owner_id": 1}).status_code == 422
    mine = client.post("/presets", json=NEW).json()
    r = client.patch(f"/presets/{mine['id']}", json={"owner_id": 99})
    assert r.status_code == 422
    assert "owner_id" not in mine  # and the reply never shows it


# --- deleting an account ---------------------------------------------------------------
def test_deleting_an_account_removes_it_its_presets_and_its_sign_ins(
    guest, other, session
):
    guest.post("/auth/register", json=ACCOUNT)
    guest.post("/presets", json=NEW)
    [yam] = accounts_named(session, "yam_333")
    gone = yam.id
    theirs = other.post("/presets", json=NEW).json()
    r = guest.delete("/auth/me")
    assert r.status_code == 204
    assert 'psanter_session=""' in r.headers["set-cookie"]
    assert accounts_named(session, "yam_333") == []
    assert session.exec(select(Preset).where(Preset.owner_id == gone)).all() == []
    sign_ins = session.exec(select(UserSession).where(UserSession.user_id == gone))
    assert sign_ins.all() == []
    assert guest.post("/auth/login", json=ACCOUNT).json() == WRONG
    assert other.get(f"/presets/{theirs['id']}").status_code == 200  # untouched
