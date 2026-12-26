// SPDX-License-Identifier: MIT
/* lights.js - the tab of the lights. Its modes are the features of the group "light": a colour for each key, or one effect for
   the whole keyboard. The keyboard only does one of them at a time. What they have in common is here: which one is open, what is
   drawn on the keys and with what, what the keyboard was told last, and the way back from each gesture.

   A view gets, besides what every view gets (gk600/features/README.md):
     ctx.change(data)        one gesture of the user: one change that is not sent yet, and one step to go back
     ctx.keys                the picture of the keyboard: show(leds), what is drawn on it when this mode is open; use(brush), see
                             keyboard.js, and escape(), to put it down; list(), the keys of the layout that is shown; name(key);
                             chosen(), the selected one
     ctx.scene, ctx.foot     a place under the keyboard, and the one of its buttons at the bottom of the inspector
     ctx.back(data)          what is waiting is dropped for `data`, what the keyboard holds: a gesture too. null: nobody knows what it
                             holds, so there is no way back from that, and the user is asked first
     ctx.others()            is something else of this tab waiting?
     ctx.say(text)           for those who do not see what has just changed
   and can export:
     last(state)             what the keyboard was told last, in a few words, when it is about this mode
     means(data)             what counts when two of them are compared
     changed(state)          what is waiting, in a few words, for the list */

import { icon, lock, make, note, tabs } from "/app/dom.js";
import { History } from "/app/history.js";

/* What is shown can be changed: it was read from the keyboard on the cable (here), or it is all that anyone can know (its firmware
   does not give it back), or the user is already changing it. Never what is only a guess, or what another keyboard held: sending
   it would replace what is there. */
export const sure = (s, here = s.here) => s.pending || here && (!s.unread || !s.readable);

export class Lights {
  constructor(editor) {
    const { app } = editor;
    Object.assign(this, { app, editor, keyboard: editor.keyboard, modes: {}, sig: "" });
    for (const def of app.features.list) if (def.group === "light") this.modes[def.id] = { leds: null, brush: null, past: new History(), scene: make("div"), panel: make("div", { class: "stack", "data-feature": def.id }), foot: make("div", { class: "foot", hidden: true }) };
    this.ids = Object.keys(this.modes);
    this.mode = this.ids[0];
    this.build();
  }

  build() {
    const all = (what) => this.ids.map((id) => this.modes[id][what]);
    this.tabs = tabs(this.ids.map((id) => [id, "mode." + id]), (id) => this.app.go(["editor", "light", id]), { label: "light.mode", panel: "mode", cls: "modes" });
    this.panel = make("div", { id: "mode", role: "tabpanel" }, all("panel"));
    this.el = make("div", { class: "stack" }, make("header", { class: "row" }, make("h2", { t: "nav.lighting" })), this.ids.length > 1 && this.tabs.el, make("hr"), this.panel);
    this.feet = all("foot");

    this.told = note("info", { id: "light-told" });
    this.reread = make("button", { type: "button", class: "btn small", "data-do": "reread", "aria-describedby": "light-told", on: { click: () => this.now && this.app.features.read(this.now, true) } }, icon("refresh"), make("span", { t: "read_kb" }));
    this.under = make("div", { class: "stack" }, all("scene"), this.ids.length > 0 && make("div", { class: "row told" }, this.told, this.reread));

    const step = (pic, back, keys) => make("button", { type: "button", class: "icon-button", "data-do": pic, "aria-keyshortcuts": keys, on: { click: () => this.step(back) } }, icon(pic));
    this.back = step("undo", true, "Control+Z");
    this.again = step("redo", false, "Control+Y Control+Shift+Z");
    this.steps = make("div", { class: "ways-back", role: "group", "t-label": "light.steps" }, this.back, this.again);
    document.addEventListener("keydown", (e) => this.shortcut(e));
  }

  async mount() {
    const { app, keyboard } = this;
    for (const id of this.ids) {
      const mode = this.modes[id];
      await app.features.mount(id, mode.panel, { scene: mode.scene, foot: mode.foot, change: (data) => this.change(id, data), say: (text) => app.say(text), back: (data) => this.drop(id, data),
        others: () => this.ids.some((other) => other !== id && app.waits(other)),
        keys: { show: (leds) => { mode.leds = leds; this.draw(); }, use: (brush) => { mode.brush = brush; }, list: () => keyboard.lit, name: (idx) => keyboard.name(idx), chosen: () => this.editor.key } });
      const v = app.features.views.get(id);
      if (v && v.view.means) mode.past = new History(v.view.means);
    }
  }

