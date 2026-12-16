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

import array
import io
import json
import math
import os
import pathlib
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
import wave
from functools import cache

import pytest
from playwright.sync_api import expect

REPO = pathlib.Path(__file__).resolve().parents[2]  # frontend/tests/ -> the repo
URL = "http://localhost:5183"
PLAY = f"{URL}/play/"  # the app; the landing page is at URL itself
API = "http://localhost:8010"
COOKIE = "psanter_session"  # the backend's sign-in cookie (backend/app/auth.py)
AI_PORT = 8012

# Runs in the page before the app. A script cannot hear, so it records what the app
# asks the browser's audio system to do, listens in on what goes to the speakers,
# and stands in for a MIDI piano.
RECORD = """
window.__audio = { contexts: [], oscillators: [], recordings: [], filters: [], gains: [], peaks: [], live: 0, loudest: 0, average: 0, tap: null };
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
  // A played recording: how long it is (the tests' stand-in recordings say their
  // note by their length), how much faster or slower it plays, and the part it
  // repeats, if any, as [from, to] in seconds.
  createBufferSource() {
    const source = super.createBufferSource();
    const record = { length: null, seconds: null, rate: null, loop: null, start: null, stops: 0, stopAt: null };
    window.__audio.recordings.push(record);
    const start = source.start.bind(source), stop = source.stop.bind(source);
    source.start = (t) => {
      record.length = source.buffer.length; record.seconds = source.buffer.duration;
      record.rate = source.playbackRate.value; record.start = t; window.__audio.live++;
      if (source.loop) record.loop = [source.loopStart, source.loopEnd];
      return start(t);
    };
    source.stop = (t) => { record.stops++; record.stopAt = t; return stop(t); };
    source.addEventListener("ended", () => { window.__audio.live--; });
    return source;
  }
  createGain() {
    const gain = super.createGain();
    window.__audio.gains.push(gain);
    return gain;
  }
  createBiquadFilter() {
    const filter = super.createBiquadFilter();
    window.__audio.filters.push(filter);
    return filter;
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


# What a preset holds unless a test says otherwise: the backend's own defaults,
# which the old add form also started from.
DEFAULTS = {
    "mode": "dreamy",
    "key": "C",
    "density": 4,
    "spread": 2,
    "velocity": 80,
    "tone": 50,
    "space": 40,
    "strum_ms": 0,
    "attack_ms": 0,
    "ring_s": 4,
    "sustain_pedal": False,
    # The synth, which most tests record: its notes are oscillators, whose pitch
    # and timing the recorder above can read.
    "instrument": "synth",
    "layer": "none",
    "layer_level": 50,
}
# Short names the tests use for the longer field names.
SHORT = {
    "strum": "strum_ms",
    "attack": "attack_ms",
    "ring": "ring_s",
    "pedal": "sustain_pedal",
}
# The radar's sliders: the first word of each one's name on the page.
SLIDERS = {
    "density": "Density",
    "spread": "Spread",
    "velocity": "Loudness",
    "tone": "Tone",
    "space": "Space",
    "strum_ms": "Strum",
    "attack_ms": "Attack",
    "ring_s": "Ring",
}
# The page writes a key as a musician does: "C♯", "E♭".
PRETTY = {"C#": "C♯", "Eb": "E♭", "F#": "F♯", "Ab": "A♭", "Bb": "B♭"}


# The demo presets a guest sees, in their order (backend/app/seed.py). The page opens
# on the first; a new account starts with its own copies of them.
DEMOS = ["The classic", "Soft rain", "Late study session", "Storm warning"]


class App:
    """The page, with short names for its parts: the Mood, Shape, Play and Save
    panels all show the one sound on the table."""

    def __init__(self, page, backend: Backend):
        self.page = page
        self.backend = backend
        self.errors: list[str] = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.hero = page.get_by_role("region", name="Mood")
        self.shape = page.get_by_role("region", name="Shape")
        self.kb = page.get_by_role("region", name="Play")
        self.save = page.get_by_role("region", name="Save")
        self.tickets = page.get_by_role("list", name="Presets").get_by_role("listitem")
        self.name = page.get_by_label("Preset name", exact=True)
        self.notice = page.locator(".notice")
        self.toast = page.locator(".toast")
        # Where the sound on the table came from: a preset's name, or "Not saved".
        self.origin = self.hero.locator(".preset-tag")
        # What a screen reader hears about the chord played last.
        self.readout = self.kb.locator(".readout > .sr-only")
        self.midi_status = self.kb.locator(".midi [role=status]")
        self.keys = self.kb.locator(".keys")
        self.held = self.kb.locator(".key[aria-pressed=true]")
        self.made = 0  # how many sounds play_sound() saved

    # --- the page ---
    def open(self, presets: int = len(DEMOS)):
        self.page.goto(PLAY)
        expect(self.tickets).to_have_count(presets)
        expect(self.keys).to_be_visible()
        return self

    def ticket(self, name: str):
        """The preset's ticket in the Save panel."""
        return self.tickets.filter(
            has=self.page.locator(
                ".p-name", has_text=re.compile(f"^{re.escape(name)}$")
            )
        )

    def load(self, name: str) -> None:
        """Click a preset's ticket: its sound goes on the table."""
        ticket = self.ticket(name)
        ticket.locator(".preset-load").click()
        expect(ticket.locator(".preset-load")).to_have_attribute("aria-current", "true")

    def play_sound(self, wait_ms: int = 400, **values) -> str:
        """Put a sound with these values on the table, as a player would: save it
        as a preset (through the API, which is quicker than shaping it by hand),
        reload the list and click its ticket. Returns its name."""
        self.made += 1
        name = f"Test sound {self.made}"
        fields = {SHORT.get(short, short): value for short, value in values.items()}
        self.backend.post({**DEFAULTS, **fields, "name": name})
        self.save.get_by_role("button", name="Reload presets").click()
        expect(self.ticket(name)).to_have_count(1)
        self.load(name)
        self.page.wait_for_timeout(wait_ms)  # the new chord map arrives
        self.focus_page()
        return name

    def slider(self, field: str):
        """One of the radar's eight points, by the field's name ("velocity")."""
        name = SLIDERS[SHORT.get(field, field)]
        return self.shape.get_by_role("slider", name=re.compile(f"^{name}:"))

    def set_number(self, field: str, value: int) -> None:
        """Move a radar point to a value with the keyboard, as a player can."""
        point = self.slider(field)
        point.focus()
        now = float(point.get_attribute("aria-valuenow"))
        steps = 0
        while now != value and steps < 300:
            point.press("ArrowUp" if now < value else "ArrowDown")
            now = float(point.get_attribute("aria-valuenow"))
            steps += 1
        assert now == value, f"{field} stopped at {now}"

    def value(self, field: str) -> float:
        return float(self.slider(field).get_attribute("aria-valuenow"))

    def mood_button(self):
        return self.hero.get_by_role("button", name=re.compile(r"^Mood: "))

    def choose_mood(self, label: str) -> None:
        """Open the mood menu and pick a mood ("Lo-fi")."""
        if self.mood_button().get_attribute("aria-expanded") != "true":
            self.mood_button().click()
        self.hero.get_by_role("radio", name=label, exact=True).click()

    def choose_key(self, key: str) -> None:
        """Click a key on the Shape panel's small piano ("C#")."""
        self.shape.get_by_role("radio", name=PRETTY.get(key, key), exact=True).click()

    def chosen_key(self) -> str:
        return self.shape.get_by_role("radio", checked=True).get_attribute("aria-label")

    def pedal(self):
        return self.shape.get_by_role("button", name="Sustain")

    def key(self, name: str):
        return self.kb.get_by_role("button", name=name, exact=True)

    def focus_page(self) -> None:
        """A click on the Play panel's heading, which does nothing, so no field or
        button has the focus. (It used to be the page's title, which is now a link
        to the landing page.) A locator's click first waits until the page is
        still, as the click on the title did."""
        self.kb.get_by_role("heading", name="Play").click()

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

    # --- what the audio system was asked to do ---
    def js(self, expression: str, argument=None):
        return self.page.evaluate(expression, argument)

    def osc_count(self) -> int:
        return self.js("window.__audio.oscillators.length")

    def notes_started(self) -> int:
        """How many notes have started, on any sound: a synth note is 3 oscillators,
        and a recorded one is one recording."""
        return self.osc_count() // 3 + self.js("window.__audio.recordings.length")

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


