"""The arpeggio: a switch in the Play panel, or the B key, makes the strum go up the
chord and back down, its notes as far apart as Strum sets. At Strum 0 there is no
strum, so there is no arpeggio either: the switch is greyed out. The choice belongs
to this browser, like the colour theme: a preset doesn't save it."""

from conftest import DEMOS, App, hz, started_after_the_first
from playwright.sync_api import expect

C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}
UP_AND_DOWN = [hz(60), hz(64), hz(67), hz(64), hz(60)]  # C4 E4 G4, then E4 C4


def switch(app: App):
    return app.kb.get_by_role("button", name="Arpeggio", exact=True)


def notes_in_order(app: App, since: int = 0) -> list[float]:
    """The pitch of each note, in the order they start. Each synth note has three
    oscillators, made in order: the note itself comes first."""
    notes = sorted(app.oscs(since)[::3], key=lambda o: o["start"])
    return [round(o["freq"], 1) for o in notes]


def test_b_turns_the_arpeggio_on_and_off(app):
    # The page opens on The classic, whose Strum is 200 ms.
    expect(switch(app)).to_have_attribute("aria-pressed", "false")
    expect(switch(app)).to_have_accessible_description(
        "Strums up the chord and back down, as far apart as Strum sets, so none at"
        " Strum 0. B turns it on and off too."
    )
    app.focus_page()
    app.page.keyboard.press("b")
    expect(switch(app)).to_have_attribute("aria-pressed", "true")
    # Screen readers hear it, for the focus hasn't moved.
    said = app.kb.locator(".arp [role=status]")
    expect(said).to_have_text("Arpeggio on")
    app.page.keyboard.press("b")
    expect(switch(app)).to_have_attribute("aria-pressed", "false")
    expect(said).to_have_text("Arpeggio off")
    switch(app).click()  # the switch itself does the same
    expect(switch(app)).to_have_attribute("aria-pressed", "true")
    assert app.errors == []


def test_an_arpeggio_goes_up_and_back_down_as_far_apart_as_strum_sets(app):
    app.play_sound(**C_MAJOR, strum=100)
    switch(app).click()
    app.press("a", hold_ms=100)
    assert notes_in_order(app) == UP_AND_DOWN
    assert started_after_the_first(app) == [0.0, 0.1, 0.2, 0.3, 0.4]
    # The readout and the keys show the chord, as without the arpeggio.
    expect(app.readout).to_have_text("C4: home, chord I in C Major, notes C4 E4 G4")


def test_at_strum_0_there_is_no_arpeggio(app):
    switch(app).click()  # on, while The classic strums
    app.play_sound(**C_MAJOR)  # Strum 0
    # Greyed out, and still on: the choice waits for a strum.
    expect(switch(app)).to_be_disabled()
    expect(switch(app)).to_have_attribute("aria-pressed", "true")
    app.press("a")
    assert app.notes_hz() == [hz(60), hz(64), hz(67)]
    assert app.osc_count() == 9  # three notes, each once: not C E G E C at once
    assert started_after_the_first(app) == [0.0]  # all at the same moment
    # B changes nothing, and a screen reader hears why.
    app.page.keyboard.press("b")
    expect(app.kb.locator(".arp [role=status]")).to_have_text(
        "Strum is at 0, so there is no arpeggio."
    )
    expect(switch(app)).to_have_attribute("aria-pressed", "true")
    # With a strum again, the arpeggio is back.
    app.play_sound(**C_MAJOR, strum=100)
    expect(switch(app)).to_be_enabled()
    before = app.osc_count()
    app.press("a")
    assert notes_in_order(app, before) == UP_AND_DOWN


def test_a_note_played_twice_rings_until_it_comes_again(app):
    app.play_sound(**C_MAJOR, strum=100, ring=10, pedal=True)
    switch(app).click()
    app.press("a")
    first_e, second_e = [o for o in app.oscs()[::3] if round(o["freq"], 1) == hz(64)]
    # As a piano string rings until its hammer strikes again: the first E goes
    # quiet in the moment the second one starts, and not before.
    assert second_e["start"] <= first_e["stopAt"] <= second_e["start"] + 0.1


def test_a_quick_tap_still_plays_the_whole_arpeggio(app):
    app.play_sound(**C_MAJOR, strum=200)
    switch(app).click()
    app.press("a", hold_ms=30)  # let go long before the second note starts
    assert notes_in_order(app) == UP_AND_DOWN
    notes = sorted(app.oscs()[::3], key=lambda o: o["start"])
    for note in notes:
        assert note["stopAt"] >= note["start"] + 0.05, note  # each one is heard
    # The last note isn't played again, so it gets its 0.05 s and its 0.45 s fade.
    assert notes[-1]["stopAt"] >= notes[-1]["start"] + 0.5, notes[-1]


def test_a_midi_piano_plays_the_arpeggio_too(app):
    app.play_sound(**C_MAJOR, strum=100)
    switch(app).click()
    app.connect_piano()
    app.send(0x90, 60, 100)  # C4 down
    assert notes_in_order(app) == UP_AND_DOWN
    app.send(0x80, 60, 0)
    expect(app.held).to_have_count(0)


def test_the_choice_stays_with_the_browser_not_the_preset(app):
    name = app.play_sound(**C_MAJOR, strum=100)
    switch(app).click()
    # The sound on the table hasn't changed: it is still the preset as saved.
    expect(app.origin).to_have_text(name)
    app.open(presets=len(DEMOS) + 1)  # a reload: the demos and this sound
    expect(switch(app)).to_have_attribute("aria-pressed", "true")
    assert all("arpeggio" not in preset for preset in app.backend.presets())


def test_b_in_a_text_field_is_just_a_letter(app):
    app.name.fill("")
    app.name.press("b")
    expect(app.name).to_have_value("b")
    expect(switch(app)).to_have_attribute("aria-pressed", "false")
