// SPDX-License-Identifier: MIT
/* lights.js - the tab of the lights: a colour for each key, or one effect for the whole keyboard. The keyboard only does one of them at a
   time. What this tab has in common with the one of the keys is in modes.js; what is its own is here: what the keyboard was told last.

   Besides what modes.js says, a view can export last(state): what the keyboard was told last, in a few words, when it is about this
   mode. What it draws on the keys: { key number: "#rrggbb" }, or null when no light is known. */

import { make, note } from "/app/dom.js";
import { Modes } from "/app/modes.js";

export class Lights extends Modes {
  constructor(editor) {
    super(editor, "light", { label: "light.mode", panel: "mode" });
    const some = this.ids.length > 0;
    this.el = make("div", { class: "stack" }, make("header", { class: "row" }, make("h2", { t: "nav.lighting" })), this.ids.length > 1 && this.tabs.el, make("hr"), this.panel);
    this.told = note("info", { id: "light-told" });
    this.reread.setAttribute("aria-describedby", "light-told");
    this.under = make("div", { class: "stack" }, this.scenes, some && make("div", { class: "row told" }, this.told, this.reread));
  }

  get picture() { return { leds: this.marks, selected: this.editor.key }; }

  update() {
    super.update();
    this.updateTold();
  }

  /* What a program told the keyboard last. It may be doing something else: it does not say so. */
  updateTold() {
    const { app } = this, views = this.ids.map((id) => this.view(id)).filter((v) => v && v.state);
    const last = views.map((v) => (v.view.last ? v.view.last(v.state) : "")).find(Boolean), known = views.some((v) => !v.state.unread);
    const says = last ? app.t("light.last", { what: last }) : app.t(known ? "light.never" : "light.unread");
    this.told.lastChild.textContent = `${says} ${app.t("light.unseen")}`;
  }
}