# --- stand-in recordings ------------------------------------------------------------
# The tests replace the instruments' recordings with short tones, quick to load, whose
# length says which instrument and note each stands for: the instrument's base + the
# note's number of samples. The strings' are 4.2 s long: a held strings note repeats
# its recording from 1 s to 4 s.
RATE = 44100
BASE = {"piano": 1000, "harp": 3000, "nylon": 5000, "steel": 7000}
BASE |= {"fret-noise": 9000, "strings": int(4.2 * RATE)}
NOTE_NAMES = ["C", "Cs", "D", "Ds", "E", "F", "Fs", "G", "Gs", "A", "As", "B"]


def file_note(file_name: str) -> int:
    """ "C4.mp3" is 60, "Fs4.mp3" is 66: the files write a sharp as "s"."""
    found = re.fullmatch(r"([A-G]s?)(\d)\.mp3", file_name)
    assert found, file_name
    return 12 * (int(found[2]) + 1) + NOTE_NAMES.index(found[1])


@cache
def stand_in(length: int) -> bytes:
    """A tone as a WAV file, `length` samples long."""
    samples = array.array("h", (int(8000 * math.sin(i / 5)) for i in range(length)))
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(samples.tobytes())
    return out.getvalue()


def serve_stand_ins(route) -> None:
    instrument, name = route.request.url.rsplit("/", 2)[1:]  # "…/harp/E1.mp3"
    # The guitars' four slides are no notes: "slide-1.mp3" counts as number 1.
    slide = re.fullmatch(r"slide-(\d)\.mp3", name)
    body = stand_in(BASE[instrument] + (int(slide[1]) if slide else file_note(name)))
    route.fulfill(status=200, content_type="audio/wav", body=body)


