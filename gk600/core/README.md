# gk600/core: the panel without its page and without its features

It knows [the keyboard layer](../hw/README.md) and nothing above it: no web page, no name of a feature. It holds what every
feature needs once.

| File | What it holds |
|---|---|
| `session.py` | the only code that opens the keyboard for the panel, one operation at a time; the two long writes, step by step; a thread that greets a keyboard when it arrives |
| `board.py` | where each feature stands: what the keyboard holds, what is waiting, how the last write went |
| `live.py` | what follows the PC from one moment to the next, on the keyboard's screen: the life of a live feature, from the moment it is turned on |
| `tasks.py` | a long write: its steps, the pages of each one, how it ends |
| `copies.py` | the blocks of the keyboard on the cable, as last read or written |
| `locks.py` | what the user must accept before a write, and what he accepted |
| `screen.py` | one image of the screen's memory out of several layers, for one `04 38` and one restart. Where each region of it comes from, and what the screen will show, are read from that same image |
| `pictures.py` | pictures and animations the way the screen wants them: 160 x 96, RGB565. The only file here that uses Pillow |
| `registry.py`, `schema.py` | the folders of [gk600/features](../features/README.md), and the settings they describe |
| `keymap.py` | the block of a layer of the keys, for the two features that have one: the main layer and the Fn one. What a key can do, in 4 bytes, is in [`hw/actions.py`](../hw/actions.py) |
| `store.py` | `state/state.json`: what the panel wrote last to each keyboard, by model and firmware: its theme, or that it has the original menus back |
| `errors.py` | the codes. A decision is taken from the code, never from the words |

```python
from gk600 import core, features, hw

session = core.Session(hw.UsbBackend(), print)
registry = core.Registry(features, print)
board = core.Board(registry, session, print)
session.start()                                            # greets the keyboards that arrive

session.look()                                             # lists what USB shows, sends nothing
board.read(["settings"])
board.draft("settings", dict(board.full("settings")["data"], sleep=3))
print(board.state("settings"))                             # {'status': 'pending', 'pending': True, 'changes': 1, ...}
board.send("settings")
```

## Asking for something never talks to the keyboard

What the panel shows is what the last exchange learnt. The clock used to be asked, and set, from inside
`GET /api/status`: now a keyboard that arrives (`plugged`, from `hw.Link`) is noted, and the session's thread greets it once it
had 2 s to start and nothing else is going on, never in the middle of a long write. No answer: again after 3 s, then 8 s, then
15 s. After that, `greet_every_s`. The page's button still sets the time at once.

## The modified firmware, and live frames

A keyboard whose version says that it may have the modified firmware is first asked what it can do. The answer is `session.base`
([`hw/ff13.py`](../hw/README.md)): `None` for any other keyboard, before it was asked (`session.waiting("base")`), and as soon as it leaves.

```python
session.live(lambda t, base: base.audio.update(t, mic=1, level=40, ttl_ms=2000, pin=True))
session.try_wiring(2)                      # comes back once the other wiring is there; then session.end_trial(keep=True) or False
```

`live()` leaves the keyboard open for the next frame, so that a burst does not list the programs of the PC each time. Any other exchange
closes it and goes first; so does a long write, the keyboard when it leaves, or 10 s without a frame. While a write goes on, it is refused
(`busy`), and nothing is sent.

Before the pages of a GIF or of the screen, the band is cleared. No write can begin while a wiring is on trial (`trial_open`), even one that was left
by a panel closed since: `begin()` asks the keyboard, which takes the wiring back by itself after ten seconds.

`session.abilities` is what the keyboard on the cable can be asked, in the words of a feature's `needs`. `session.asking("base")`: nobody knows yet
what its firmware can do. `session.trying`: a wiring is on trial.

## What follows the PC

A feature of the kind `live` shows something of the PC in RAM: the microphone, the volume. The keyboard keeps nothing of it, so nothing ever
waits to be sent: its settings stay on this PC (`live` in `state/state.json`), and are followed as soon as they change. `board.widgets` leads
them all:

