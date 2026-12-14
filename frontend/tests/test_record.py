"""The Record button: a take of what is played, saved as a WAV file or a MIDI file,
or discarded. Nothing is stored anywhere: the take lives in the page until then.

The MIDI files are read back here by a small reader written for these tests, and
the WAV files by Python's own `wave` module, as any player would read them.
"""

import array
import io
import math
import re
import wave

import pytest
from conftest import API, App, hz, leaving_asks
from playwright.sync_api import expect

CHORD = {"mode": "bright", "key": "C", "density": 3, "spread": 1, "velocity": 80}
TICKS_PER_SECOND = 960  # 480 a beat, at MIDI's usual 120 beats a minute


def recorder(app: App):
    return app.kb.get_by_role("group", name="Record what you play")


def button(app: App, name: str):
    return recorder(app).get_by_role("button", name=name, exact=True)


def status(app: App):
    return recorder(app).get_by_role("status")


def take(app: App, *letters: str, hold_ms: int = 300, after_ms: int = 100) -> None:
    """Record, press each letter key in turn, wait, then Stop."""
    button(app, "Record").click()
    expect(button(app, "Stop")).to_be_visible()
    for letter in letters:
        app.press(letter, hold_ms)
        app.page.wait_for_timeout(100)
    app.page.wait_for_timeout(after_ms)
    button(app, "Stop").click()
    expect(button(app, "Save MIDI")).to_be_visible()


def saved(app: App, name: str) -> tuple[str, bytes]:
    """Click a Save button and catch the file the browser is given."""
    with app.page.expect_download() as caught:
        button(app, name).click()
    download = caught.value
    return download.suggested_filename, download.path().read_bytes()


# --- a small MIDI file reader ------------------------------------------------------


def variable_length(data: bytes, at: int) -> tuple[int, int]:
    value = 0
    while True:
        byte = data[at]
        at += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            return value, at


def read_midi(data: bytes) -> dict:
    """The header's numbers and the one track's events, as (tick, kind, a, b)."""
    assert data[:4] == b"MThd"
    assert int.from_bytes(data[4:8]) == 6
    form, tracks, division = (int.from_bytes(data[i : i + 2]) for i in (8, 10, 12))
    assert data[14:18] == b"MTrk"
    length = int.from_bytes(data[18:22])
    track = data[22:]
    assert len(track) == length, "the track's length is its real length"
    events, tick, at = [], 0, 0
    while at < len(track):
        wait, at = variable_length(track, at)
        tick += wait
        kind = track[at]
        if kind == 0xFF:  # a meta event: type, length, bytes
            size, start = variable_length(track, at + 2)
            events.append((tick, "meta", track[at + 1], track[start : start + size]))
            at = start + size
        elif kind & 0xF0 in (0x80, 0x90):
            events.append((tick, kind & 0xF0, track[at + 1], track[at + 2]))
            at += 3
        elif kind & 0xF0 == 0xC0:
            events.append((tick, 0xC0, track[at + 1], None))
            at += 2
        else:
            raise AssertionError(f"unexpected byte {kind:#04x} at {at}")
    assert events[-1][1:3] == ("meta", 0x2F), "the track ends with end-of-track"
    return {"form": form, "tracks": tracks, "division": division, "events": events}


def notes_of(midi: dict) -> list[tuple[int, int, float, float]]:
    """Each note as (note, velocity, on, off), in seconds, in the order they start."""
    open_notes: dict[int, tuple[int, int]] = {}
    notes = []
    for tick, kind, note, velocity in midi["events"]:
        if kind == 0x90:
            assert note not in open_notes, f"{note} started twice without ending"
            open_notes[note] = (tick, velocity)
        elif kind == 0x80:
            start, strength = open_notes.pop(note)
            notes.append(
                (note, strength, start / TICKS_PER_SECOND, tick / TICKS_PER_SECOND)
            )
    assert open_notes == {}, "every note that starts also ends"
    return sorted(notes, key=lambda n: (n[2], n[0]))


# --- the button and its states -----------------------------------------------------


