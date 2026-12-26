// SPDX-License-Identifier: MIT
/* steps.js - the steps of a macro, the way people think of them: something that is pressed or released, and how long to wait after it. That
   pair is a row. What the steps are, and what the keyboard makes of them, is said in gk600/features/macros/steps.py. Nothing here knows the
   page, nor the panel. */

const PRESSES = ["down", "mdown"], RELEASES = ["up", "mup"], CTRL = 0xe0;

/* A pause; one that the panel gives back in bytes too (no program of ours writes it that long, or that short). How long it is, in ms: 28 bits, the
   low ones first. */
export const isPause = (s) => s.t === "delay" || s.t === "raw" && s.bytes[6] === "5";
export const pause = (ms) => ({ t: "delay", ms });
export const length = (s) => (s.t === "delay" ? s.ms : parseInt(s.bytes.match(/../g).reverse().join("").slice(1), 16));

/* Steps -> rows: { event, pause }. event: null for a pause that nothing comes before, at the very beginning; pause: null, for a moment, as long as
   the panel did not say which one there is. */
export function rows(steps) {
  const out = [];
  for (const s of steps || []) {
    const last = out[out.length - 1];
    if (!isPause(s)) out.push({ event: s, pause: null });
    else if (last && !last.pause) last.pause = s;
    else out.push({ event: null, pause: s });
  }
  return out;
}

export const flat = (all) => all.flatMap((r) => [r.event, r.pause].filter(Boolean));
export const events = (steps) => (steps || []).filter((s) => !isPause(s)).length;

/* What an event is about: a key, or a button of the mouse. A step nobody knows is about nothing. */
export const what = (s) => s.code ?? s.button;
export const presses = (s) => PRESSES.includes(s.t);
export const releases = (s) => RELEASES.includes(s.t);
const one = (key, up) => (typeof key === "string" ? { t: up ? "mup" : "mdown", button: key } : { t: up ? "up" : "down", code: key });

/* The keys and the buttons that are still down once all of it was played, in the order they were pressed. */
export function left(all) {
  const down = new Set();
  for (const { event } of all) if (event && presses(event)) down.add(what(event)); else if (event && releases(event)) down.delete(what(event));
  return [...down];
}

/* Events one after the other: so long between two of them, and the shortest pause after the last one, which the keyboard does not play. */
export const spaced = (list, ms, shortest) => list.map((event, i) => ({ event, pause: pause(i < list.length - 1 ? ms : shortest) }));

/* The keys that are down are released, the last one first. */
export const release = (keys) => [...keys].reverse().map((key) => one(key, true));

/* keys: pressed one after the other, then released. "down", "up": only half of it. */
export const press = (keys, how) => [...(how === "up" ? [] : keys.map((key) => one(key))), ...(how === "down" ? [] : release(keys))];

/* What a shortcut is made of: what is held (its bits, as in actions.py), then the key. */
export const keysOf = ({ mods, code }) => [0, 1, 2, 3, 4, 5, 6, 7].filter((i) => mods & (1 << i)).map((i) => CTRL + i).concat(code || []);

/* How long the keyboard takes to play them once, in ms: the pause after the last event is not played. */
export const lasts = (all) => all.slice(0, -1).reduce((ms, r) => ms + (r.pause ? length(r.pause) : 0), 0);
