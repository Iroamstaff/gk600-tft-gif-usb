# gk600/features: one folder for each feature

Adding something to the panel means adding a folder here. Nothing else changes: the panel finds the folder, gives it
a tab, keeps what the user changed until it is sent, and says where it stands. A feature computes bytes; it never opens
the keyboard. Two examples made for the tests: [`gamemode`](../../panneau/tests/demo/gamemode) (four small files, no
JavaScript) and [`badge`](../../panneau/tests/demo/badge) (a layer of the screen, with a view of its own).

| File | What it holds |
|---|---|
| `feature.json` | what the feature is, and its settings |
| `feature.py` | what its bytes mean |
| `fr.json`, `en.json` | its words, the same ones in both |
| `view4.js` | optional: its view in the panel. Without it, a form is drawn from the settings. What the page gives it besides `ctx` and `state` is in [gk600/app](../app/README.md) |
| `view.js` | optional: its view in the older interface (`/?ui=1`), as long as it is there. A feature with a `view4.js` and no `view.js` is left out of that one: it has a tab of its own for it |
| `test_<id>.py` | its test, on the fake keyboard (`panneau/tests/fake_keyboard.py`) |

A folder that is not well made is left out and the reason goes to the panel's log; the others work.

## feature.json

```json
{
 "id": "settings",
 "group": "keyboard",
 "order": 60,
 "kind": "block",
 "block": "settings",
 "needs": ["blocks"],
 "settings": {
  "no_win": {"type": "bool", "default": false},
  "sleep": {"type": "choice", "values": [0, 1, 2, 3], "default": 2},
  "debounce": {"type": "number", "min": 1, "max": 5, "default": 2}
 },
 "sections": [
  {"id": "power", "icon": "clock", "settings": ["sleep", "debounce"]},
  {"id": "locks", "icon": "lock", "settings": ["no_win"]}
 ]
}
```

| Key | Meaning |
|---|---|
| `id` | the name of the folder: small letters, digits, `_` |
| `group`, `order` | where it goes: `screen`, `keyboard` (the settings), `light` (the lights of the keys), `keys` (what they do) or `macros`, then a number |
| `kind` | `block`: a block of the keyboard's own memory. `layer`: a part of the screen's memory, written with the theme. `media`: prepared first (from a file of the user, or a theme), then written page by page; it has `options` instead of `settings`, and may have a `region`. `live`: it follows the PC from one moment to the next and shows it on the screen, in RAM. Its settings stay on this PC: see below |
| `block` | for a block: `keys`, `fnkeys`, `colours`, `lighting`, `macros` or `settings`. Or a list of them, when they only make sense together: its own first, then the ones that are written with it. `["colours", "lighting"]`: the colours of the keys only show in one mode of the lighting |
| `region` | for a layer: a region of [`memmap.json`](../hw/memmap.json). For a media whose file goes in the write of the screen, next to the theme (the home picture, the boot animation): its region too. Both then need `screen.write` |
| `needs` | what the keyboard must be able to do: `blocks`, `gif.write`, `screen.write`, `fw.clock`, and `fw.audio` for a live feature. Otherwise the feature is "absent" on it |
| `settings` | what the user chooses: `bool`, `choice` (`values`), `number` (`min`, `max`; `offer`: the values a form proposes), `colour` (`"#ff8547"`; `offer`: the ones that are ready), `table` (`of`: what one value is, described the same way): `{"39": "#ff8547"}`, one value for each key that has one, by its number, `action`: what a key does, `{"type": "key", "mods": 10, "code": 22}` for instance (all of them are in [`hw/actions.py`](../hw/actions.py)), `own`: something only this feature understands, the list of the macros for instance: its `check()` says whether it is one, and is needed. Always a `default`. A form can only show a `bool`, a `choice` and a `number`: the others need a `view4.js` |
| `options` | for a media: how it is prepared, described like `settings` |
| `accepts` | for a media: the types of the files it is made from. With it, `prepare()` is needed |
| `asset` | for a layer: the name of its file in `theme.json`. A shared theme that has one goes through `verify_asset()` |
| `sections` | optional: how the form of step 4 puts the settings together. Every setting once; `icon`: a name of `gk600/app/web/icons.js` |
| `actions` | buttons that do something at once: see `act()` |
| `greet_every_s` | after the greeting (`greet()`), how often to greet again: 60 at least |
| `pictures` | what a layer or a media can show before it is written: see `picture()` |
| `icon` | the `d` of an SVG path, 24 x 24, drawn as a line |

## feature.py

It may use `gk600.core` and `gk600.hw`, the standard library and Pillow. Never another feature.

