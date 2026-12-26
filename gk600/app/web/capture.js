// SPDX-License-Identifier: MIT
/* capture.js - what the user presses: a key, or a shortcut, to give it to another key (listen); or everything, one event after the other, for a
   macro (record). Only while somebody listens, only in this window, and nothing is kept of it here. The browser says where a key is
   (KeyboardEvent.code), whatever is printed on it: so does a keyboard over USB, with a number, its usage. The names are in the panel's
   catalogue. */

import { CTRL } from "/app/actions.js";

const LEFT = { ctrlKey: 1, shiftKey: 2, altKey: 4, metaKey: 8 }, ALT_GR = 64;               // bits, as in actions.py
const TOGETHER_MS = 30;                                    // the Ctrl that Windows adds before Alt Gr comes with it: nobody is that fast
const row = (first, names) => names.map((name, i) => [name, first + i]);
const some = (name, from, to) => Array.from({ length: to - from + 1 }, (_, i) => name + (from + i));

/* KeyboardEvent.code -> usage. */
export const USAGES = new Map([
  ...row(0x04, Array.from("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (c) => "Key" + c)),
  ...row(0x1e, [...some("Digit", 1, 9), "Digit0", "Enter", "Escape", "Backspace", "Tab", "Space", "Minus", "Equal", "BracketLeft", "BracketRight", "Backslash"]),
  ...row(0x33, ["Semicolon", "Quote", "Backquote", "Comma", "Period", "Slash", "CapsLock", ...some("F", 1, 12), "PrintScreen", "ScrollLock", "Pause", "Insert", "Home", "PageUp", "Delete", "End", "PageDown",
    "ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "NumLock", "NumpadDivide", "NumpadMultiply", "NumpadSubtract", "NumpadAdd", "NumpadEnter", ...some("Numpad", 1, 9), "Numpad0", "NumpadDecimal", "IntlBackslash", "ContextMenu"]),
  ...row(0x68, some("F", 13, 24)),
  ...row(CTRL, ["ControlLeft", "ShiftLeft", "AltLeft", "MetaLeft", "ControlRight", "ShiftRight", "AltRight", "MetaRight"]),
]);

/* heard({ mods, code }): a key with what was held; or, once they are released, Ctrl, Shift, Alt or Win without any other key (code: 0). ended(why):
   the user pressed Escape alone ("escape"), did something else with the mouse than on the button (within) that began this ("elsewhere"), or this
   window is not the one he types in any more ("away"): Windows keeps some shortcuts for itself. Returns stop(), which says nothing to anybody. */
export function listen({ within, heard, ended }) {
  let held = 0;                                            // which ones of Ctrl, Shift, Alt, Win went down since
  const all = [[window, "keydown", down], [window, "keyup", up], [window, "blur", away], [document, "visibilitychange", () => { if (document.hidden) away(); }],
    [window, "pointerdown", (e) => { if (!within.contains(e.target)) over(ended, "elsewhere"); }]];
  const stop = () => { for (const [target, type, f] of all) target.removeEventListener(type, f, true); };
  const over = (tell, what) => { stop(); tell(what); };
  const ours = (e) => { e.preventDefault(); e.stopImmediatePropagation(); return USAGES.get(e.code); };
  function away() { over(ended, "away"); }

  function down(e) {
    const code = ours(e);
    if (e.repeat || code === undefined) return;            // the key that pressed the button may still be down
    if (code >= CTRL) {
      held |= 1 << (code - CTRL);
      if (e.key === "AltGraph") held &= ~LEFT.ctrlKey;     // Windows says Ctrl, then Alt, for AltGr
      return;
    }
    let mods = Object.keys(LEFT).reduce((bits, name) => bits | (e[name] ? LEFT[name] : 0), 0);
    if (e.getModifierState("AltGraph")) mods = mods & ~(LEFT.ctrlKey | LEFT.altKey) | ALT_GR;
    if (e.code === "Escape" && !mods) over(ended, "escape"); else over(heard, { mods, code });
  }

  function up(e) {
    const code = ours(e);
    if (e.code === "PrintScreen") over(heard, { mods: 0, code });                             // Windows only says that it was released
    else if (code >= CTRL && held) over(heard, { mods: held, code: 0 });
  }

  for (const [target, type, f] of all) target.addEventListener(type, f, true);
  return stop;
}

/* Every key that goes down and up, in order. heard(all): all of them since the beginning, { t: "down" or "up", code, at }, at in ms. zone: the
   part of the page that has the focus meanwhile. ended(why): Escape ("escape"), or the focus went somewhere else, in this page or out of it
   ("lost"): another window, another tab, a shortcut that Windows keeps for itself. Nothing that is pressed does anything else here, and nothing
   is pressed again. Returns stop(), which says nothing to anybody. */
export function record({ zone, heard, ended }) {
  const all = [], down = new Set();
  const targets = [[window, "keydown", press], [window, "keyup", lift], [window, "blur", lost], [document, "visibilitychange", () => { if (document.hidden) lost(); }],
    [zone, "focusout", (e) => { if (!zone.contains(e.relatedTarget)) lost(); }]];
  const stop = () => { for (const [target, type, f] of targets) target.removeEventListener(type, f, true); };
  const over = (why) => { stop(); ended(why); };
  const ours = (e) => { e.preventDefault(); e.stopImmediatePropagation(); return e.isComposing ? undefined : USAGES.get(e.code); };
  const add = (t, code, e) => { all.push({ t, code, at: e.timeStamp }); };
  function lost() { over("lost"); }

  function press(e) {
    const code = ours(e), last = all[all.length - 1];
    if (e.code === "Escape") { over("escape"); return; }
    if (e.repeat || code === undefined || down.has(code)) return;
    // Windows says Ctrl, then Alt, for Alt Gr: there was no Ctrl
    if (e.key === "AltGraph" && last && last.t === "down" && last.code === CTRL && e.timeStamp - last.at < TOGETHER_MS) { all.pop(); down.delete(CTRL); }
    down.add(code);
    add("down", code, e);
    heard(all);
  }

  /* The key that pressed the button was already down: its release is not a part of it. */
  function lift(e) {
    const code = ours(e), late = e.code === "PrintScreen" && !down.has(code);                 // Windows only says that this one was released
    if (late) add("down", code, e);
    if (!down.delete(code) && !late) return;
    add("up", code, e);
    heard(all);
  }

  for (const [target, type, f] of targets) target.addEventListener(type, f, true);
  return stop;
}
