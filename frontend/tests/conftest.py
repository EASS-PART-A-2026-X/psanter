"""Browser tests for Psanter: a real browser, the real frontend, the real backend
and a real database. From frontend/, after npm ci and uv run playwright install
chromium:

    uv run pytest

The tests start their own servers on ports 5183 and 8010 (and 5184 and 8011 for
test_backend_address.py), so servers you run yourself on 5173 and 8000 are left
alone, and each test gets a new, empty database with the three demo presets.
Tests that need the AI service start it on port 8012 with the built-in fake model
(no key, no network, no cost); in every other test nothing answers there, as if it
were stopped. Those five ports must be free: the run checks them first.
"""

import json
import os
import pathlib
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request

import pytest
from playwright.sync_api import expect

REPO = pathlib.Path(__file__).resolve().parents[2]  # frontend/tests/ -> the repo
URL = "http://localhost:5183"
API = "http://localhost:8010"
COOKIE = "psanter_session"  # the backend's sign-in cookie (backend/app/auth.py)
AI_PORT = 8012

# Runs in the page before the app. A script cannot hear, so it records what the app
# asks the browser's audio system to do, listens in on what goes to the speakers,
# and stands in for a MIDI piano.
RECORD = """
window.__audio = { contexts: [], oscillators: [], peaks: [], live: 0, loudest: 0, average: 0, tap: null };
const Original = window.AudioContext;
window.AudioContext = class extends Original {
  constructor(...args) { super(...args); window.__audio.contexts.push(this); }
  createOscillator() {
    const osc = super.createOscillator();
    const record = { freq: null, start: null, now: null, stops: 0, lastStop: null, stopAt: null };
    window.__audio.oscillators.push(record);
    const start = osc.start.bind(osc), stop = osc.stop.bind(osc);
    osc.start = (t) => { record.freq = osc.frequency.value; record.start = t; record.now = this.currentTime; window.__audio.live++; return start(t); };
    osc.stop = (t) => { record.stops++; record.lastStop = t - this.currentTime; record.stopAt = t; return stop(t); };
    osc.addEventListener("ended", () => { window.__audio.live--; });
    return osc;
  }
};
const ramp = AudioParam.prototype.linearRampToValueAtTime;
// The first ramp on a gain is the note's planned peak. Later ones belong to a fade.
AudioParam.prototype.linearRampToValueAtTime = function (value, t) {
  if (!this.__seen) { this.__seen = true; window.__audio.peaks.push(value); }
  return ramp.call(this, value, t);
};
const connect = AudioNode.prototype.connect;
AudioNode.prototype.connect = function (dest, ...rest) {
  if (dest === this.context.destination && !window.__audio.tap) {
    window.__audio.tap = this.context.createAnalyser(); window.__audio.tap.fftSize = 2048;
    connect.call(this, window.__audio.tap);
  }
  return connect.call(this, dest, ...rest);
};
setInterval(() => {
  const tap = window.__audio.tap; if (!tap) return;
  const samples = new Float32Array(2048); tap.getFloatTimeDomainData(samples);
  let sum = 0;
  for (const x of samples) {
    if (Math.abs(x) > window.__audio.loudest) window.__audio.loudest = Math.abs(x);
    sum += x * x;
  }
  // The average level (RMS) of these 43 ms: closer to what the ear hears as loud.
  const average = Math.sqrt(sum / samples.length);
  if (average > window.__audio.average) window.__audio.average = average;
}, 8);

window.__midi = { inputs: new Map(), access: null, mode: "ok" };
if (window.__midiMode !== "missing") {
  navigator.requestMIDIAccess = async () => {
    if (window.__midiMode === "blocked") throw new DOMException("no", "SecurityError");
    window.__midi.access = { inputs: window.__midi.inputs, onstatechange: null };
    return window.__midi.access;
  };
} else {
  delete Navigator.prototype.requestMIDIAccess;
}
window.__midi.plug = (name) => {
  window.__midi.inputs.set(name, { name, onmidimessage: null });
  if (window.__midi.access && window.__midi.access.onstatechange) window.__midi.access.onstatechange({});
};
window.__midi.unplug = (name) => {
  window.__midi.inputs.delete(name);
  if (window.__midi.access && window.__midi.access.onstatechange) window.__midi.access.onstatechange({});
};
window.__midi.send = (name, bytes) => {
  const input = window.__midi.inputs.get(name);
  if (input && input.onmidimessage) { input.onmidimessage({ data: new Uint8Array(bytes) }); return true; }
  return false;
};
"""


