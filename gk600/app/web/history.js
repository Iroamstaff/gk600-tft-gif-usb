// SPDX-License-Identifier: MIT
/* history.js - the way back from what the user did, one gesture at a time, and its two buttons. It only knows this page, and says nothing to
   the keyboard: going back is one more change that is not sent yet. */

import { icon, lock, make } from "/app/dom.js";

const LIMIT = 200, TYPED = ["text", "number"];              // the fields where Ctrl+Z is about what is typed

export class History {
  /* means(data): what counts when two of them are compared. */
  constructor(means = (data) => data) { this.means = means; this.clear(); }

  clear() { this.done = []; this.undone = []; }
  same(a, b) { return JSON.stringify(this.means(a)) === JSON.stringify(this.means(b)); }

  /* One gesture. false: it came to nothing. */
  add(before, after) {
    if (this.same(before, after)) return false;
    this.done.push({ before, after });
    if (this.done.length > LIMIT) this.done.shift();
    this.undone = [];
    return true;
  }

  /* What to show instead, or null. */
  back() { const step = this.done.pop(); if (step) this.undone.push(step); return step ? step.before : null; }
  again() { const step = this.undone.pop(); if (step) this.done.push(step); return step ? step.after : null; }

  /* What is shown now. When it is not what the last gesture left, something else came since (another keyboard, a profile): going
     back from there would mix the two. */
  check(data) {
    const last = this.done[this.done.length - 1], next = this.undone[this.undone.length - 1];
    if ((last && !this.same(last.after, data)) || (next && !this.same(next.before, data))) this.clear();
  }
}

/* The two buttons and their shortcuts. tab(): the tab the user is looking at, or null when it has no way back. It has can(back) and step(back),
   and maybe a brush that Escape puts down. */
export class Steps {
  constructor(app, tab) {
    const step = (pic, back, keys) => make("button", { type: "button", class: "icon-button", "data-do": pic, "aria-keyshortcuts": keys, on: { click: () => this.step(back) } }, icon(pic));
    Object.assign(this, { app, tab, undo: step("undo", true, "Control+Z"), redo: step("redo", false, "Control+Y Control+Shift+Z") });
    this.el = make("div", { class: "ways-back", role: "group", "t-label": "steps.name" }, this.undo, this.redo);
    document.addEventListener("keydown", (e) => this.shortcut(e));
  }

  step(back) {
    const tab = this.tab();
    if (tab && tab.step(back)) this.app.say(this.app.t(back ? "steps.undone" : "steps.redone"));
  }

  shortcut(e) {
    const tab = this.tab(), key = (e.key || "").toLowerCase();
    if (!tab || document.querySelector("dialog[open]")) return;
    if (key === "escape" && tab.brush) tab.brush.escape();
    if (!(e.ctrlKey || e.metaKey) || e.altKey || (key !== "z" && key !== "y") || e.target instanceof HTMLInputElement && TYPED.includes(e.target.type)) return;
    e.preventDefault();
    this.step(key === "z" && !e.shiftKey);
  }

  update() {
    const tab = this.tab();
    for (const [b, back, word, none] of [[this.undo, true, "steps.undo", "steps.noUndo"], [this.redo, false, "steps.redo", "steps.noRedo"]]) {
      const on = !!tab && tab.can(back), text = this.app.t(on ? word : none);
      lock(b, !on);
      b.title = text; b.setAttribute("aria-label", text);
    }
  }
}
