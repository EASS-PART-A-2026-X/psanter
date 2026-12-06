"""The Harp and the Strings, and the Layer: a second sound under the first, with its
own level. Like test_piano.py, most tests serve stand-in recordings whose length says
which instrument and note each stands for (a base for each instrument + the note's
number of samples), so the tests can tell exactly which recording played. The last
ones load the real files.
#   sound: harp | strings, with the notes past each end of its range
#   strings: a held note repeats the middle of its recording, with no click
#   layer: none | another sound | the sound itself, at 10% to 100%, after a reload
#   layer recordings: loaded | still loading | failed | the real files"""

import array
import io
import math
import re
import wave
from functools import cache
from pathlib import Path

import pytest
from conftest import App, hz, peak_for, signed_in
from playwright.sync_api import expect
from test_levels import HARSHEST
from test_piano import played, wait_for_recordings
from test_record import notes_of, read_midi, saved, take

PUBLIC = Path(__file__).parents[1] / "public"
NOTE_NAMES = ["C", "Cs", "D", "Ds", "E", "F", "Fs", "G", "Gs", "A", "As", "B"]
# The notes each instrument has a recording of, as MIDI numbers (instruments.ts).
RECORDED = {
    "piano": list(range(24, 109, 3)),
    "harp": [28, 31, 35, 38, 41, 45, 48, 52, 55, 59, 62, 65, 69, 72, 76, 79, 83, 86]
    + [89, 93, 95, 98, 101],
    "strings": [30, 34, 36, 40, 43, 47, 50, 53, 57, 59, 62, 66, 69, 72, 76, 79, 83]
    + [86],
}
# A note this many semitones past the lowest or highest recording is moved an
# octave nearer.
REACH = 2
RATE = 44100
# A stand-in is its instrument's base + its note samples long. The strings' are
# 4.2 s: a held strings note repeats its recording from 1 s to 4 s.
BASE = {"piano": 1000, "harp": 3000, "strings": int(4.2 * RATE)}
C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}
LEVEL = "Layer level"
SAME = "The layer is the same as the sound, so it adds nothing."


def file_note(file_name: str) -> int:
    """ "C4.mp3" is 60, "Fs4.mp3" is 66."""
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
    body = stand_in(BASE[instrument] + file_note(name))
    route.fulfill(status=200, content_type="audio/wav", body=body)


def which(record: dict) -> tuple[str, int, float]:
    """The instrument a stand-in is, the note it is a recording of, and the note it
    plays: its own, moved by how much faster or slower it plays."""
    for instrument, base in sorted(BASE.items(), key=lambda pair: -pair[1]):
        if record["length"] >= base:
            recorded = record["length"] - base
            return instrument, recorded, recorded + 12 * math.log2(record["rate"])
    raise AssertionError(f"not a stand-in: {record}")


def expected(instrument: str, note: int) -> tuple[int, int]:
    """Where a note should come from: the note an octave nearer if it is past an end
    of the instrument's range, and the nearest recording (the lower of two as near)."""
    notes = RECORDED[instrument]
    plays = note
    while plays < notes[0] - REACH:
        plays += 12
    while plays > notes[-1] + REACH:
        plays -= 12
    return plays, min(notes, key=lambda recorded: (abs(recorded - plays), recorded))


@pytest.fixture
def make_app(new_page, backend):
    """Open the page, signed in, with this sound chosen. Every recording is a
    stand-in, unless `recordings` serves them some other way (None: the real files).
    At the end, no page raised an error."""
    made = []

    def make(sound: str = "synth", recordings=serve_stand_ins) -> App:
        page = new_page(sound=sound)
        if recordings:
            for instrument in RECORDED:
                page.route(f"**/{instrument}/*.mp3", recordings)
        made.append(App(signed_in(page, backend), backend).open())
        return made[-1]

    yield make
    for app in made:
        assert app.errors == [], "the page raised an error"


def sound_menu(app: App):
    return app.kb.get_by_label("Sound", exact=True)


def layer_menu(app: App):
    return app.kb.get_by_label("Layer", exact=True)


def level(app: App):
    return app.kb.get_by_role("slider", name=LEVEL)


def layer_status(app: App):
    return app.kb.locator(".layer-menu [role=status]")