```python
board.set("audio", {"enabled": True})      # the settings that are given; the others stay
board.widgets.pause()                      # all of them, until pause(False) or until the panel stops
board.widgets.on                           # one of them is turned on, and this keyboard can do it, or may
board.widgets.start(), board.widgets.close()                  # their threads. What they show goes away first
```

Once a feature was turned on, a thread of its own looks at the PC ten times a second, and sends what is due through `session.live()`. There is
no queue: while a frame is on its way, or the keyboard with somebody else, the PC may change twenty times, and the next frame only has the last
value. The bytes, their numbers and what a refusal means are the ones of [`hw/ff13.py`](../hw/README.md).

| `status` | `error` | |
|---|---|---|
| `absent` | `no_ability` | this keyboard cannot do it: it never gets a frame, the PC is not looked at, and it cannot be turned on |
| `reading` | | it has just arrived, nobody knows yet |
| `off` | | not turned on |
| `running` | | what there is to show is shown |
| `paused` | `null` | by the user |
| | `no_keyboard`, `busy`, `trial_open` | nothing goes before the keyboard is back, the long write or the trial over. Then everything is told again |
| | `screen_away`, `occupied` | the screen sleeps, shows a menu or a GIF, or is being drawn: tried again after 0.3, 0.3, 0.6 and 1 s, then every 2 s |
| `failed` | `needs_restart` | nothing more is sent before the keyboard was switched off and on, or the user turns it off and on |
| | anything else | tried again after 3, 8 and 15 s, then every 30 s |

Turned off, paused, or the panel closed: what is shown is cleared, if the keyboard is there and free. Everything a feature shows has an end
anyway, so that a panel that was killed leaves nothing on the screen for long.

## What is waiting

`GET /api/status` gives, for every feature:

```json
"features": {"settings": {"status": "pending", "pending": true, "changes": 2, "error": null, "locked": null, "rev": "3.7.12.pending.None"}},
"pending": ["settings"]
```

| `status` | |
|---|---|
| `absent` | this keyboard cannot do it |
| `unread`, `reading` | the panel does not know what the keyboard holds; it is being read |
| `saved` | nothing is waiting: what is shown is what the keyboard holds |
| `pending` | something was changed and not sent |
| `sending` | it is being written |
| `failed` | the last write went wrong, `error` says how; what was changed is still waiting |

A live feature has the same six words, with the meaning given above: `pending` is never true, and `locked` never says anything.

`changes` counts the settings, keys, colours or macros that differ from what the keyboard holds (`null`: not known yet).
Put back by hand, a change is not one any more. It stays when the keyboard leaves, and is compared again once the keyboard
is back and read. After a write the keyboard did not confirm, what it holds there is not known any more (`copies.py`): it is
`null` again until that block is read. `error` also says why a change cannot be sent as it is (`too_long` for macros). `locked` is what the user must
accept first (`risk`, `replace`). `rev` changes with any of this, and with the data: ask `GET /api/features/<id>` then.

Something can change that the keyboard knows nothing of: it does not keep the names of the macros, this PC does. Such a change never
waits, there is nothing to send. The board calls `board.noted(name, data)` at once instead of `board.sent(name, data)` after a write, and
the panel keeps it either way; the feature puts it back on what is read later with [`recall()`](../features/README.md).

| Request | |
|---|---|
| `GET /api/features` | what each feature is, with its words: `features`, and `live` for the ones that follow the PC |
| `GET /api/features/<id>` | where it stands, with its data: `data`, `held`, `unread`, `live`, `readable`, `theme`, `prepared`, and `plug`: the number of the keyboard it is about. A live one: `data` is its settings, `live.able` says whether this keyboard can do it (`null`: nobody knows yet), `live.follows` what the PC says |
| `GET /api/features/<id>/picture?view=<name>` | PNG, or GIF when it moves, of what is ready to be written, drawn from its very bytes |
| `POST /api/features/<id>/draft` | `{"data": {...}}` keeps a change, `null` forgets it (and the file or the theme that was chosen: the rest of the draft of the screen stays) |
| `POST /api/features/<id>/prepare` | the same file again, with other `options` |
| `POST /api/features/<id>/read` | `{"keep": true}` keeps what is waiting |
| `POST /api/features/<id>/send` | writes what is waiting. `{"again": true}`: or what is shown, when nothing waits and this keyboard was read |
| `POST /api/features/<id>/act` | `{"action": "..."}` |
| `POST /api/features/<id>/set` | a live one: `{"data": {"enabled": true}}`, the settings that change. Kept, then followed at once |