| Function | For | What it does |
|---|---|---|
| `parse(raw)` | block | what the bytes mean: a dict with the names of `settings`, or `None` when they mean nothing. It may say more than that: only its settings can be changed. With a list of blocks, `raw` is `{block: bytes}` |
| `build(data, base)` | block | the bytes to write. `base`: what this keyboard holds, read just before; keep the bytes you do not know. `None`: not known. When you know them all, write `build(data)`: nothing is read again first. With a list of blocks, it returns `{block: bytes}`, and they are written in the order of the list. Raise `core.errors.BadData` when it cannot be done |
| `recall(held, last)` | block without `greet`, optional | what the keyboard holds, with what only this PC knows of it put back: the names of the macros that are still the same. `last`: what this keyboard got last from the panel, or `None`. A change that `count()` does not see never waits: the panel keeps it at once |
| `count(new, old)` | block, optional | how many changes there are between two results of `parse()`. Otherwise, the entries that differ |
| `layer(data, ctx)` | layer | the bytes from the start of its region, or `None`: nothing to write, what was there is taken away. `ctx.lang`; `ctx.asset(name)`: a file of the theme being written, or `None` |
| `held(answer)` | layer with `greet` | the settings the keyboard holds, from its answer. `None`: it holds none |
| `means(data)` | layer, optional | what counts when two settings are compared; `data` may be `None` |
| `picture(blob, name)` | with `pictures` | a Pillow image of the screen, from the very bytes that are ready to be written: the ones of its region, or for the themes the whole `04 38` image. A list of `(image, milliseconds)` for an animation. `None`: it is not in this write |
| `prepare(path, options, preview)` | media with `accepts` | the user's file, ready to be written: `{"stream": bytes, "info": what to say about them, "ctype": type of the preview}`. The preview goes in the file `preview`. With a `region`: `{"layer": bytes from the start of it, "info": ...}`, and the panel shows it with what is written around it |
| `verify_asset(data)` | with `asset` | the file of a shared theme, before it is installed: raises `ValueError` when the keyboard could not use it |
| `check(data)` | optional | the settings were checked one by one; this checks that they go together. Returns them, or raises `BadData` |
| `greet(t, log)` | optional | called when a keyboard arrives, nothing else going on: ask it what only it knows, tell it what it must know. Returns what the page may show (JSON), or `None` if this keyboard does not know the feature |
| `act(t, action, log)` | with `actions` | what a button does. Returns the same as `greet()`. Refused by the keyboard: `raise CoreError("why", "<code>")`, with a sentence `e_<code>` in `fr.json` and `en.json` |

`t` is the keyboard, already open: pass it to `gk600.hw.protocol`. Only `greet()` and `act()` get it. A block is read,
written and checked by the core. Nothing here may write the keyboard's flash on its own or again and again: `greet()` only
sends what stays in RAM.

## A live feature