def ready(app: App, menu: str = "sound", timeout: int = 5_000) -> None:
    """The sound's recordings, or the layer's, have loaded."""
    expect(app.kb.locator(f".{menu}-menu")).to_have_attribute(
        "data-state", "ready", timeout=timeout
    )


def choose_layer(app: App, layer: str, timeout: int = 5_000) -> None:
    layer_menu(app).select_option(layer)
    ready(app, "layer", timeout)
    app.focus_page()


def set_level(app: App, key: str, now: int) -> None:
    """Press a key on the layer's level, as a player can, and see where it went."""
    level(app).press(key)
    expect(level(app)).to_have_value(str(now))
    expect(level(app)).to_have_attribute("aria-valuetext", f"{now}%")


def held_level(app: App) -> float:
    """How loud the C major chord is while its key is held (RMS, see conftest.py)."""
    app.reset_loudest()
    app.page.keyboard.down("a")
    app.page.wait_for_timeout(600)
    loudness = app.average()
    app.page.keyboard.up("a")
    return loudness


# --- the harp and the strings ------------------------------------------------------


@pytest.mark.parametrize("instrument", ["harp", "strings"])
def test_every_note_plays_the_nearest_recording_or_comes_an_octave_nearer(
    make_app, backend, instrument
):
    app = make_app(sound=instrument)
    ready(app)
    # Dark with Spread 3 reaches C1 from C2 and C8 from C7: past both ends of the
    # harp (E1 to F7) and of the strings (F#1 to D6).
    app.play_sound(mode="dark", key="C", density=6, spread=3)
    chords = backend.get("/chord-map?mode=dark&key=C&density=6&spread=3")["chords"]
    every_note = []
    for key, pressed in (("C2", 36), ("C7", 96), ("E4", 64), ("B5", 83)):
        notes = chords[pressed - 36]["notes"]  # what the backend says it plays
        before = len(played(app))
        app.key(key).scroll_into_view_if_needed()
        app.key(key).click()
        wait_for_recordings(app, before + len(notes))
        heard = []
        for record in played(app, before):
            sound, recorded, note = which(record)
            assert sound == instrument
            assert abs(note - round(note)) < 1e-4  # a real note, not between two
            assert abs(note - recorded) < REACH + 1e-4  # tuned by 2 semitones at most
            heard.append((round(note), recorded))
        assert sorted(heard) == sorted(expected(instrument, n) for n in notes), key
        every_note += notes
    assert min(every_note) == 24 and max(every_note) == 108


def test_a_held_strings_note_repeats_the_middle_of_its_recording(make_app):
    def one_short(route):
        if route.request.url.endswith("/strings/Fs4.mp3"):
            route.fulfill(status=200, content_type="audio/wav", body=stand_in(3 * RATE))
        else:
            serve_stand_ins(route)

    app = make_app(sound="strings", recordings=one_short)
    ready(app)
    app.play_sound(**C_MAJOR, ring=10)
    app.page.keyboard.down("a")
    wait_for_recordings(app, 3)
    app.page.wait_for_timeout(300)
    c, e, g = played(app)  # C4, E4 and G4, from B3, D4 and F#4
    assert [which(r)[:2] for r in (c, e)] == [("strings", 59), ("strings", 62)]
    # While the key is held, the part from 1 s to 4 s repeats until the ring is
    # over: the attack (the shortest, 6 ms), 10 s, and 0.1 s to let it fade.
    assert c["loop"] == e["loop"] == [1, 4]
    for record in (c, e, g):
        assert record["stops"] == 1
        assert abs(record["stopAt"] - record["start"] - 10.106) < 1e-6
    # A recording too short to have that part plays once through.
    assert g["seconds"] == 3 and g["loop"] is None
    app.page.keyboard.up("a")
    assert all(r["stops"] == 2 for r in played(app))  # released: it fades out


# --- the layer ---------------------------------------------------------------------