def test_record_then_stop_leaves_a_take_to_save_or_discard(app):
    app.play_sound(**CHORD)
    expect(button(app, "Record")).to_be_visible()
    expect(status(app)).to_have_text("")

    button(app, "Record").click()
    expect(status(app)).to_have_text("Recording")
    expect(recorder(app).locator(".take-time")).to_have_text(re.compile(r"^0:0\d$"))
    expect(button(app, "Record")).to_have_count(0)
    app.press("a", 200)
    app.page.wait_for_timeout(1200)
    expect(recorder(app).locator(".take-time")).to_have_text(re.compile(r"^0:0[1-9]$"))
    button(app, "Stop").click()

    expect(status(app)).to_have_text(
        re.compile(r"^Your take: 0:0\d, 3 notes\. Save it, or discard it\.$")
    )
    for name in ("Save audio", "Save MIDI", "Discard"):
        expect(button(app, name)).to_be_visible()
    expect(button(app, "Record")).to_have_count(0)  # one take at a time
    expect(recorder(app).locator(".take-info")).to_have_text(
        re.compile(r"^Take 0:0\d$")
    )


def test_nothing_played_means_nothing_to_save(app):
    button(app, "Record").click()
    button(app, "Stop").click()
    expect(status(app)).to_have_text("Nothing was played, so there is nothing to save.")
    expect(button(app, "Record")).to_be_visible()
    expect(button(app, "Save MIDI")).to_have_count(0)


def test_discard_forgets_the_take_and_done_follows_a_save(app):
    app.play_sound(**CHORD)
    take(app, "a")
    button(app, "Discard").click()
    expect(status(app)).to_have_text("Discarded the take.")
    expect(button(app, "Record")).to_be_visible()

    take(app, "a")
    saved(app, "Save MIDI")
    # Saved: nothing is lost by closing it now, so the button says so.
    expect(button(app, "Discard")).to_have_count(0)
    button(app, "Done").click()
    expect(status(app)).to_have_text("")
    expect(button(app, "Record")).to_be_visible()


def test_leaving_asks_first_while_a_take_could_be_lost(app):
    app.play_sound(**CHORD)
    assert not leaving_asks(app)
    button(app, "Record").click()
    assert leaving_asks(app), "while recording"
    app.press("a", 200)
    button(app, "Stop").click()
    expect(button(app, "Save MIDI")).to_be_visible()
    assert leaving_asks(app), "with a take not saved yet"
    saved(app, "Save audio")
    assert not leaving_asks(app), "once it is saved"

    # And the browser really asks: closing the tab with an unsaved take.
    button(app, "Done").click()
    take(app, "a")
    asked = []
    app.page.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    app.page.close(run_before_unload=True)
    app.page.wait_for_timeout(500)
    assert asked == ["beforeunload"]


def test_a_take_stops_by_itself_at_ten_minutes(new_page, backend):
    page = new_page()
    page.clock.install()
    app = App(page, backend).open()
    button(app, "Record").click()
    app.press("a", 200)
    page.clock.fast_forward("10:00")
    expect(status(app)).to_have_text(
        "Stopped at 10:00, the longest a take can be. Save it, or discard it."
    )
    expect(button(app, "Save MIDI")).to_be_visible()


def test_a_guest_records_and_nothing_reaches_the_backend(new_page, backend):
    app = App(new_page(), backend).open()  # not signed in
    asked = []
    app.page.on("request", lambda request: asked.append(request.url))
    take(app, "a", "s")
    saved(app, "Save MIDI")
    saved(app, "Save audio")
    assert [url for url in asked if url.startswith(API)] == []
    assert app.errors == []


def test_the_record_button_is_red_ink_and_fills_while_recording(app):
    danger = app.js(
        "getComputedStyle(document.documentElement).getPropertyValue('--danger')"
    ).strip()
    rgb = app.js(
        "c => { const s = document.createElement('span'); s.style.color = c;"
        " document.body.append(s); const v = getComputedStyle(s).color; s.remove();"
        " return v; }",
        danger,
    )
    look = "b => { const s = getComputedStyle(b); return [s.color, s.borderTopColor, s.backgroundColor]; }"
    color, border, _ = button(app, "Record").evaluate(look)
    assert color == border == rgb
    button(app, "Record").click()
    _, border, background = button(app, "Stop").evaluate(look)
    assert background == border == rgb


# --- what the files hold -------------------------------------------------------------


