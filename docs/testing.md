# Test results in detail

The commands are in the README under [Test](../README.md#test). This page records what the checks observed. Unless a row says otherwise, each one is repeated by a browser test in `frontend/tests/`.

## The test files

All in `frontend/tests/`.

| Test file | What it checks |
|---|---|
| `test_presets.py` | list, add, edit and delete, each confirmed in the backend; the exact JSON sent on add; 422s, double clicks, more than 100 presets |
| `test_states.py` | loading, empty, error and content, including replies that are slow, wrong or cut off |
| `test_number_fields.py` | numbers outside their limits are marked and corrected |
| `test_radar.py` | dragging and keyboard control, touch with one and two fingers, saving a dragged shape |
| `test_keyboard.py` | which chord each key plays and lights up, by recording the page's Web Audio calls |
| `test_strength_and_midi.py` | press strength and a stand-in MIDI piano |
| `test_levels.py` | the output level never clips, and a repeated chord replaces the one still ringing |
| `test_stress.py` | attempts to break the keyboard |
| `test_backend_address.py` | wrong values of `VITE_BACKEND_URL`, and the page built for Docker (`/api`), with Playwright in the place of nginx |
| `test_accounts.py` | a guest plays the demos but can't save or ask; creating an account, signing out and in, a wrong password, a taken name, the page's own checks, a sign-in ended elsewhere, deleting an account |
| `test_ask_ai.py` | Ask AI with the real AI service (`TestModel`), with it stopped, and with slow, broken or refused answers; nothing is saved until Add preset |
| `test_boundary.py` | only `api.ts` talks to the network, and only to the backend |

## What the page shows in each state

Every screen has four states: loading, empty, error and content. A failure is always a sentence with a next step, never raw JSON or a blank page. The page never sends a request again by itself: a write whose reply was lost might already be saved, and sending it again could save it twice.

| State | When | What the page shows |
|---|---|---|
| Loading | the list has not arrived | "Loading presets…" |
| Loading | a save or a delete is on its way | the button says "Saving…" or "Deleting…", and both buttons are greyed out |
| Loading | Ask AI is waiting for the AI | the button turns and says "Asking the AI…", greyed out; three clicks at once send one request |
| Empty | the backend has no presets | "No presets yet. Add your first one below." The keyboard plays the add form's values |
| Content | the list arrived | the presets, the keyboard and the add form; after a write, "Added …", "Saved …" or "Deleted …" together with the fresh list |
| Content | Ask AI answered | "Suggested Rainy night (dreamy, D). It is on the keyboard; click Add preset to keep it." The add form holds the suggestion, the radar's dashed outline is labelled "AI suggestion", and nothing is saved |
| Error | the backend is stopped, at another address, or did not allow this page | "Can't reach the backend at http://localhost:8000. Start it (uv run fastapi dev in backend/) and reload this page." |
| Error | the backend is running but did not answer the list within 10 seconds | "The backend took too long to answer. Reload this page to try again." |
| Error | no reply to a save or a delete within 10 seconds | "No reply from the backend, so the preset may or may not have been saved. Check that the backend is running, then reload this page before you try again." For a delete it says "deleted". What was typed stays in the form, and the buttons work again |
| Error | a server in front of the backend answers 502, 503 or 504 with its own error page (in Docker: nginx, when the backend is stopped) | "The backend is not answering (error 502). Start it (docker compose up) and reload this page." When the services run by hand, it names `uv run fastapi dev in backend/` instead. Never taken for the backend's own AI errors, which are JSON |
| Error | the backend answered 500 | "The backend failed (error 500). Check the backend's terminal for the cause, then reload this page." |
| Error | the page was opened at `127.0.0.1` instead of `localhost` | "Can't read the backend's replies from this address. Open this page at http://localhost:5173 instead." Only when the services run by hand: in Docker the page and the backend share one address, so `127.0.0.1` works |
| Error | the address answers, but not like this backend (another program, a wrong path, or not JSON) | "The service at http://localhost:8000 did not answer like the Psanter backend. Check VITE_BACKEND_URL in frontend/.env." |
| Content | a guest | the three demo presets, read-only, and "These are the demo presets. Sign in to keep your own."; Save, Delete, Add preset and Ask AI are replaced by "Sign in to …" notes |
| Content | after signing in, up or out | "Signed in as tester.", "Welcome, tester. Your account starts with its own copies of the demo presets." or "Signed out.", with the list that goes with it |
| Error | a wrong username or password | "Wrong username or password." |
| Error | a taken username | "That username is taken. Choose another one." |
| Error | a username or password that breaks the rules | "A username has 3 to 30 letters, digits, _ or -, with no spaces." or "Choose a password of at least 8 characters.", before any request |
| Error | the sign-in ended (signed out in another tab, or expired) | "You're not signed in any more. Sign in again, then try once more." |
| Error | 422 or 404 | the field and the problem in words, or "That preset no longer exists. Reload this page to see the current list." |
| Error | Ask AI, and the AI service is stopped, too slow or failing (the backend's 503) | "The AI service is not available right now. Try again in a minute; everything else still works." At once when it is stopped; after 30 seconds when it never answers |
| Error | Ask AI, and the AI's answer breaks the contract (the backend's 502) | "The AI answered with something Psanter can't use. Try again, or describe the feeling in other words." |
| Error | Ask AI, and the backend itself gives no answer within 100 seconds | "The backend did not answer in time. Nothing was saved; try again." |
| Error | Ask AI with a description of only spaces | "Describe a feeling first, for example "rainy night, a bit sad"." Nothing is sent |
| Error | the page itself crashes (a bug) | "Something went wrong in the page. Reload it to start again. Your saved presets are safe in the backend." |

After an Ask AI error, the description and whatever was typed in the add form stay as they were.

While the list has failed to load, only the error is shown: the keyboard and the add form need the backend too. If a write works but the list can't be fetched after it, both are said: "Added …" and the error. A slash at the end of `VITE_BACKEND_URL` is ignored. A failed chord map shows its sentence on the keyboard, and the presets keep working.

To see the recovery by hand: stop the backend, reload the page and read the message; start the backend again, reload, and the list is back.

`grep -rn "fetch(" frontend/src` prints one line, in `api.ts`: no other file calls the backend. `frontend/tests/test_boundary.py` checks this on every run.

## Keyboard, MIDI, sound level and stress

The keyboard, checked by `frontend/tests/test_keyboard.py`, which records every call to the browser's audio API (it cannot hear, so the last column is what was recorded):

| Check | What the page shows | Audio recorded |
|---|---|---|
| Put a new sound on the keyboard (bright, C, Density 3, Spread 1) and press **A** | "C4: chord I in C Major, notes C4 E4 G4"; C4 blue, E4 and G4 orange; F4, G3 and A3 numbered 1 to 3 | notes at 261.6, 329.6 and 392.0 Hz: C4, E4, G4 |
| Hold **A** down | nothing new | the chord starts once, not again and again |
| Type "salad days" in the Name field | "Playing: salad days (bright, C), not saved yet" | nothing: typing never plays |
| Change Density to 4, press **A** | "…notes C4 E4 G4 C5" | 4 notes |
| Set Strum to 100, press **A** | | the 4 notes start 0.1 s apart |
| The same chord while the computer is busy (every read of the audio clock comes 4 ms late) | | with Strum 0 the 4 notes start at the same moment; with Strum 100 they are still exactly 0.1 s apart |
| Set Strum to 200 with six notes, tap **A** and let go at once | | all six notes still play, each for at least 0.05 s before it fades: a quick tap gives the whole chord |
| Click the D4 key | "D4: chord ii in C Major, notes D4 F4 A4" | 293.7, 349.2 and 440 Hz |
| Press **W** (C#4, not in C major) | "C#4 is not in C Major, so it plays the chord of C4: …" | |
| Press **Z**, then **A** | "C3: chord I in C Major, notes C3 E3 G3" | |
| Tick Sustain pedal, press and release **A** | | the notes are not cut when the key is released |
| With Strum 200 and the pedal down, press **A** again while the first chord rings | | each note rings until the same note of the new chord starts, as a piano string rings until its hammer strikes again |
| Type 9 in Density while the form is on the keyboard | While the cursor is in the field: "Please fix: density: Input should be less than or equal to 6" and hidden keys. On leaving it, Density becomes 6 and the keys return | |
| **Add preset** | "Playing: salad days (bright, C)": the keyboard follows the saved preset | |
| **Delete** the preset that is on the keyboard | the keyboard goes back to the first preset | |

Press strength and the MIDI piano, in `frontend/tests/test_strength_and_midi.py`. The test stands in for a piano by sending the three numbers a real one sends for each key, so these check the page's handling, not a cable:

| Check | What the page shows | Audio recorded |
|---|---|---|
| Press a letter key | "Pressed at strength 100 of 127." | the preset's own loudness |
| Click low on a key, then higher up | strength 124, then 101 | the low click is louder |
| **Connect a MIDI piano** with none plugged in, then plug one in | "No MIDI piano found. Plug it in: it connects by itself.", then "Connected: Test Piano" | |
| The piano plays middle C at strengths 1, 20, 64, 100 and 127 | each strength as sent | louder at every step; 100 equals a letter key; never above velocity 127 |
| The piano releases a key, in both ways pianos do it | the key is no longer blue | the note fades |
| Pedal down, press and release a key, pedal up | | the note rings until the pedal is lifted |
| The piano plays a key below C2 | "Keys below C2 or above C7 play nothing for now." | nothing |
| The same key from a letter key, the piano and the mouse | the key stays blue until the last one lets go | three notes |
| The piano is unplugged while a key and the pedal are down | the key is let go; the piano is listed again when plugged back | |
| The browser refuses MIDI, or has none | "The browser did not allow MIDI. Allow it for this page and try again." or "This browser can't use MIDI. Chrome and Edge can." | the letter keys still play |

The sound level, measured by `frontend/tests/test_levels.py` from what the page sends to the speakers. 1.0 is the most a sound card can play; above it the wave is cut off flat, which sounds harsh. The single highest sample varies a little from run to run, so these are the ranges of three runs on 23 Nov 2026:

| Check | Measured |
|---|---|
| One key at velocity 90, pressed at strength 20, 50, 80, 100 and 127 | 0.02, 0.10-0.11, 0.19-0.21, 0.26-0.28, 0.34-0.40: louder at every step |
| One key at the loudest settings (velocity 127, strength 127, six notes, brightest tone) | 0.34-0.35, about a third of the range |
| 2, 3, 5 and 10 keys together at the loudest settings | 0.46-0.51, 0.63-0.68, 0.72-0.75, 0.74-0.79: never above 1.0 |
| 30 fast two-key chords with the sustain pedal on | 0.80-0.82 at most |
| The same chord 16 times in a row, on a ringing preset, a short one and a strummed one | the loudest repeat's average level is at most 9% above the usual one. Its single highest sample varies more, up to about 30%, by chance: it depends on how the new notes' waves line up with the echo and the old notes. It stays far below 1.0 |
| The same chord 10 times with the pedal down | always 18 oscillators sounding: one chord of 6 notes, the one before replaced each time |

How the level is kept even: each note of a chord takes a share of the level, so six notes are richer, not louder, than one; a note that is struck again replaces the one still ringing, as a piano hammer restarts its string; and a limiter turns the level down only when many keys together come near 1.0.

Trying to break the keyboard, in `frontend/tests/test_stress.py`:

| Attempt | Result |
|---|---|
| A Hebrew keyboard layout, Caps Lock, or Shift pressed while a key is down | the keys play and are released: they are read by their place on the keyboard, not by the letter |
| Ctrl+A, Alt+S, a right click or a middle click on a key | nothing plays and nothing stays held |
| Press a key and drag the mouse off the keyboard | released |
| Nine keys at once, then the window loses focus | all nine sound; all are let go |
| Velocity 5000, Strum 99999 or Ring 100000000 put into a form on the keyboard by a script, past the form's own correction | no louder than velocity 127, 200 ms a note, and the limits of attack and ring |
| Every sound field emptied | still plays, quietly |
| 150 six-note chords as fast as a script can press, with the sustain pedal on | half a second later 48 notes sound, the limit; the oldest fade out |
| A key held long after its note ended, then released | no error |
| 18 mode changes in a row | the keyboard ends on the last one |
| The backend stopped | the loaded keyboard keeps playing; after a change it shows "Can't reach the backend…", hides the keys and plays nothing, and the piano stays connected |

Two more cases are only in `frontend/tests/test_presets.py`, because a hand is too slow for the first and the second needs many presets: three clicks on **Add preset** in the same instant store one preset, and with more than 100 presets the list still shows every one, including a new one.