def which(record: dict) -> tuple[str, int, float]:
    """The instrument a played stand-in is, the note it is a recording of, and the
    note it plays: its own, moved by how much faster or slower it plays."""
    for instrument, base in sorted(BASE.items(), key=lambda pair: -pair[1]):
        if record["length"] >= base:
            recorded = record["length"] - base
            return instrument, recorded, recorded + 12 * math.log2(record["rate"])
    raise AssertionError(f"not a stand-in: {record}")


@pytest.fixture
def new_page(browser, frontend_server):
    """Make pages with the recorder installed. midi is "ok", "blocked" or "missing".
    recordings serves the instruments' recordings: stand-ins unless a test serves
    them some other way, or None for the real files. offer: let the app show its two
    notes, the arrow keys' tip 8 s after the first click and expressive mode's 20 s
    after it. Only their own tests want that: in any other test that runs long, a
    note would sit over a corner of the page.
    tour: a first visit, which starts the guided tour; in every other test this
    browser has seen it."""
    contexts = []

    def make(
        midi: str = "ok",
        recordings=serve_stand_ins,
        offer: bool = False,
        tour: bool = False,
        **options,
    ):
        context = browser.new_context(**options)
        contexts.append(context)
        page = context.new_page()
        if recordings:
            for instrument in BASE:
                page.route(f"**/{instrument}/*.mp3", recordings)
        page.add_init_script(f'window.__midiMode = "{midi}";' + RECORD)
        if not offer:
            # As if the app had shown them already (expressive.ts, KeySteps.tsx).
            page.add_init_script(
                "localStorage.setItem('psanter-expressive-offered', 'yes');"
                "localStorage.setItem('psanter-key-tip', 'seen')"
            )
        if not tour:
            page.add_init_script("localStorage.setItem('psanter-tour', 'seen')")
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


def leaving_asks(app: App) -> bool:
    """Whether the page asks the browser to check before the page goes away."""
    return app.js(
        "() => { const e = new Event('beforeunload', { cancelable: true });"
        " window.dispatchEvent(e); return e.defaultPrevented; }"
    )


@pytest.fixture
def make_app(new_page, backend):
    """Open the page, signed in: the first demo preset, the piano on its own, is on
    the table. Every recording is a stand-in, unless `recordings` serves them some
    other way (None: the real files). At the end, no page raised an error."""
    made = []

    def make(recordings=serve_stand_ins) -> App:
        page = new_page(recordings=recordings)
        made.append(App(signed_in(page, backend), backend).open())
        return made[-1]

    yield make
    for app in made:
        assert app.errors == [], "the page raised an error"


@pytest.fixture
def app(new_page, backend):
    """The page, signed in: most tests are about what an account does."""
    opened = App(signed_in(new_page(), backend), backend).open()
    yield opened
    assert opened.errors == [], "the page raised an error"