def test_the_midi_file_holds_the_chords_played(app):
    app.play_sound(**CHORD)
    take(app, "a", "s")
    name, data = saved(app, "Save MIDI")
    assert re.fullmatch(r"psanter-\d{4}-\d{2}-\d{2}-\d{4}\.mid", name)

    midi = read_midi(data)
    assert (midi["form"], midi["tracks"], midi["division"]) == (0, 1, 480)
    meta = {kind: value for _, what, kind, value in midi["events"] if what == "meta"}
    assert meta[0x03] == b"Psanter take"  # the track's name
    assert meta[0x51] == (500_000).to_bytes(3)  # 120 beats a minute
    assert [e for e in midi["events"] if e[1] == 0xC0] == [(0, 0xC0, 0, None)]  # piano

    notes = notes_of(midi)
    assert len(notes) == 6  # two chords of three
    # The same pitches the synth played, at the sound's velocity (a letter key).
    assert {hz(n[0]) for n in notes} == set(app.notes_hz())
    assert {n[1] for n in notes} == {80}
    first, second = notes[:3], notes[3:]
    assert len({n[2] for n in first}) == 1, "a chord's notes start together"
    for note, _, on, off in notes:
        assert 0.2 < off - on < 0.6, f"{note} lasts as long as its key was held"
    assert second[0][2] > first[0][3], "the second chord starts after the first ends"


def test_a_strum_and_the_pedal_are_in_the_timing(app):
    # Strum: each note 100 ms after the one below. Pedal: a note rings its whole
    # ring time (here 1 s) after its key is let go.
    app.play_sound(**CHORD, strum=100, ring=1, pedal=True)
    take(app, "a", hold_ms=100, after_ms=1500)
    notes = notes_of(read_midi(saved(app, "Save MIDI")[1]))
    starts = [round((n[2] - notes[0][2]) * TICKS_PER_SECOND) for n in notes]
    assert starts == [0, 96, 192]
    for _, _, on, off in notes:
        assert off - on == pytest.approx(1.006, abs=0.01)  # attack 6 ms + ring 1 s


def test_an_arpeggio_is_in_the_timing(app):
    # Strum 100 ms: each note 96 ticks after the one before, up and back down.
    app.play_sound(**CHORD, strum=100)
    app.kb.get_by_role("button", name="Arpeggio", exact=True).click()
    take(app, "a", hold_ms=100, after_ms=1000)
    notes = notes_of(read_midi(saved(app, "Save MIDI")[1]))
    assert [n[0] for n in notes] == [60, 64, 67, 64, 60]
    starts = [round((n[2] - notes[0][2]) * TICKS_PER_SECOND) for n in notes]
    assert starts == [0, 96, 192, 288, 384]


def test_the_wav_file_holds_what_was_heard(app):
    app.play_sound(**CHORD)
    button(app, "Record").click()
    for letter in "asdf":
        app.press(letter, 250)
    app.page.wait_for_timeout(300)
    button(app, "Stop").click()
    expect(button(app, "Save audio")).to_be_visible()
    minutes, seconds = re.search(r"(\d+):(\d\d)", status(app).inner_text()).groups()
    take_s = int(minutes) * 60 + int(seconds)  # whole seconds
    name, data = saved(app, "Save audio")
    assert re.fullmatch(r"psanter-\d{4}-\d{2}-\d{2}-\d{4}\.wav", name)
    with wave.open(io.BytesIO(data)) as sound:
        # Stereo, 16-bit numbers, 48,000 moments a second.
        assert (sound.getnchannels(), sound.getsampwidth()) == (2, 2)
        assert sound.getframerate() == 48_000
        seconds = sound.getnframes() / sound.getframerate()
        samples = array.array("h", sound.readframes(sound.getnframes()))
    assert take_s <= seconds < take_s + 1.5
    level = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768
    assert level > 0.005, "not silence"


def slow_decoding(app: App, ms: int) -> None:
    """Make the browser take `ms` longer to decode a recording, as a long take would."""
    app.js(
        "ms => { const real = BaseAudioContext.prototype.decodeAudioData;"
        " BaseAudioContext.prototype.decodeAudioData = function (...args) {"
        " return new Promise((wait) => setTimeout(wait, ms))"
        ".then(() => real.apply(this, args)); }; }",
        ms,
    )


def test_save_audio_waits_while_the_wav_file_is_made(app):
    app.play_sound(**CHORD)
    take(app, "a")
    slow_decoding(app, 1000)
    with app.page.expect_download() as caught:
        button(app, "Save audio").click()
        expect(status(app)).to_have_text("Making the WAV file…")
        expect(button(app, "Save audio")).to_be_disabled()  # one file, not two
    assert caught.value.suggested_filename.endswith(".wav")
    expect(status(app)).to_have_text(re.compile(r"^Saved psanter-.*\.wav\.$"))
    expect(button(app, "Save audio")).to_be_enabled()


