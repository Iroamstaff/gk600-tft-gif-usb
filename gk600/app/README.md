# gk600/app: what the panel shows

Two interfaces for now, one page each. `/` is the older one, [`panneau/web/index.html`](../../panneau/web/index.html): it opens by
default and does everything. `/?ui=4` is the new one, drawn from the design of step 4 and built part by part. It
replaces the other once it does all that the other does. What it cannot do yet, it says, with a way to the older one.

So far: the frame with its four destinations, what is waiting to be sent, the picture of the keyboard with the light of each
key, painted key by key or lit by one effect, the keyboard's settings, the standby clock, the themes (the ones of this PC, the shared ones, a file), the user's own home
picture and boot animation, the GIF, the screen from its draft to the end of its write, its repair, and the panel itself: the state
of the keyboard and its locks, the log, the versions.

| File | What it holds |
|---|---|
| `GK600_Tokens.json` | the design: colours, sizes, fonts, durations. The only copy |
| `fr.json`, `en.json` | the words of the interface, and a sentence `e_<code>` for each error. Each feature has its own words, in its folder |
| `news.json` | what the last release brought. The older page has the same list, and the test compares them |
| `page.py` | gives the browser the page, its style sheet and its modules |
| `draft.py` | the draft of the screen: everything one write puts on it, and where each part comes from. The repair is one too: the backup as it is |
| `web/index.html` | nothing much: `main.js` draws the panel in it |
| `web/panel.css` | the style sheet. It holds no colour and no pixel, only names that come from the design |
| `web/shell.js` | the frame: the destinations, the words, the preferences of this PC, what the panel says |
| `web/transport.js` | the only way to the panel: the key of the session, one question at a time |
| `web/pending.js` | what is waiting: the counts, the strip at the bottom, the list |
| `web/keyboard.js` | the picture of the keyboard, and what a brush does on it |
| `web/editor.js` | the first destination, and the preview of the screen |
| `web/lights.js` | the tab of the lights: its two modes, what the keyboard was told last, undo and redo |
| `web/history.js` | the way back, one gesture at a time |
| `web/colour.js` | a colour to choose: ready, any other, or its code |
| `web/screen.js` | the draft of the screen, as the page wishes it: a theme, the user's files, the layers. One preparation at a time, and the last wish |
| `web/review.js` | the draft, looked at before it is sent |
| `web/risk.js` | the word typed before a keyboard, or a write, nobody tried |
| `web/transfer.js` | a long write followed to its end |
| `web/repair.js` | the repair, looked at before it is sent |
| `web/player.js` | an animation, one picture at a time: the GIF, the boot animation |
| `web/media.js` | what the views of a file have in common: its name, another one, how it fits, whose picture it will be |
| `web/preferences.js` | the last destination: the settings of the keyboard and of this PC, and the two tabs below |
| `web/maintenance.js`, `web/log.js` | the state of the keyboard, its locks, the way to the repair, the report; the log |
| `web/about.js` | the three versions (panel, release, firmware), the notices, the licences |
| `web/fields.js` | the form of a feature that has no view of its own |
| `web/dom.js`, `web/icons.js` | buttons, tabs, lists, questions; the pictograms |
| `web/features.js` | puts the features in a page. Both interfaces use it |
| `web/form.js` | the form of the older interface |

## One source for the design

`page.py` reads `GK600_Tokens.json` at each request and gives it twice: to the style sheet as variables (`/app/tokens.css`), to
the modules as data (`app.tokens`). Change a value there, load the page again: it has changed everywhere.

| In the file | In the style sheet |
|---|---|
| `couleur.accentSurvol` | `--accent-survol` |
| `espacementPx` | `--space-4`, `--space-8`... |
| `textePx.corps` | `font: var(--text-corps) var(--font-interface)` |
| `rayonPx`, `ciblePx`, `contourPx`, `surfacePx`, `dureeMs` | the names in `SIZES` and `TIMES`, in `page.py` |

A new entry in one of these groups needs its name there; the test says so. When Windows asks for less motion, every duration is 0.

## One write for the whole screen

`04 38` always starts at address 0: a home picture alone still writes the menus again. So everything that changes on the
screen goes in one draft, one write and one restart:

```json
POST /api/screen {"theme": "studio", "lang": "en", "home": "file", "boot": "theme", "gif": false}
```

