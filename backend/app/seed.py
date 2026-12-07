from sqlmodel import Session, select

from app.models import Preset, PresetCreate

SEED: list[dict] = [
    {
        "name": "Soft rain",
        "mode": "dreamy",
        "key": "D",
        "density": 5,
        "spread": 2,
        "velocity": 64,
        "tone": 35,
        "space": 70,
        "strum_ms": 40,
        "attack_ms": 120,
        "ring_s": 6.0,
        # Every visitor's page opens on this preset: with the pedal up, a first try of
        # the keys plays chord after chord instead of one blur.
        "sustain_pedal": False,
        "instrument": "piano",
        "layer": "strings",
        "layer_level": 40,
    },
    {
        "name": "Late study session",
        "mode": "lofi",
        "key": "F",
        "density": 4,
        "spread": 1,
        "velocity": 58,
        "tone": 25,
        "space": 30,
        "strum_ms": 15,
        "attack_ms": 20,
        "ring_s": 3.0,
        "sustain_pedal": False,
        "instrument": "piano",
    },
    {
        "name": "Storm warning",
        "mode": "tense",
        "key": "C#",
        "density": 6,
        "spread": 3,
        "velocity": 110,
        "tone": 80,
        "space": 55,
        "strum_ms": 0,
        "attack_ms": 0,
        "ring_s": 2.5,
        "sustain_pedal": False,
        "instrument": "strings",
    },
]


def seed_if_empty(session: Session) -> int:
    """Insert the demo presets (no owner) only when there are none. Returns rows
    added. Nobody can change or delete them, so this runs once per database."""
    demo = select(Preset).where(Preset.owner_id.is_(None)).limit(1)
    if session.exec(demo).first() is not None:
        return 0
    # Seeds are input too: model_validate checks the limits; Preset(**row) does not.
    session.add_all([Preset.model_validate(row) for row in SEED])
    session.commit()
    return len(SEED)


def update_the_demos(session: Session) -> int:
    """Bring each demo preset back to its values in SEED, so a change to a demo here
    reaches a database made before it, like the server's. Nobody can change a demo
    through the API, so nothing anyone made is lost, and an account's own copies
    stay as they are. A demo whose name SEED doesn't have is left alone. Returns the
    number of rows changed."""
    changed = 0
    for row in SEED:
        wanted = PresetCreate.model_validate(row).model_dump()  # with the defaults
        same_name = select(Preset).where(
            Preset.owner_id.is_(None), Preset.name == row["name"]
        )
        for demo in session.exec(same_name):
            if any(getattr(demo, field) != value for field, value in wanted.items()):
                demo.sqlmodel_update(wanted)
                session.add(demo)
                changed += 1
    session.commit()
    return changed


def copies_of_the_demos(owner_id: int) -> list[Preset]:
    """A new account starts with its own copies of the demo presets, to change."""
    return [Preset.model_validate(row, update={"owner_id": owner_id}) for row in SEED]