def test_a_layer_plays_each_note_again_and_they_share_the_level(make_app):
    app = make_app()  # the synth
    app.play_sound(**C_MAJOR, velocity=100, strum=50, ring=10)
    choose_layer(app, "piano")
    before = app.peak_count()
    app.page.keyboard.down("a")
    wait_for_recordings(app, 3)
    app.page.wait_for_timeout(200)  # the strum's later notes
    # Each note twice: on the synth, and from the piano's recordings.
    assert app.notes_hz() == [hz(60), hz(64), hz(67)]
    assert [round(which(r)[2], 4) for r in played(app)] == [60, 64, 67]
    # At the same moments: the strum moves both.
    synth_starts = [o["start"] for o in app.oscs()][::3]  # 3 oscillators a note
    assert [r["start"] for r in played(app)] == pytest.approx(synth_starts)
    # Neither stops the other, although they play the same pitches.
    assert all(o["stops"] == 1 for o in app.oscs())
    assert all(r["stops"] == 1 for r in played(app))
    # At 50% the layer is half as loud as the sound. Together they are as loud as
    # the sound was alone: the squares of their levels add up to its square.
    alone = peak_for(100, 3)
    sound, layer = alone / math.sqrt(1.25), alone * 0.5 / math.sqrt(1.25)
    assert app.peaks(before) == pytest.approx([sound] * 3 + [layer] * 3)
    app.page.keyboard.up("a")
    # At 100% they are equal.
    set_level(app, "End", 100)
    app.focus_page()
    before = app.peak_count()
    app.press("a")
    assert app.peaks(before) == pytest.approx([alone / math.sqrt(2)] * 6)


def test_the_layer_has_its_own_level_kept_in_this_browser(make_app):
    app = make_app()
    expect(layer_menu(app)).to_have_value("none")  # a new visitor: no layer,
    expect(level(app)).to_have_count(0)  # and so no level
    layer_menu(app).select_option("harp")
    expect(level(app)).to_have_value("50")
    expect(level(app)).to_have_attribute("aria-valuetext", "50%")
    expect(app.kb.locator(".layer-level")).to_have_text("50%")
    # 10% to 100%, in steps of 10, with the arrow keys, Home and End.
    for key, now in (
        ("ArrowRight", 60),
        ("ArrowUp", 70),
        ("ArrowLeft", 60),
        ("End", 100),
        ("ArrowRight", 100),
        ("Home", 10),
        ("ArrowLeft", 10),
    ):
        set_level(app, key, now)
    expect(app.kb.locator(".layer-level")).to_have_text("10%")
    # A letter typed on the level plays nothing.
    level(app).press("a")
    assert app.osc_count() == 0 and played(app) == []
    for now in range(20, 80, 10):
        set_level(app, "ArrowRight", now)
    app.page.reload()
    expect(layer_menu(app)).to_have_value("harp")
    expect(level(app)).to_have_value("70")
    assert app.js("localStorage.getItem('psanter-layer')") == "harp"
    assert app.js("localStorage.getItem('psanter-layer-level')") == "70"
    layer_menu(app).select_option("none")
    expect(level(app)).to_have_count(0)


def test_the_menus_offer_four_sounds_and_the_sound_cannot_be_its_own_layer(
    make_app,
):
    app = make_app()  # the synth
    names = ["Classical piano", "Harp", "Strings", "Synth"]
    expect(sound_menu(app).locator("option")).to_have_text(names)
    expect(layer_menu(app).locator("option")).to_have_text(["None", *names])
    expect(layer_menu(app).locator("option:disabled")).to_have_text(["Synth"])
    choose_layer(app, "piano")
    expect(layer_status(app)).to_have_text("")
    # The piano becomes the sound: the layer is now the sound itself.
    sound_menu(app).select_option("piano")
    ready(app)
    expect(layer_menu(app).locator("option:disabled")).to_have_text(["Classical piano"])
    expect(layer_status(app)).to_have_text(SAME)
    app.play_sound(**C_MAJOR, velocity=100)
    before = app.peak_count()
    app.press("a")
    wait_for_recordings(app, 3)
    assert app.osc_count() == 0 and len(played(app)) == 3  # once, not twice
    assert app.peaks(before) == pytest.approx([peak_for(100, 3)] * 3)  # at full level
    # Back to the synth: the piano is a layer again.
    sound_menu(app).select_option("synth")
    expect(layer_status(app)).to_have_text("")


