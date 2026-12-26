// SPDX-License-Identifier: MIT
/* keymap.js - the tab of the keys: what each one does. The keyboard has two layers, the main one and the one of Fn, each in a block of its own
   and sent on its own: they are the features of the group "keys", and the switch between them is under the keyboard. What this tab has in
   common with the one of the lights is in modes.js; the view of a layer, in remap.js.

   A view also gets ctx.words (actions.js); ctx.macros (macros.js), and ctx.need(yes): what is in them has to be known, or not any more; and
   ctx.pick(key), which selects a key. What it draws on the keys: { hold, words }, see Keyboard.show(). It can export spot(state): the number of a
   key that was changed, to open it from the list of what is waiting. */

import { Words, sign } from "/app/actions.js";
import { make } from "/app/dom.js";
import { Macros } from "/app/macros.js";
import { Modes } from "/app/modes.js";

export class Keymap extends Modes {
  constructor(editor) {
    super(editor, "keys", { label: "keys.layer", panel: "layer" });
    this.macros = new Macros(this.app);
    this.words = new Words(this.app, this.macros);
    this.el = make("div", { class: "stack about" }, this.panel);
    this.under = make("section", { class: "card layers" }, make("header", { class: "row" }, make("h2", { t: "keys.layer" }), this.tabs.el, this.reread), this.scenes);
  }

  async mount() {
    await this.macros.mount();
    await super.mount();
  }

  more(id) { return { words: this.words, macros: this.macros, need: (yes) => { if (yes !== this.modes[id].needs) { this.modes[id].needs = yes; this.look(); } }, pick: (key) => this.editor.pick(key) }; }

  /* key: a number, from the address. It may be one that the layout does not have: nothing is selected then. */
  enter(id, key) {
    super.enter(id);
    if (/^\d+$/.test(key || "")) this.editor.key = Number(key);
  }

  place(id) { const { key } = this.editor; return [...super.place(id), ...(key == null ? [] : [String(key)])]; }

  update() {
    super.update();
    this.look();
  }

  look() { if (this.open && this.modes[this.mode].needs) this.macros.look(); }

  get picture() { return { does: this.marks, selected: this.editor.key }; }
  get around() { return [...super.around, this.macros.sig]; }

  /* The way back may be about another key than the selected one: that one is selected, so that the user sees what has just changed. */
  stepped({ actions: a }, { actions: b }) {
    const keys = Object.keys({ ...a, ...b }).filter((k) => sign(a[k]) !== sign(b[k]));
    if (keys.length !== 1) return;
    this.editor.key = Number(keys[0]);
    this.app.go(this.place());
  }
}