def answers(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1):
            return True
    except urllib.error.HTTPError as reply:  # a reply, even an error, is an answer
        reply.close()
        return True
    except OSError:
        return False


def wait_until(condition, what: str, seconds: float = 30, process=None) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if condition():
            return
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"{what} failed: the program exited")
        time.sleep(0.1)
    raise RuntimeError(f"timed out waiting for {what}")


def port_taken(port: int) -> bool:
    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except OSError:
        return False


# The ports the tests start their servers on.
PORTS = (5183, 8010, 5184, 8011, AI_PORT)


def port_in_use(port: int) -> str:
    return (
        f"Port {port} is already in use, and the tests need it. "
        f"See which program has it with: ss -ltnp | grep :{port} "
        "Stop that program, then run the tests again."
    )


def make_sure_free(port: int) -> None:
    """Never start a server on a port another program has: the tests would talk to
    that program instead. The run checks every port first; this is for a port
    taken while it runs."""
    if port_taken(port):
        raise RuntimeError(port_in_use(port))


# Every server the tests start. Each fixture stops its own; this list lets the end
# of the run stop any that are left, for example after Ctrl+C.
STARTED: list[subprocess.Popen] = []


def start_server(command: list[str], **options) -> subprocess.Popen:
    process = subprocess.Popen(command, **options)
    STARTED.append(process)
    return process


def pytest_sessionfinish():
    for process in STARTED:
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=10)