Each POST answers with the state that follows, or with `error` (a code) and `detail`.

## Two features, one block

A feature can write a block that is the own block of another one: the colours of the keys (`04 23`) are sent with the mode that shows
them, which is the lighting (`04 13`). The board keeps the two together:

- reading the first one reads both blocks, once each: the other feature is known as well;
- once the colours went through, what was waiting for the lighting is forgotten at the same moment: it would undo what was just sent.
  What was changed in the meantime stays;
- the other way round, an effect that is sent leaves the colours that are waiting alone: they are compared again;
- when the second block is refused, both still wait, and only the feature that was being sent has failed.

## A file, or a theme, that is ready

A GIF, a file of the user and a theme are prepared first, then written. What is ready has a number, `prepared.item`, and it is that
very thing that is shown, then sent: `POST /api/job {"kind": "theme", "id": "<item>", "plug": 3}`. Prepared again, it has another number and the
older one cannot be sent any more (`file_again`). `prepared` also says how it was made (`options`) and what it became (`info`):
the page can be loaded again, it remembers nothing.

A write of the screen holds more than one thing: [gk600/app](../app/README.md) says how it is put together (`POST /api/screen`).
Its changes are over at the same moment, once the keyboard has accepted the end of the write, or failed at the same moment, with
the same code (a clock is not waiting any more as soon as the keyboard says that it has it). What was waiting and was not in it
still waits.

`plug` is the number of the keyboard the user agreed to write to. The panel looks at the cable once more, and refuses with
`risk_changed` when another one is there, or the same one after it left: nothing is sent.

## How far a long write is

`job` in `GET /api/status`:

```json
{"kind": "theme", "item": "0c78f6e133eb", "name": "Neon", "lang": "en", "parts": ["theme", "home"], "gif": true, "gif_sent": true,
 "state": "running", "step": "screen", "done": 259, "total": 672, "eta": 59, "error": null,
 "steps": [{"id": "gif", "state": "done", "done": 361, "total": 361}, {"id": "restart", "state": "done"},
           {"id": "check", "state": "done"}, {"id": "screen", "state": "running", "done": 259, "total": 672}]}
```

`done` and `total` are pages of the current step only; `done` goes up when the keyboard has acknowledged one. A step is `waiting`,
`running`, `done`, `failed` or `cancelled`. All its pages acknowledged and still `running`: the keyboard has not accepted the end of
the transfer yet. `state` becomes `done` only when everything came back without an error (otherwise `error` or `cancelled`).
During `restart`, `wait` says what the user has to do: `off`, then `on`. `gif_sent`: the GIF of the theme is on the keyboard,
whatever happened to the rest: another try is prepared without it. `parts`: the changes this write holds.

## The first time a block is read

A block is never written before what the keyboard held there was read once. `copies.py` then tells whoever keeps it
(`first_read(block, data)`), and says when another keyboard comes (`new_keyboard()`): this is how the automatic backup is made
([`gk600/app/profiles.py`](../app/README.md)). `sent(block, data)` follows each write the keyboard confirmed: the panel knows that
content, and does not need another backup of it.

Checked by [`panneau/tests/test_core.py`](../../panneau/tests/test_core.py), [`test_ff13.py`](../../panneau/tests/test_ff13.py) for the modified firmware, and
[`test_audio.py`](../features/audio/test_audio.py) for what follows the PC.