| | |
|---|---|
| `theme` | `null`: none is chosen. The menus this keyboard got last from the panel are written again as they are |
| `home`, `boot` | `file`: the user's, that waits. `theme`: the theme's. `kept`: the one the keyboard has; without a boot animation, the write stops before it |
| `gif` | the theme's, sent before the restart. Never in it unless it is asked for |

The standby clock goes with a chosen theme. Without one, it goes when its settings were changed, or when the write goes over it: it
is then written again with the settings the keyboard says it has.

What is ready is the state of the themes, `prepared`. `parts` says where each part of the screen will come from, read from the
bytes themselves: `theme`, `file`, `kept`, or `backup` (the panel does not know what this keyboard had there, and the
original of a GK600 takes its place: the page warns); `null`: this write does not touch it. `included`: the changes that go with it.
`device`: the keyboard it is for, when it holds something that keyboard had. `whole`: `false` when the older interface made it: it
sends the user's files one by one, so they are not in it, and it is left to it. A file that is left out does not wait any more, but
it stays ready: one click puts it back.

## The repair

It puts the menus, the icons, the home picture and the boot animation of a standard GK600 back, from the 16 MiB backup this PC
has: `[0, 0x3C0000)`, 960 pages. It is a write of the screen like any other: got ready, looked at, then sent as it was looked at.

| | |
|---|---|
| `POST /api/repair` | gets it ready: `{"id", "info": {"pages", "minutes"}, "preview"}`. Nothing is sent, nothing waits. `no_reference`: the backup is not whole |
| `GET /api/preview/<id>?view=home` | a picture of it, drawn from the bytes that will be written: `home`, `menus`, `boot` (the end of the animation), `play` (the animation) |
| `POST /api/job {"kind": "repair", "id": ..., "plug": ...}` | sends that one, to that keyboard. The older page gives no `id`: the same bytes, without looking |
| `POST /api/screen/drop` | nothing waits for the screen any more, all of it at once. The files of the user stay ready |

These pictures only exist on the PC of the user: MSI's are not in this project. The button that sends stays locked until the three
of them could be shown, and as long as something of the user waits for the same places: he looks at it, or drops it himself.

After a repair, the panel knows that this keyboard has the original menus: a home picture or a boot animation sent later is put
over them, and the draft does not say that something is lost. Whenever a write changes what a draft that waits was made with,
that draft is made again: an older theme does not come back with it.

## Rules

- What is shown is what the panel answered. The page counts nothing and remembers nothing about a keyboard. Only the language
  and the layout of the keys stay on this PC.
- A feature this keyboard does not have leaves no trace: no tab, no word, nothing to reach with the Tab key.
- A button that cannot be used keeps its place and the focus, and says why: `lock(button, true)` and `aria-describedby`, never
  `disabled`.
- Three marks on a key, never one for another: a small square is the colour of its light, an orange outline and an underlined name
  say it is selected, a light outline outside it has the focus. Everywhere else, a round orange dot: something is waiting there.
- One gesture is one change and one Ctrl+Z, however many keys it painted: the page shows it while the button is held, and tells the panel
  once it is released. A slider too. Nothing of this goes to the keyboard: only the button that sends does.
- What was not read is never shown as empty, and never painted on: one key would become the whole map, and wipe the others once sent. The
  panel reads it as soon as somebody looks at it, and keeps what is waiting.
- The word typed in a warning lifts a lock (`/api/risk`) and sends nothing. What sends (`/api/job`) is another click, with the number of
  what was looked at and of the keyboard it was looked at for. Anything else since, and it has to be looked at again.
- A write is over when the panel says `done`, not when its last page is acknowledged. After a failure nothing starts again on its own, and
  a GIF that went through is left out of the next draft.
- The Internet is only asked for something when the user opens the shared themes. Without it, everything else works. The notices
  about new versions are the panel's own: once a day at most, unless they are turned off. A link that leads out of the panel opens
  another window, when it is clicked, and never before (`away()` in `dom.js`).
- The log never leaves the PC by itself: the report says so, and shows what it holds before it is opened.
- Every text goes through `textContent`. The policy of the page refuses any script or style that is not a file of the panel.

## A view in this interface