def test_until_the_layer_has_loaded_the_sound_plays_alone(make_app):
    held = []

    def hold_the_harp(route):
        if "/harp/" in route.request.url:
            held.append(route)
        else:
            serve_stand_ins(route)

    app = make_app(recordings=hold_the_harp)
    app.play_sound(**C_MAJOR, velocity=100)
    layer_menu(app).select_option("harp")
    expect(layer_status(app)).to_have_text("Loading the harp…")
    app.focus_page()
    before = app.peak_count()
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []  # the synth, at full level
    assert app.peaks(before) == pytest.approx([peak_for(100, 3)] * 3)
    while len(held) < len(RECORDED["harp"]):
        app.page.wait_for_timeout(50)  # every file has been asked for
    for route in held:
        serve_stand_ins(route)
    ready(app, "layer")
    expect(layer_status(app)).to_have_text("")
    app.press("a")
    wait_for_recordings(app, 3)  # the harp, as soon as it is there


def test_if_the_layer_fails_to_load_the_page_says_so_and_the_sound_plays_alone(
    make_app,
):
    def missing(route):
        if route.request.url.endswith("/harp/A4.mp3"):
            route.fulfill(status=404)
        else:
            serve_stand_ins(route)

    app = make_app(recordings=missing)
    app.play_sound(**C_MAJOR, velocity=100)
    layer_menu(app).select_option("harp")
    expect(layer_status(app)).to_have_text(
        "The harp didn't load, so there is no layer. Reload the page to try again."
    )
    app.focus_page()
    before = app.peak_count()
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []
    assert app.peaks(before) == pytest.approx([peak_for(100, 3)] * 3)


def test_a_take_with_a_layer_lists_each_note_once(make_app):
    app = make_app()
    app.play_sound(**C_MAJOR)
    choose_layer(app, "piano")
    take(app, "a")
    notes = notes_of(read_midi(saved(app, "Save MIDI")[1]))
    assert [note for note, *_ in notes] == [60, 64, 67]  # not twice each