class Backend:
    """The real backend on its own port, with its own new database."""

    def __init__(self, folder: pathlib.Path, port: int = 8010, origin: str = URL):
        self.port, self.origin, self.api = port, origin, f"http://localhost:{port}"
        self.database = folder / "app.db"
        self.log = folder / "backend.log"
        self.process: subprocess.Popen | None = None
        self.start()

    def start(self) -> None:
        make_sure_free(self.port)
        env = {
            **os.environ,
            "DATABASE_URL": f"sqlite:///{self.database}",
            "FRONTEND_ORIGIN": self.origin,
            "AI_SERVICE_URL": f"http://localhost:{AI_PORT}",
        }
        # The server gets its own copy of the log file, so ours can close at once.
        with self.log.open("a") as log:
            self.process = start_server(
                [
                    str(BACKEND_PYTHON.parent / "fastapi"),
                    "run",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(self.port),
                ],
                cwd=REPO / "backend",
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        wait_until(self.is_up, "the backend to start", process=self.process)

    def is_up(self) -> bool:
        """True once this backend answers /health as the Psanter backend does."""
        try:
            with urllib.request.urlopen(f"{self.api}/health", timeout=1) as reply:
                return json.load(reply) == {"status": "ok"}
        except urllib.error.HTTPError as reply:
            reply.close()
            return False
        except OSError, ValueError:
            return False

    def stop(self) -> None:
        if self.process is None:
            return
        self.process.terminate()
        self.process.wait(timeout=10)
        self.process = None
        # The server finishes requests that were under way: wait until it is gone.
        wait_until(lambda: not answers(f"{self.api}/health"), "the backend to stop")

    # The account these helpers act as, once sign_up() made one; a guest before.
    token: str | None = None

    def call(self, method: str, path: str, body: dict | None = None):
        """One request to the backend, with the account's cookie if there is one."""
        headers = {"Content-Type": "application/json"} if body is not None else {}
        if self.token:
            headers["Cookie"] = f"{COOKIE}={self.token}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.api + path, data, headers, method=method)
        return urllib.request.urlopen(request)

    def sign_up(self, username: str = "tester", password: str = "tester-password"):
        """A new account, which starts with its own copies of the 3 demo presets.
        Returns its sign-in token, for the browser's cookie too."""
        with self.call(
            "POST", "/auth/register", {"username": username, "password": password}
        ) as reply:
            cookie = reply.headers["Set-Cookie"].split(";")[0]  # "name=value"
        self.token = cookie.split("=", 1)[1]
        return self.token

    def get(self, path: str = "/presets?limit=100"):
        with self.call("GET", path) as reply:
            return json.load(reply)

    def presets(self) -> list[dict]:
        return self.get("/presets?limit=100") + self.get(
            "/presets?offset=100&limit=100"
        )

    def post(self, body: dict) -> dict:
        with self.call("POST", "/presets", body) as reply:
            return json.load(reply)

    def delete(self, preset_id: int) -> None:
        with self.call("DELETE", f"/presets/{preset_id}"):
            pass

    def preset_id(self, name: str) -> int:
        """The id of the account's preset with this name."""
        [preset_id] = [p["id"] for p in self.presets() if p["name"] == name]
        return preset_id

    def requests(self, containing: str) -> list[str]:
        return [
            line for line in self.log.read_text().splitlines() if containing in line
        ]


BACKEND_PYTHON = REPO / "backend" / ".venv" / "bin" / "python"
AI_SERVICE_FASTAPI = REPO / "ai-service" / ".venv" / "bin" / "fastapi"
VITE = REPO / "frontend" / "node_modules" / ".bin" / "vite"


@pytest.fixture(scope="session", autouse=True)
def tools_ready():
    """The backend's packages and the frontend's packages, before any test."""
    # uv sync creates backend/.venv from uv.lock if it is missing; quick if not.
    # --inexact: it adds what is missing and never removes a package you added.
    for service in ("backend", "ai-service"):
        subprocess.run(
            ["uv", "sync", "--locked", "--inexact"], cwd=REPO / service, check=True
        )
    if not VITE.exists():
        pytest.exit(
            "The frontend's packages are missing: run npm ci in frontend/ first."
        )
    for port in PORTS:  # one clear sentence, instead of an error in every test
        if port_taken(port):
            pytest.exit(port_in_use(port), returncode=1)


@pytest.fixture(scope="session")
def frontend_server():
    make_sure_free(5183)
    env = {**os.environ, "VITE_BACKEND_URL": API}
    process = start_server(
        # 127.0.0.1, not "localhost": on some machines (GitHub's Ubuntu) localhost
        # means IPv6 ::1 first, and Vite would listen there only.
        [str(VITE), "--host", "127.0.0.1", "--port", "5183"],
        cwd=REPO / "frontend",
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    wait_until(lambda: answers(URL), "the frontend to start", process=process)
    yield URL
    process.terminate()
    process.wait(timeout=10)


@pytest.fixture
def backend(tmp_path_factory):
    # tmp_path_factory, not tmp_path: pytest's tmp_path fails in its own clean-up
    # when a run is stopped with Ctrl+C, and prints a long error.
    server = Backend(tmp_path_factory.mktemp("backend"))
    yield server
    server.stop()


@pytest.fixture
def ai_service(tmp_path_factory):
    """The real AI service, with Pydantic AI's TestModel: it always answers with
    the smallest valid preset, named "a"."""
    make_sure_free(AI_PORT)
    env = {
        **os.environ,
        "AI_MODEL": "test",  # never a real model, whatever your shell has set
        "PYDANTIC_AI_NO_BANNER": "1",
    }
    log = tmp_path_factory.mktemp("ai-service") / "ai-service.log"
    with log.open("a") as output:
        process = start_server(
            [
                str(AI_SERVICE_FASTAPI),
                "run",
                "--host",
                "127.0.0.1",
                "--port",
                str(AI_PORT),
            ],
            cwd=REPO / "ai-service",
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    health = f"http://localhost:{AI_PORT}/health"
    wait_until(lambda: answers(health), "the AI service to start", process=process)
    yield
    process.terminate()
    process.wait(timeout=10)
    wait_until(lambda: not answers(health), "the AI service to stop")


# The browser comes from pytest-playwright's `browser` fixture: the Chromium that
# uv run playwright install chromium downloaded, or Chrome with --browser-channel.


class App:
    """The page, with short names for its parts."""

    def __init__(self, page, backend: Backend):
        self.page = page
        self.backend = backend
        self.errors: list[str] = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.kb = page.get_by_role("region", name="Keyboard")
        self.add = page.get_by_role("region", name="Add a preset")
        self.items = page.locator("ul.presets > li")
        self.notice = page.locator(".notice")
        self.readout = self.kb.locator(".readout")
        self.strength = self.kb.locator(".strength")
        self.midi_status = self.kb.locator(".midi [role=status]")
        self.keys = self.kb.locator(".keys")
        self.held = self.kb.locator(".key[aria-pressed=true]")

    # --- the page ---
    def open(self, presets: int = 3):
        self.page.goto(URL)
        expect(self.items).to_have_count(presets)
        expect(self.keys).to_be_visible()
        return self

    def row(self, name: str):
        row = self.items.filter(has_text=name)
        if row.locator("details").get_attribute("open") is None:
            row.locator("summary").click()
        return row

    def field(self, form, name: str):
        return form.get_by_label(name, exact=True)

    def fill(self, form, name: str, value) -> None:
        """Type a value and leave the field, as a person does."""
        field = self.field(form, name)
        field.fill(str(value))
        field.blur()

    def force(self, form, name: str, value) -> None:
        """Put a value in a field from a script: no typing and no leaving, so the
        form's own correction never runs."""
        self.field(form, name).evaluate(
            # React only notices a change made through the input's own setter.
            "(e, v) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, v);"
            " e.dispatchEvent(new Event('input', {bubbles: true})); }",
            str(value),
        )

    def correction(self, form, name: str) -> str:
        box = self.field(form, name).locator("xpath=..").locator("small.corrected")
        return box.inner_text() if box.count() else ""

    def key(self, name: str):
        return self.kb.get_by_role("button", name=name, exact=True)

    def focus_page(self) -> None:
        self.page.locator("h1").click()

    def press(self, letter: str, hold_ms: int = 0) -> None:
        self.page.keyboard.down(letter)
        if hold_ms:
            self.page.wait_for_timeout(hold_ms)
        self.page.keyboard.up(letter)

    def key_event(self, kind: str, code: str, key: str) -> None:
        """A key press as another keyboard layout would send it."""
        self.page.evaluate(
            "([kind, code, key]) => window.dispatchEvent(new KeyboardEvent(kind, {code, key, bubbles: true}))",
            [kind, code, key],
        )

    def play_draft(self, wait_ms: int = 400, **values) -> None:
        """Put the add form on the keyboard with these values."""
        names = {
            "mode": "Mode",
            "key": "Key",
            "density": "Density",
            "spread": "Spread",
            "velocity": "Velocity",
            "tone": "Tone",
            "space": "Space",
            "strum": "Strum (ms)",
            "attack": "Attack (ms)",
            "ring": "Ring (s)",
        }
        for short, value in values.items():
            if short in ("mode", "key"):
                self.field(self.add, names[short]).select_option(value)
            elif short == "pedal":
                box = self.field(self.add, "Sustain pedal")
                box.check() if value else box.uncheck()
            else:
                self.fill(self.add, names[short], value)
        button = self.add.get_by_role("button", name="Play on the keyboard")
        if button.count():
            button.click()
        self.page.wait_for_timeout(wait_ms)
        self.focus_page()

    # --- what the audio system was asked to do ---
    def js(self, expression: str, argument=None):
        return self.page.evaluate(expression, argument)

    def osc_count(self) -> int:
        return self.js("window.__audio.oscillators.length")

    def oscs(self, since: int = 0) -> list[dict]:
        return self.js("n => window.__audio.oscillators.slice(n)", since)

    def notes_hz(self, since: int = 0) -> list[float]:
        """The pitches started, without the copy an octave up that each note has."""
        all_hz = sorted({round(o["freq"], 1) for o in self.oscs(since)})
        return [f for f in all_hz if not any(abs(f - 2 * g) < 0.2 for g in all_hz)]

    def peak_count(self) -> int:
        return self.js("window.__audio.peaks.length")

    def peaks(self, since: int = 0) -> list[float]:
        return self.js("n => window.__audio.peaks.slice(n)", since)

    def alive(self) -> int:
        return self.js("window.__audio.live")

    def reset_loudest(self) -> None:
        self.js("window.__audio.loudest = 0; window.__audio.average = 0")

    def loudest(self) -> float:
        """The highest single sample since the reset."""
        return self.js("window.__audio.loudest")

    def average(self) -> float:
        """The highest average level (RMS over 43 ms) since the reset."""
        return self.js("window.__audio.average")

    # --- the pretend MIDI piano ---
    def connect_piano(self, name: str = "Test Piano") -> None:
        self.js("n => window.__midi.plug(n)", name)
        self.kb.get_by_role("button", name="Connect a MIDI piano").click()
        expect(self.midi_status).to_have_text(f"Connected: {name}")

    def send(self, *message: int, piano: str = "Test Piano") -> bool:
        return self.js("([n, b]) => window.__midi.send(n, b)", [piano, list(message)])

    def strike(
        self, notes, strength: int, hold_ms: int = 150, wait_ms: int = 700
    ) -> float:
        """Play keys together on the piano; returns the loudest sample that followed."""
        self.reset_loudest()
        for note in notes:
            self.send(0x90, note, strength)
        self.page.wait_for_timeout(hold_ms)
        for note in notes:
            self.send(0x80, note, 0)
        self.page.wait_for_timeout(wait_ms)
        return self.loudest()


# The header's account button: "Sign in" for a guest, the username when signed in.
ACCOUNT_BUTTON = re.compile(r"^(Sign in or create an account|Account: .+)$")


def open_account(page):
    """The account panel under the header's account button, opened if it is closed."""
    panel = page.get_by_role("region", name="Account")
    if not panel.is_visible():
        page.get_by_role("banner").get_by_role("button", name=ACCOUNT_BUTTON).click()
    expect(panel).to_be_visible()
    return panel


def started_after_the_first(app) -> list[float]:
    """When each note of the chord starts, in seconds after the first one. Measured
    from the chord's own first note, so a busy computer, whose clock moves on
    while the page builds the chord, can't shift the numbers."""
    starts = [o["start"] for o in app.oscs()]
    return sorted({round(start - min(starts), 6) for start in starts})


def hz(note: int) -> float:
    return round(440 * 2 ** ((note - 69) / 12), 1)


def peak_for(velocity: float, notes: int = 1) -> float:
    """The peak level sound.ts gives one note of a chord at this velocity."""
    return (velocity / 127) ** 1.4 * 0.22 / notes**0.5


@pytest.fixture
def new_page(browser, frontend_server):
    """Make pages with the recorder installed. midi is "ok", "blocked" or "missing"."""
    contexts = []

    def make(midi: str = "ok"):
        context = browser.new_context()
        contexts.append(context)
        page = context.new_page()
        page.add_init_script(f'window.__midiMode = "{midi}";' + RECORD)
        return page

    yield make
    for context in contexts:
        context.close()


def signed_in(page, backend: Backend):
    """Sign up through the API and give the browser the same cookie, so the page
    opens signed in, with the account's own copies of the 3 demo presets."""
    token = backend.sign_up()
    page.context.add_cookies([{"name": COOKIE, "value": token, "url": backend.api}])
    return page


@pytest.fixture
def app(new_page, backend):
    """The page, signed in: most tests are about what an account does."""
    opened = App(signed_in(new_page(), backend), backend).open()
    yield opened
    assert opened.errors == [], "the page raised an error"