As long as there are two interfaces, a feature can have two views: `view.js` for the older one, `view4.js` for this one. Same two
functions, same `ctx`, same `state`: see [gk600/features](../features/README.md). Without `view4.js`, `fields.js` draws a form from
the settings, in the sections that `feature.json` gives. A feature of the group `keyboard` is a part of the settings; one of the group
`screen` has a tab beside the themes; one of the group `light` is a mode of the lighting tab. This interface adds to `ctx`:

| `ctx` | |
|---|---|
| `ctx.ask({ title, text, yes })` | a question, made of three words of the page: a promise, `true` when the user agrees |
| `ctx.foot` | a form of the settings: the place of its buttons at the bottom of the window, when it is the only form |
| `ctx.scene` | a feature of the screen: a second place to draw in, under the keyboard |
| `ctx.show(address)` | a layer: the picture of the preview; `null`: the theme's own. The page gives the address back itself |
| `ctx.pick()`, `ctx.go(...path)` | opens the themes; any address of the screen: `ctx.go("theme", "shared")` |

A media (the GIF, the themes, the files of the user) also gets:

| `ctx` | |
|---|---|
| `ctx.over` | a place to draw in that takes the one of the keyboard. The address says what is open there, and `open(what)`, a third function of the view, is told (`null`: the keyboard is back) |
| `ctx.foot` | the place of its own button, at the bottom of the inspector. Left empty, the button that leads to the draft is there |
| `ctx.overlay` | a place over the preview, the size of the screen, for marks that must never be sent. They are placed in parts of it (`--x`, `--y`, `--w`, `--h`) |
| `ctx.tft` | the group `tft` of the design: the places of the battery and of the system strip |
| `ctx.screen` | the draft of the screen (`screen.js`): `change({ home: "theme" })`, `own(id)` once a file was chosen, `stop()` before something is dropped |
| `ctx.panel` | requests to the panel: `get(path)`, `post(path, body)`, `send(path, file)` |
| `ctx.draw(bitmap)`, `ctx.size` | an animation, drawn in the preview and on the small screen; the size of one picture |
| `ctx.send()` | what is ready, to the keyboard that is shown: a promise of the code of what went wrong, or `null` |
| `ctx.locked()`, `ctx.warn()` | is there something to accept before the keyboard can be used; the warning |
| `ctx.count(n)`, `ctx.minutes(n)` | a number, a duration, in the user's language |
| `ctx.now()`, `ctx.beside()` | asks the panel where it stands; in a narrow window, opens the inspector |

A layer can also export `summary(settings)`: `{ text, detail }`, what the draft says of it.

A mode of the lighting tab gets `ctx.keys` (the picture of the keyboard, and the brush), `ctx.change(data)` (one gesture: one change and one step
to go back) and a few more: the top of `lights.js` says it all. Any view can export `changed(state)`: what is waiting, in a few words, for the list.

## Trying it

Start `GK600-Panel.bat`, then open `http://127.0.0.1:47600/?ui=4` in a browser. An address can go straight to a place:
`#settings`, `#settings/maintenance`, `#editor/light/colours`, `#editor/light/lighting`, `#editor/screen/clock`, `#editor/screen/theme/shared`.

Checked by [`panneau/tests/test_ui4.py`](../../panneau/tests/test_ui4.py) (design, words, what the server gives, and to whom) and
in a browser: [`ui_test_ui4.py`](../../panneau/tests/ui_test_ui4.py) (sizes, marks, focus, what the keyboard receives),
[`ui_test_light.py`](../../panneau/tests/ui_test_light.py) (the brush, the effects, undo),
[`ui_test_gallery.py`](../../panneau/tests/ui_test_gallery.py) (the themes and the GIF),
[`ui_test_screen.py`](../../panneau/tests/ui_test_screen.py) (the draft, the warnings, the long writes),
[`ui_test_media.py`](../../panneau/tests/ui_test_media.py) (the user's files, from their tab to the keyboard) and
[`ui_test_maintenance.py`](../../panneau/tests/ui_test_maintenance.py) (the repair, the log, the locks, the versions). What a draft
holds, byte for byte: [`test_draft.py`](../../panneau/tests/test_draft.py); the repair, and what is known after it:
[`test_repair.py`](../../panneau/tests/test_repair.py).