def test_the_sound_and_its_layer_each_keep_48_notes(make_app):
    app = make_app()
    choose_layer(app, "piano")
    # 50 different notes, more than the letter keys can hold, through sound.ts as
    # the keys play them, with the longest ring: none ends by itself.
    app.js(
        """async () => {
        const sound = await import('/src/sound.ts');
        const settings = { velocity: 80, tone: 50, space: 40, strum_ms: 0,
                           attack_ms: 0, ring_s: 10 };
        for (let note = 36; note < 86; note++) sound.playChord([note], settings);
    }"""
    )
    oscillators, recordings = app.oscs(), played(app)
    assert len(oscillators) == 50 * 3 and len(recordings) == 50
    # Past 48 notes the oldest fade out fast, in the sound and in the layer alike;
    # neither part's notes count against the other's.
    faded_synth = {i // 3 for i, o in enumerate(oscillators) if o["stops"] == 2}
    faded_piano = {i for i, r in enumerate(recordings) if r["stops"] == 2}
    assert faded_synth == faded_piano == {0, 1}


# --- the real recordings -----------------------------------------------------------


@pytest.mark.parametrize("instrument", ["harp", "strings"])
def test_the_real_recordings_are_all_there_with_their_licence(instrument):
    folder = PUBLIC / instrument
    notes = sorted(file_note(p.name) for p in folder.glob("*.mp3"))
    assert notes == RECORDED[instrument]
    licence = (folder / "LICENSE-VSCO-2-CE.txt").read_text()
    assert licence.startswith("CC0 1.0 Universal")
    credit = "VSCO 2: Community Edition by Versilian Studios (Sam Gossner)"
    link = "https://versilian-studios.com/vsco-community/"
    for readme in (folder / "README.md", PUBLIC.parents[1] / "README.md"):
        text = readme.read_text()
        assert credit in text and link in text, readme  # as Versilian Studios asks


@pytest.mark.parametrize(("instrument", "longest"), [("harp", 10), ("strings", 4.5)])
def test_the_real_recordings_play_about_as_loud_as_the_synth(
    make_app, instrument, longest
):
    app = make_app(sound=instrument, recordings=None)
    ready(app, timeout=30_000)
    app.play_sound(**C_MAJOR)
    recorded = held_level(app)
    # Only the first seconds of each recording are kept: a harp note's longest ring,
    # and the strings' repeated part, which ends at 4 s.
    assert all(r["seconds"] <= longest for r in played(app))
    if instrument == "strings":
        assert all(r["loop"] == [1, 4] for r in played(app))
    app.page.wait_for_timeout(800)  # the release fades out
    sound_menu(app).select_option("synth")
    app.focus_page()
    synth = held_level(app)
    print(f"average level: {instrument} {recorded:.4f}, synth {synth:.4f}")
    assert 0.5 < recorded / synth < 2  # within 6 dB of each other


def test_layered_recordings_never_pass_the_limit(make_app):
    app = make_app(sound="strings", recordings=None)
    ready(app, timeout=30_000)
    app.play_sound(**HARSHEST)
    choose_layer(app, "piano", timeout=30_000)
    set_level(app, "End", 100)  # the layer as loud as the sound: the most at once
    app.focus_page()
    app.connect_piano()
    chords = ([60, 64], [48, 55, 60, 64, 67], [36, 43, 48, 52, 55, 60, 64, 67, 72])
    levels = [app.strike(keys, 127, wait_ms=1500) for keys in chords]
    print(f"loudest samples: {levels}")
    assert max(levels) < 1.0, levels


def test_the_strings_repeat_with_no_click(make_app):
    app = make_app(recordings=None)
    names = sorted(p.name for p in (PUBLIC / "strings").glob("*.mp3"))
    # Each real recording made ready as the page makes it, by instruments.ts.
    joins = app.js(
        """async (names) => {
        const { INSTRUMENTS, prepared } = await import('/src/instruments.ts');
        const strings = INSTRUMENTS.strings;
        const decoder = new OfflineAudioContext(2, 1, 44100);
        const joins = [];
        for (const name of names) {
            const bytes = await (await fetch(`/strings/${name}`)).arrayBuffer();
            const kept = prepared(decoder, await decoder.decodeAudioData(bytes), strings);
            const from = Math.round(strings.loop.from * 44100);
            const to = Math.round(strings.loop.to * 44100);
            const blend = Math.round(0.3 * 44100); // instruments.ts's BLEND_S
            for (let channel = 0; channel < kept.numberOfChannels; channel++) {
                const s = kept.getChannelData(channel);
                const biggestStep = (start, end) => {
                    let most = 0;
                    for (let i = start; i < end; i++)
                        most = Math.max(most, Math.abs(s[i + 1] - s[i]));
                    return most;
                };
                joins.push({
                    name,
                    seconds: kept.duration,
                    jump: Math.abs(s[to - 1] - s[from - 1]),
                    blend: biggestStep(to - blend - 1, to - 1),
                    before: biggestStep(to - 2 * blend, to - blend - 1),
                });
            }
        }
        return joins;
    }""",
        names,
    )
    assert len(joins) >= len(names)
    for join in joins:
        assert join["seconds"] >= 4, join  # long enough to have the repeated part
        # The sound just before the jump back is the sound just before the part
        # starts, so the jump lands where the sound already is: no click.
        assert join["jump"] < 1e-6, join
        # And it gets there gradually: no step in the blend is much bigger than the
        # biggest in the same length of sound before it.
        assert join["blend"] < 1.5 * join["before"], join


def test_the_layer_menu_looks_like_the_sound_menu(make_app):
    app = make_app()
    looks = """(element) => {
        const s = getComputedStyle(element);
        return [s.fontFamily, s.fontWeight, s.fontSize, s.textTransform,
                s.letterSpacing, s.borderTopWidth, s.borderTopStyle,
                s.borderTopColor, s.color, element.getBoundingClientRect().height];
    }"""
    assert layer_menu(app).evaluate(looks) == sound_menu(app).evaluate(looks)
    labels = app.kb.locator(".mini-label")
    assert labels.filter(has_text="Layer").evaluate(looks) == labels.filter(
        has_text="Sound"
    ).evaluate(looks)
    choose_layer(app, "harp")
    height = "(element) => element.getBoundingClientRect().height"
    assert level(app).evaluate(height) == sound_menu(app).evaluate(height)
