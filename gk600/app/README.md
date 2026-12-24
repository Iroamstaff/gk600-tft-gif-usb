# gk600/app: what the panel shows

Two interfaces for now, one page each. `/` is the older one, [`panneau/web/index.html`](../../panneau/web/index.html): it opens by
default and does everything. `/?ui=4` is the new one, drawn from the design of step 4 and built part by part. It
replaces the other once it does all that the other does. What it cannot do yet, it says, with a way to the older one.

So far: the frame with its four destinations, what is waiting to be sent, the picture of the keyboard with the light of each
key, the keyboard's settings and the standby clock.

| File | What it holds |
|---|---|
| `GK600_Tokens.json` | the design: colours, sizes, fonts, durations. The only copy |
| `fr.json`, `en.json` | the words of the interface, and a sentence `e_<code>` for each error. Each feature has its own words, in its folder |
| `page.py` | gives the browser the page, its style sheet and its modules |
| `web/index.html` | nothing much: `main.js` draws the panel in it |
| `web/panel.css` | the style sheet. It holds no colour and no pixel, only names that come from the design |
| `web/shell.js` | the frame: the destinations, the words, the preferences of this PC, what the panel says |
| `web/transport.js` | the only way to the panel: the key of the session, one question at a time |
| `web/pending.js` | what is waiting: the counts, the strip at the bottom, the list |
| `web/keyboard.js` | the picture of the keyboard |
| `web/editor.js`, `web/screen.js` | the first destination; the preview of the screen and the theme that is ready |
| `web/preferences.js` | the last destination |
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

## Rules

- What is shown is what the panel answered. The page counts nothing and remembers nothing about a keyboard. Only the language
  and the layout of the keys stay on this PC.
- A feature this keyboard does not have leaves no trace: no tab, no word, nothing to reach with the Tab key.
- A button that cannot be used keeps its place and the focus, and says why: `lock(button, true)` and `aria-describedby`, never
  `disabled`.
- Three marks on a key, never one for another: a small square is the colour of its light, an orange outline and an underlined name
  say it is selected, a light outline outside it has the focus. Everywhere else, a round orange dot: something is waiting there.
- Every text goes through `textContent`. The policy of the page refuses any script or style that is not a file of the panel.

## A view in this interface

As long as there are two interfaces, a feature can have two views: `view.js` for the older one, `view4.js` for this one. Same two
functions, same `ctx`, same `state`: see [gk600/features](../features/README.md). Without `view4.js`, `fields.js` draws a form from
the settings, in the sections that `feature.json` gives. A feature of the group `keyboard` is a part of the settings; one of the group
`screen` has a tab beside the themes. This interface adds to `ctx`:

| `ctx` | |
|---|---|
| `ctx.ask({ title, text, yes })` | a question, made of three words of the page: a promise, `true` when the user agrees |
| `ctx.foot` | a form of the settings: the place of its buttons at the bottom of the window, when it is the only form |
| `ctx.scene` | a layer of the screen: a second place to draw in, under the keyboard |
| `ctx.show(address)` | a layer: the picture of the preview; `null`: the theme's own. The page gives the address back itself |
| `ctx.pick()` | a layer: opens the themes |

## Trying it

Start `GK600-Panel.bat`, then open `http://127.0.0.1:47600/?ui=4` in a browser. An address can go straight to a place:
`#settings`, `#editor/light`, `#editor/screen/clock`.

Checked by [`panneau/tests/test_ui4.py`](../../panneau/tests/test_ui4.py) (design, words, what the server gives, and to whom) and
[`ui_test_ui4.py`](../../panneau/tests/ui_test_ui4.py) (the same in a browser: sizes, marks, focus, what the keyboard receives).