def test_discard_while_the_wav_file_is_made_stays_discarded(app):
    app.play_sound(**CHORD)
    take(app, "a")
    slow_decoding(app, 1000)
    with app.page.expect_download():
        button(app, "Save audio").click()
        button(app, "Discard").click()
    # The file asked for still arrives, but the take doesn't come back.
    expect(button(app, "Record")).to_be_visible()
    expect(button(app, "Save MIDI")).to_have_count(0)


def test_a_wav_file_the_browser_cant_make(app):
    app.play_sound(**CHORD)
    take(app, "a")
    app.js(
        "() => { BaseAudioContext.prototype.decodeAudioData = () =>"
        " Promise.reject(new DOMException('cannot decode', 'EncodingError')); }"
    )
    downloads = []
    app.page.on("download", lambda download: downloads.append(download))
    button(app, "Save audio").click()
    expect(status(app)).to_have_text(
        "This browser couldn't make the WAV file. Save MIDI still works."
    )
    assert downloads == []
    assert leaving_asks(app), "the take is still not saved"
    name, _ = saved(app, "Save MIDI")
    assert name.endswith(".mid")
    assert app.errors == []


# --- the MIDI writer itself, against the examples in the MIDI standard ----------------


def writer(app: App, expression: str):
    return app.js(
        f"async () => {{ const m = await import('/src/recorder.ts'); return {expression}; }}"
    )


def test_numbers_are_written_as_the_midi_standard_shows(app):
    examples = {
        0x00: "00",
        0x40: "40",
        0x7F: "7f",
        0x80: "8100",
        0x2000: "c000",
        0x3FFF: "ff7f",
        0x4000: "818000",
        0x100000: "c08000",
        0x1FFFFF: "ffff7f",
        0x200000: "81808000",
        0x0FFFFFFF: "ffffff7f",
    }
    for value, written in examples.items():
        assert bytes(writer(app, f"m.variableLength({value})")).hex() == written


def test_one_note_makes_exactly_these_bytes(app):
    data = bytes(
        writer(
            app,
            "Array.from(m.midiFile([{ note: 60, velocity: 100, on: 0, off: 0.5 }], 't'))",
        )
    )
    assert data.hex(" ") == (
        "4d 54 68 64 00 00 00 06 00 00 00 01 01 e0 "  # MThd: format 0, 1 track, 480
        "4d 54 72 6b 00 00 00 1c "  # MTrk, 28 bytes
        "00 ff 03 01 74 "  # name "t"
        "00 ff 51 03 07 a1 20 "  # tempo 500,000 µs a beat
        "00 c0 00 "  # the grand piano
        "00 90 3c 64 "  # C4 starts, strength 100
        "83 60 80 3c 00 "  # 480 ticks later it ends
        "00 ff 2f 00"  # the end
    )


def test_two_moments_of_sound_make_exactly_these_bytes(app):
    # Two channels, two moments. Left: 0, then 2 (too loud, so cut at the edge).
    # Right: -1, then 0.5.
    data = bytes(
        writer(
            app,
            "Array.from(m.wavFile([Float32Array.of(0, 2), Float32Array.of(-1, 0.5)], 8000))",
        )
    )
    assert (
        data.hex(" ")
        == (
            "52 49 46 46 2c 00 00 00 57 41 56 45 "  # RIFF, 44 more bytes, WAVE
            "66 6d 74 20 10 00 00 00 01 00 02 00 "  # fmt, 16 bytes: plain numbers, 2 channels
            "40 1f 00 00 00 7d 00 00 04 00 10 00 "  # 8000 a second, 32000 bytes a second,
            # 4 bytes a moment, 16 bits a sample
            "64 61 74 61 08 00 00 00 "  # data, 8 bytes
            "00 00 00 80 "  # 0 and -1 become 0 and -32768
            "ff 7f 00 40"  # 2 (cut to 1) and 0.5 become 32767 and 16384
        )
    )


def test_a_key_struck_again_ends_before_it_starts_again(app):
    notes = notes_of(
        read_midi(
            bytes(
                writer(
                    app,
                    "Array.from(m.midiFile([{ note: 60, velocity: 90, on: 0.5, off: 1 },"
                    " { note: 60, velocity: 90, on: 0, off: 0.5 }], 'x'))",
                )
            )
        )
    )
    assert notes == [(60, 90, 0.0, 0.5), (60, 90, 0.5, 1.0)]