  enter(id) { if (this.modes[id]) this.mode = id; }

  view(id) { return this.app.features.views.get(id); }
  sure(id) { const v = this.view(id); return !!v && !!v.state && sure(v.state, this.app.features.here(v)); }
  get now() { return this.view(this.mode); }
  get leds() { return this.ids.length ? this.modes[this.mode].leds : null; }
  get brush() { return this.ids.length ? this.modes[this.mode].brush : null; }
  /* This tab is what the user is looking at. */
  get open() { return this.editor.tab === "light" && this.app.path[0] === "editor" && !this.app.shown; }

  draw() {
    if (this.editor.tab !== "light") return;
    this.keyboard.use(this.brush);
    this.keyboard.show({ leds: this.leds, selected: this.editor.key });
  }

  /* ---------------------------------------------------------------- what the user does, and the way back */
  change(id, data) {
    const v = this.view(id);
    if (!v || !this.modes[id].past.add(v.state.data, data)) return false;
    this.app.features.draft(v, data);
    this.app.paint();
    return true;
  }

  async drop(id, data) {
    if (data) this.change(id, data);
    else if (await this.app.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) this.app.features.drop(this.view(id));
  }

  can(back) {
    const { past } = this.modes[this.mode] || {};
    return this.sure(this.mode) && (back ? past.done : past.undone).length > 0;
  }

  step(back) {
    if (!this.can(back) || this.keyboard.stroke) return;
    const { past } = this.modes[this.mode];
    this.app.features.draft(this.now, back ? past.back() : past.again());
    this.app.say(this.app.t(back ? "light.undone" : "light.redone"));
    this.app.paint();
  }

  shortcut(e) {
    if (!this.open || document.querySelector("dialog[open]")) return;
    const key = (e.key || "").toLowerCase(), field = e.target instanceof HTMLInputElement && e.target.type === "text";
    if (key === "escape" && this.brush) this.brush.escape();
    if (!(e.ctrlKey || e.metaKey) || e.altKey || (key !== "z" && key !== "y") || field) return;       // a field has its own way back
    e.preventDefault();
    this.step(key === "z" && !e.shiftKey);
  }

  /* ---------------------------------------------------------------- what is shown */
  update() {
    const { app, editor } = this;
    if (!this.ids.length) return;
    this.tabs.show(this.mode);
    this.panel.setAttribute("aria-labelledby", "mode-" + this.mode);
    for (const id of this.ids) {
      const { panel, scene, foot, past } = this.modes[id], here = id === this.mode;
      this.tabs.wait(id, app.waits(id));
      panel.hidden = scene.hidden = !here;
      foot.hidden = !here || editor.tab !== "light";
      if (this.sure(id)) past.check(this.view(id).state.data);
    }
    // the views are told when what is around them changes: the layout of the keys, the one that is selected, what else is waiting
    const sig = JSON.stringify([app.layout, editor.key, this.ids.map((id) => app.waits(id))]);
    if (sig !== this.sig) { this.sig = sig; for (const id of this.ids) app.features.repaint(id); }
    this.updateTold();
    for (const [b, back, word, none] of [[this.back, true, "light.undo", "light.noUndo"], [this.again, false, "light.redo", "light.noRedo"]]) {
      const on = this.can(back), text = app.t(on ? word : none);
      lock(b, !on);
      b.title = text; b.setAttribute("aria-label", text);
    }
  }

  /* What a program told the keyboard last. It may be doing something else: it does not say so. */
  updateTold() {
    const { app, now } = this, views = this.ids.map((id) => this.view(id)).filter((v) => v && v.state);
    const last = views.map((v) => (v.view.last ? v.view.last(v.state) : "")).find(Boolean), known = views.some((v) => !v.state.unread);
    const says = last ? app.t("light.last", { what: last }) : app.t(known ? "light.never" : "light.unread");
    this.told.lastChild.textContent = `${says} ${app.t("light.unseen")}`;
    lock(this.reread, !now || !now.state || app.why() || now.busy);
  }
}
