from sqlalchemy import case
from sqlmodel import Session, select

from app.models import Preset, PresetCreate

# The demo presets, in the order a guest sees them. A new account starts with its
# own copies of them, in the same order.
SEED: list[dict] = [
    {
        "name": "The classic",
        "mode": "dreamy",
        "key": "D",
        "density": 4,
        "spread": 2,
        "velocity": 64,
        "tone": 0,
        "space": 100,
        "strum_ms": 200,
        "attack_ms": 30,
        "ring_s": 10.0,
        # Every visitor's page opens on this preset, the nearest to a classical
        # piano: the piano on its own. With the pedal up, a first try of the keys
        # plays chord after chord instead of one blur.
        "sustain_pedal": False,
        "instrument": "piano",
        "layer": "none",
        "layer_level": 40,
    },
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


# Where each demo comes in a guest's list: its place in SEED, whenever it was
# added to the database (The classic came last on the server but is listed first).
# A demo SEED doesn't name, from before accounts, comes after them.
IN_SEED_ORDER = case(
    {row["name"]: place for place, row in enumerate(SEED)},
    value=Preset.name,
    else_=len(SEED),
)


def seed_the_demos(session: Session) -> int:
    """Insert each demo preset in SEED (no owner) that the database doesn't have,
    by name: all of them in a new database, and a demo added to SEED later in a
    database made before it, like the server's. Returns rows added. Nobody can
    change or delete a demo, so after the first start this adds nothing.

    A database from before accounts is left alone: its old presets became its demo
    presets (db.py), and SEED names none of them."""
    demos = set(session.exec(select(Preset.name).where(Preset.owner_id.is_(None))))
    if demos and not demos & {row["name"] for row in SEED}:
        return 0
    # Seeds are input too: model_validate checks the limits; Preset(**row) does not.
    missing = [Preset.model_validate(row) for row in SEED if row["name"] not in demos]
    session.add_all(missing)
    session.commit()
    return len(missing)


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
