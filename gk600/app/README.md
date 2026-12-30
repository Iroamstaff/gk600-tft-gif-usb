# gk600/app: what the panel shows

The page of the panel is here, and what goes over several features. It opens at `/`, in a window of its own. The one of versions 1.x,
[`panneau/web/index.html`](../../panneau/web/index.html), stays at `/?ui=1` for now, with a link in the About tab of both; it knows nothing
of what came after it.

Four destinations. The editor: the picture of the keyboard, with three tabs: what each key does, its light, the screen (the
gallery, the GIF, the user's own home picture and boot animation, the standby clock). The macros. The profiles. The settings: the
keyboard's, then the state of the keyboard, its locks, the repair and the log, then the versions. Under them, one strip says what is
waiting to be sent.

| File | What it holds |
|---|---|
| `GK600_Tokens.json` | the design: colours, sizes, fonts, durations. The only copy |
| `fr.json`, `en.json` | the words of the interface, and a sentence `e_<code>` for each error. Each feature has its own words, in its folder |
| `news.json` | the version of the panel, written nowhere else, and what it brought. The older page has the same list, and the test compares them |
| `page.py` | gives the browser the page, its style sheet, its modules and its icon; `release()` is the version |
| `draft.py` | the draft of the screen: everything one write puts on it, and where each part comes from. The repair is one too: the backup as it is |
| `profiles.py` | the profiles of this PC, one file each, and the backup the panel makes of each keyboard by itself |
| `clips.py` | the GIFs and the boot animations of the community's gallery that are on this PC, and the checks they go through |
| `windows.py` | what is asked of Windows itself: a shortcut on the desktop, a folder in the Explorer, which browser opens the panel, the black window closed with it, the icon beside the clock |
| `background.py` | the panel without its window, as long as a live feature is turned on: when that icon is there, what its menu does |
| `web/index.html`, `web/main.js` | nothing much: the second one draws the panel in the first |
| `web/gk600.ico`, `web/icon.png` | the logo, for the window, the taskbar and the shortcut |
| `web/panel.css` | the style sheet. It holds no colour and no pixel, only names that come from the design |
| `web/shell.js` | the frame: the destinations, the words, the preferences of this PC, what the panel says |
| `web/transport.js` | the only way to the panel: the key of the session, one question at a time |
| `web/pending.js` | what is waiting: the counts, the strip at the bottom, the list |
| `web/keyboard.js` | the picture of the keyboard, and what a brush does on it |
| `web/editor.js` | the first destination, and the preview of the screen |
| `web/modes.js` | what the tabs of the keys and of the lights have in common: one mode, or one layer, open at a time, and the way back from each gesture. `sure(state)`: may it be changed? Only what was read, or what waits already |
| `web/lights.js` | the tab of the lights: its two modes, what the keyboard was told last |
| `web/keymap.js`, `web/remap.js`, `web/assign.js` | the tab of the keys; the view of a layer; the form with everything that can be given to a key |
| `web/capture.js` | what the user presses: a key or a shortcut (`listen()`), or everything, for a macro (`record()`) |
| `web/actions.js` | what a key does, in words: `app.names` |
| `web/macros.js` | the macros, for the whole page (`app.macros`): what is in each slot, which keys play it, how much room they take, the way from a key to the place where they are made, and back |
| `web/sequences.js`, `web/events.js`, `web/steps.js` | the second destination; the macro that is open, event after event; what is computed from them |
| `web/shelf.js` | the profiles, for the whole page (`app.shelf`): the list, which one the keyboard has, what can be done with them |
| `web/profiles.js`, `web/packing.js` | the third destination; what goes in a profile and what comes out of it, and the windows that ask first |
| `web/gallery.js` | the gallery: the lists of the community and of this PC, their filter, what is installed and loaded in the draft |
| `web/history.js` | the way back, one gesture at a time, and its two buttons |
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
| `web/about.js`, `web/update.js` | the versions, the notices, the shortcut, the licences; a newer version, in three steps the user does himself |
| `web/fields.js` | the form of a feature that has no view of its own |
| `web/dom.js`, `web/icons.js` | buttons, tabs, lists, menus, questions, the inspector that comes over a narrow window (`Drawer`); the pictograms |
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

## The profiles

A profile is a file of `panneau/state/profiles`, format 1: from one to six blocks of the keyboard, never none, each one the way its feature
takes it, without the `{actions}` or `{macros}` around it. What is not in it stays as it is. Nothing of the screen goes in one.

| | |
|---|---|
| `GET /api/profiles` | `blocks`: the six names, in the order they are written; `profiles`, the newest first: `id` (the name of its file), `name`, `saved`, `backup`, `parts`, and `holds`: for each block, does the keyboard have the same thing (`null` as long as it was not read)? Not a word to the keyboard |
| `POST /api/profiles/get`, `delete` | `{"id": ...}`. An id that is not a file of that folder: `bad_request` |
| `POST /api/profiles/save` | `{"profile": {...}}`: always another file. Each block is checked first. The mark of the automatic backups is taken away: only the panel makes these |
| `POST /api/profiles/apply` | `{"id": ..., "plug": 3}`: its blocks, one after the other, each one confirmed by the keyboard. Not all or nothing: when one of them fails, the ones before it are written, and the page has the keyboard read again to compare. Another keyboard since: `risk_changed` |

A table of colours without any colour is left out everywhere: sent, it would turn all the lights off. Opened as changes that wait, the colours
and the mode that shows them are one change; where the keyboard has these colours already, only the mode is left to wait.

The first time a block is read since a keyboard was plugged in, it goes in the automatic backup of that keyboard, with its raw bytes. The file
is only written once there is something in it that no backup has, and that the panel did not send itself.

## The gallery

Three types in one list, [`community-themes/index.json`](../../community-themes/README.md): a GIF, a boot animation, a theme. An entry without a
type, or of one this panel does not know, is left out before anything else in it is looked at. The list is only asked for when the user
opens it, then kept for ten minutes.

| | |
|---|---|
| `GET /api/community` | `items`: each one with `installed`, `update` and `clash` (a theme of the panel has that name). `themes`: the same, for the older page |
| `POST /api/community/install` | `{"id", "load", "replace", "lang"}`: downloaded, compared with the size and the SHA-256 of the list, checked, kept in `panneau/state/clips/<type>/<id>/` (a theme, with the other ones). `load`: then ready in the draft, like a file of the user |
| `POST /api/community/load`, `remove` | `{"type", "id"}`: one of this PC, without the Internet. Removed, it stays in the draft it is in |
| `GET /api/community/clip/<type>/<id>` | its picture |

When something waits in the draft already, a file or the boot animation of a theme, the answer is `draft_waits` before anything is downloaded,
unless `replace` is `true`: the page asks. A shared GIF takes 255 places at most, a boot animation 72, and is refused above that; a file of the
user himself is made lighter instead. `add_theme.py`, the tool of the maintainer, has the same checks (`clips.check()`). Nothing of
all this goes to the keyboard: that is always another click.

To try it without publishing anything: [`panneau/tests/Essai-galerie.bat`](../../panneau/tests/Essai-galerie.bat).

## Windows, and a newer version

The panel asks GitHub for the number of the last release once a day at most, unless the user turned it off, and never downloads nor replaces
one of its own files. The window of `update.js` leads him: his browser downloads the ZIP, the Explorer opens the folder it goes in, the
panel stops, and that window stays to say how to finish. `panneau/state` is not in the ZIP: nothing of the user's is replaced.

| | |
|---|---|
| `POST /api/shortcut` | the shortcut on the desktop: `GK600-Panel.bat`, its window in the taskbar, the logo |
| `POST /api/update/folder` | the folder the ZIP goes in, over the other windows |
| `POST /api/close` | stops the panel, for good. Refused during a long write (`busy`). `{"update": false}`: not to put a newer version over it, and its black window does not say how |

`windows_only` on another system; `windows` in `GET /api/status` says whether to show these buttons. The page opens in a window of its own with
Edge, or with Chrome when Edge is missing and Chrome is the browser of the user; otherwise in a tab. The black window of the launcher
closes with the panel when it is in the taskbar and nothing went wrong. A whole update can be played on a copy of the panel:
[`panneau/tests/Essai-mise-a-jour.bat`](../../panneau/tests/Essai-mise-a-jour.bat).

The panel stops by itself a few seconds after its page is closed (`POST /api/bye`; a page that comes back cancels it), or when no page
has asked for anything for five minutes; never during a long write. Started while it runs, it finds the other one by `GET /api/ping` on
port 47600, opens its page and ends there. When another program holds that port, it takes any free one.

## Without its window

A feature that follows the PC, the microphone or the volume, has to go on once the window is closed. So, as long as one is turned on and the
keyboard can do it, there is an icon beside the clock of Windows, and the panel does not stop. When none is, nothing of this exists: no icon, no
thread, and the panel stops as above. The same when the taskbar does not take the icon, or on another system: a panel that nobody can see never
stays.

A click on the icon opens the window, or brings it to the front. Its menu: open the panel, pause the widgets or take them up again, quit
(grey during a long write). Turned off with the window closed, the last feature takes the icon with it, and the panel stops a few seconds later. When it stops, what is
on the keyboard's screen goes first, then the icon, the server and the working folder in TEMP; also when the black window is closed by hand, or when
the user closes his session: Windows leaves a few seconds.

| | |
|---|---|
| `background` in `GET /api/status` | `on`: a live feature is turned on, and this keyboard can do it, or may. `paused`: by the user. `tray`: the icon is there, the window can be closed. `lang`: the one of the menu |
| `POST /api/background` | `{"paused": true}`, `{"lang": "fr"}`: what is given changes. Without a language, the menu speaks the one of Windows |

The words of the menu are the `tray.*` of `fr.json` and `en.json`. The features themselves: `POST /api/features/<id>/set`, see
[gk600/core](../core/README.md#what-follows-the-pc).

## Rules

- What is shown is what the panel answered. The page counts nothing and remembers nothing about a keyboard. Only the language
  and the layout of the keys stay on this PC.
- The address says where the user is, down to what is open: the page can be loaded again there.
- A feature this keyboard does not have leaves no trace: no tab, no word, nothing to reach with the Tab key.
- A button that cannot be used keeps its place and the focus, and says why: `lock(button, true)` and `aria-describedby`, never
  `disabled`.
- Three marks on a key, never one for another: a small square is the colour of its light, an orange outline and an underlined name
  say it is selected, a light outline outside it has the focus. Everywhere else, a round orange dot: something is waiting there.
- One gesture is one change and one Ctrl+Z, however many keys it painted: the page shows it while the button is held, and tells the panel
  once it is released. A slider too. Nothing of this goes to the keyboard: only the button that sends does.
- What was not read is never shown as empty, and never changed: one key would become the whole map, or the whole layer, and wipe the others
  once sent. The panel reads it as soon as somebody looks at it, and keeps what is waiting.
- A choice that is not whole yet, a shortcut without a key or a macro without its slot, is shown and changes nothing.
- A key never plays a slot without a macro: the firmware does not look ([TECHNICAL.md](../../TECHNICAL.md#keys-macros-colours-and-settings)).
  An empty slot cannot be given to a key, the macros go before the layer that plays them, and before one goes away the keys that
  still play it are named, in the keyboard as in what waits, with the layers nobody could read.
- The keys of the user are listened to only when he asked for it, in this window, until he does anything else.
- The word typed in a warning lifts a lock (`/api/risk`) and sends nothing. What sends (`/api/job`) is another click, with the number of
  what was looked at and of the keyboard it was looked at for. Anything else since, and it has to be looked at again.
- A write is over when the panel says `done`, not when its last page is acknowledged. After a failure nothing starts again on its own, and
  a GIF that went through is left out of the next draft.
- The Internet is only asked for something when the user opens the gallery of the community. Without it, everything else works. The notices
  about new versions are the panel's own: once a day at most, unless they are turned off. A link that leads out of the panel opens
  another window, when it is clicked, and never before (`away()` in `dom.js`).
- Three marks, never one for another: an orange dot, something waits; a hollow grey ring, there is a newer version, and nothing waits.
- The log never leaves the PC by itself: the report says so, and shows what it holds before it is opened.
- Every text goes through `textContent`. The policy of the page refuses any script or style that is not a file of the panel.

## A view in this interface

As long as there are two interfaces, a feature can have two views: `view4.js` for this one, `view.js` for the older one. Same two
functions, same `ctx`, same `state`: see [gk600/features](../features/README.md). Without `view4.js`, `fields.js` draws a form from
the settings, in the sections that `feature.json` gives. A feature of the group `keyboard` is a part of the settings; one of the group
`screen` has a tab beside the gallery; one of the group `light` is a mode of the lighting tab, one of the group `keys` a layer of the tab
of the keys; `macros` has a destination of its own. This interface adds to `ctx`:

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

A mode of the lights and a layer of the keys get `ctx.keys` (the picture of the keyboard, and the brush), `ctx.change(data)` (one gesture: one change
and one step to go back) and a few more: the top of `modes.js` says it all. A layer also gets:

| `ctx` | |
|---|---|
| `ctx.words` | `app.names`: what a key does, in words, and the lists to choose from |
| `ctx.macros` | `app.macros`: what is in each slot, and the way to the place where they are made |
| `ctx.need(yes)` | what is in the macros has to be known (or not any more): the panel reads them |
| `ctx.pick(key)` | selects a key |

The view of the macros gets what the top of `sequences.js` lists. Any view can export `changed(state)`, what is waiting, in a few words, for the
list; `means(data)`, what counts when two of them are compared; `spot(state)`, what was changed first, to open it from the list.

For the whole page: `app.names`, `app.macros`, `app.shelf` (the profiles; Ctrl + S is `app.shelf.keep()`), `app.confirm({ word, parts })` (said for a
moment in the strip), `app.ended()` (the user stopped the panel: nothing is asked to it any more).

## Trying it

Start `GK600-Panel.bat`. An address can go straight to a place:

| | |
|---|---|
| `#editor/keys/fnkeys/6` | a key, in a layer (`keys`, `fnkeys`) |
| `#editor/light/colours`, `#editor/light/lighting` | the lights |
| `#editor/screen/clock` | a tab of the screen (`theme`, `gif`, `home`, `boot`, `clock`) |
| `#editor/screen/theme/shared-gif` | the gallery: `local` or `shared`, and the type (`gif`, `boot`, `theme`; all of them without it); `import`: a theme from a file |
| `#macros/02`, `#profiles/<id>` | a macro, a profile |
| `#settings/keyboard`, `#settings/maintenance`, `#settings/about` | the settings |

Checked by [`panneau/tests/test_ui4.py`](../../panneau/tests/test_ui4.py) (design, words, what the server gives, and to whom) and
in a browser: [`ui_test_ui4.py`](../../panneau/tests/ui_test_ui4.py) (sizes, marks, focus, what the keyboard receives),
[`ui_test_keys.py`](../../panneau/tests/ui_test_keys.py) (the two layers, what is pressed, undo),
[`ui_test_macros.py`](../../panneau/tests/ui_test_macros.py) (recorded, made by hand, simulated, taken away; from a key and back),
[`ui_test_light.py`](../../panneau/tests/ui_test_light.py) (the brush, the effects, undo),
[`ui_test_gallery.py`](../../panneau/tests/ui_test_gallery.py) and [`ui_test_community.py`](../../panneau/tests/ui_test_community.py) (the themes and the
GIF; what is shared), [`ui_test_screen.py`](../../panneau/tests/ui_test_screen.py) (the draft, the warnings, the long writes),
[`ui_test_media.py`](../../panneau/tests/ui_test_media.py) (the user's files, from their tab to the keyboard),
[`ui_test_profiles4.py`](../../panneau/tests/ui_test_profiles4.py) (kept, imported, opened, applied, interrupted),
[`ui_test_maintenance.py`](../../panneau/tests/ui_test_maintenance.py) (the repair, the log, the locks) and
[`ui_test_about.py`](../../panneau/tests/ui_test_about.py) (the versions, the shortcut, the guided update). Without a browser: what a draft
holds, byte for byte, [`test_draft.py`](../../panneau/tests/test_draft.py); the repair, and what is known after it,
[`test_repair.py`](../../panneau/tests/test_repair.py); the profiles, [`test_profiles.py`](../../panneau/tests/test_profiles.py); the gallery,
[`test_community.py`](../../panneau/tests/test_community.py); Windows, [`test_windows.py`](../../panneau/tests/test_windows.py).