The microphone and the volume ([`audio`](audio)) are one. `needs` has one word of `hw.devices.LIVE`, which says which part of the modified firmware it
speaks to; two features cannot share the same part. `settings` has a `bool` called `enabled`, `false` by default: nothing starts by itself. It has neither
`greet()` nor `actions`: it never gets the keyboard. Its life, its refusals and what `status` says are the core's business, in
[`live.py`](../core/README.md#what-follows-the-pc). `feature.py` has two things:

| | |
|---|---|
| `follow()` | opens what it follows on the PC: an object with `read()`, called ten times a second, and `close()`. One and the same thread does all of it. What cannot be followed here raises a `CoreError` |
| `Show(left)` | what is on the screen, and what is due. A new one each time everything has to be told again: another keyboard, the end of a long write or of a pause. `left`: something is on the screen that this panel did not put there |

| `Show` | |
|---|---|
| `look(reading, now)` | what `read()` has just given. `now` is in seconds, and only good to be compared |
| `frame(data, now, night)` | what to send now: the arguments of `update()` in that part of [`hw/ff13.py`](../hw/ff13.py), `{}` to take away what is shown, `None` when there is nothing to do. `data`: the settings. `night`: it is the hour of the dark version of the standby clock. Asked again at the very last moment, with a new reading: it must not count how often it is asked |
| `sent(frame, now, answer)` | that one went through; `answer` is what the keyboard said |
| `lost()` | the keyboard took it away by itself: it sleeps, or shows a menu or a GIF |
| `says()` | what the page may show of the PC (JSON), or `None` |

Whatever it shows must have an end: the panel can be killed, or the keyboard unplugged, at any moment.

## The words

`title` is required; `nav` is the shorter one for the tab. A form uses `<name>` for each setting, `<name>.<value>` for the
values of a `choice` (or a remark on a `number`), `<name>.note`, `lead`, `card` and `send` when they are there, `section.<id>`,
`<name>.short` (instead of `<name>`) and `scope` (what its button sends). `mode`: the name of a mode of the lights, or of a layer
of the keys. Everything else is for the view. The page's own words (`read_kb`, `sent_ok`...) can be used without repeating them.

## view4.js, view.js

A module without framework, build step or global variable, with two functions, the same ones in both:

```js
export function mount(el, ctx) { }      // draws the view in el, once
export function update(state) { }       // each time something about the feature changes
```

`data-w="name"` on an element: the panel writes that word in it, in the right language.

| `ctx` | |
|---|---|
| `ctx.t(key, params)`, `ctx.has(key)` | a word (`{n}` is replaced by `params.n`); is there one? |
| `ctx.def` | `feature.json`, as the page got it |
| `ctx.draft(data)` | the user changed something: the panel keeps it, nothing is sent. Call it as often as you like |
| `ctx.send()`, `ctx.read()` | write what is waiting (a block); read the keyboard again and forget what was waiting (`ctx.read(true)` keeps it). `ctx.send(true)`: when nothing waits, what is shown goes once more, for a keyboard that may be doing something else without saying so |
| `ctx.drop()` | forget what was waiting, without a word to the keyboard |
| `ctx.act(action)` | a button of `actions` |
| `ctx.sentence(code)` | what to say for an error, `state.error` for instance |
| `ctx.choose(file)`, `ctx.prepare(options)` | a media: a file of the user; the same one, with other options. Nothing is sent |
| `ctx.picture(name)` | a promise of an address for an `<img>`; call `URL.revokeObjectURL` when it is loaded |

| `state` | |
|---|---|
| `data` | what to show: what is waiting, or what the keyboard holds, or the defaults |
| `held` | what the keyboard holds; `null` when it is not known, or when it means nothing |
| `unread` | for a block. `true`: the panel does not know what the keyboard holds. Never take it for an empty value: `held` can be `{}`, read and empty |
| `status`, `pending`, `changes`, `error`, `locked` | where the feature stands: see [gk600/core](../core/README.md) |
| `live` | the last answer of `greet()` or `act()`; `null` when there is none. For a live feature: `able`, `follows` |
| `readable` | `false`: this firmware cannot give the block back |
| `theme` | for a layer: the theme ready to be written, or `null`. `has`: it has a file for this feature; `ready`: the layer is in it; `settings`: the ones of this feature it was prepared with, `null`: without them; `theme`, `name`, `lang`, `boot`, `gif`, `keep_home`: which one it is and how it was prepared |
| `prepared` | for a media: what is ready to be written, or `null`: `item` (its number), `name`, `options`, `info`. For the themes, the draft of the screen, whatever is in it: see [gk600/app](../app/README.md) |
| `draft` | with a `region`: what the draft that is ready puts there, or `null` when there is none. `from`: where it comes from (`null`: this write does not touch it), `name`, `info`, `sign`: what it was made from |
| `known` | with a `region`: the theme this keyboard has, as far as the panel knows, or `null`: its `name`, and `has`: something for this feature. `name` is `null` when these are the original menus of a GK600, after a repair |
| `source`, `sources` | for a file that goes in the write of the screen: where the draft takes it from, `theme`, `file` or `kept`, and which of them make sense now |
| `here` | `false`: this is about a keyboard that has just left |
| `ready`, `why`, `busy` | can the keyboard be talked to; if not, the sentence that says why; an exchange is going on |
| `message`, `ok` | the last thing to tell the user (`ok`: `true`, `false` or `null`) |
| `lang` | `fr` or `en` |

The view never decides what is saved or waiting: it shows what `state` says. What the page asked while the keyboard was being read
or written is thrown away when its answer comes after the one of that exchange: it is older, whatever the order they arrive in.

A view can export more: `changed(state)`, what is waiting, in a few words, for the list of what is not sent yet; `means(data)`, what
counts when two of them are compared for Ctrl+Z; `spot(state)`, the key or the slot that was changed, to open it from that list. What the
group of a feature gives and expects is at the top of the module that shows it, in [gk600/app/web](../app/web): `modes.js` for `light` and
`keys` (then `lights.js`, `keymap.js`), `sequences.js` for `macros`.

Checked by [`panneau/tests/test_core.py`](../../panneau/tests/test_core.py) (rules, registry, the two examples dropped in a copy
of the panel) and [`ui_test_features.py`](../../panneau/tests/ui_test_features.py) (the same in a browser).
