// SPDX-License-Identifier: MIT
/* modes.js - a tab of the editor made of the features of one group, one of them open at a time: the two ways of lighting the keyboard
   (lights.js), the two layers of its keys (keymap.js). What these tabs have in common is here: which one is open, its places in the
   page, what is drawn on the keys for it, and the way back from each gesture (history.js has the buttons).

   A view gets, besides what every view gets (gk600/features/README.md):
     ctx.change(data)        one gesture of the user: one change that is not sent yet, and one step to go back
     ctx.keys                the picture of the keyboard: show(marks), what is drawn on it when this mode is open; use(brush), see
                             keyboard.js, and escape(), to put it down; list(), the keys of the layout that is shown; name(key);
                             chosen(), the selected one
     ctx.scene, ctx.foot     a place under the keyboard, and the one of its buttons at the bottom of the inspector
     ctx.back(data)          what is waiting is dropped for `data`, what the keyboard holds: a gesture too. null: nobody knows what it
                             holds, so there is no way back from that, and the user is asked first
     ctx.others()            is something else of this tab waiting?
     ctx.say(text)           for those who do not see what has just changed
   and can export:
     means(data)             what counts when two of them are compared
     changed(state)          what is waiting, in a few words, for the list */

import { button, lock, make, pictogram, tabs } from "/app/dom.js";
import { History } from "/app/history.js";
import { KEEP } from "/app/shelf.js";

/* What is shown can be changed: it was read from the keyboard on the cable (here), or it is all that anyone can know (its firmware
   does not give it back), or the user is already changing it. Never what is only a guess, or what another keyboard held: sending
   it would replace what is there. */
export const sure = (s, here = s.here) => s.pending || here && (!s.unread || !s.readable);

export class Modes {
  /* group: the one of its features, and the name of the tab. label: what the choice between them is called; panel: the id of the place where
     the open one is. */
  constructor(editor, group, { label, panel }) {
    const { app } = editor, all = (what) => this.ids.map((id) => this.modes[id][what]);
    Object.assign(this, { app, editor, group, keyboard: editor.keyboard, modes: {}, sig: "" });
    for (const def of app.features.list) if (def.group === group) this.modes[def.id] = { marks: null, brush: null, past: new History(), scene: make("div"), panel: make("div", { class: "stack", "data-feature": def.id }), foot: make("div", { class: "foot", hidden: true }) };
    this.ids = Object.keys(this.modes);
    this.mode = this.ids[0];
    this.tabs = tabs(this.ids.map((id) => [id, "mode." + id]), (id) => app.go(this.place(id)), { label, panel, cls: "modes" });
    this.panel = make("div", { id: panel, role: "tabpanel" }, all("panel"));
    this.scenes = all("scene");
    this.feet = all("foot");
    this.reread = pictogram("reread", "refresh", "read_kb", () => this.now && app.features.read(this.now, true));
    this.keep = make("div", { class: "actions" }, this.reread, button("profile.save", () => app.shelf.keep(), { pic: "save", cls: "small", attrs: KEEP }));       // under the keyboard
  }

  async mount() {
    const { app, keyboard } = this;
    for (const id of this.ids) {
      const mode = this.modes[id];
      await app.features.mount(id, mode.panel, Object.assign({ scene: mode.scene, foot: mode.foot, change: (data) => this.change(id, data), say: (text) => app.say(text), back: (data) => this.drop(id, data),
        others: () => this.ids.some((other) => other !== id && app.waits(other)),
        keys: { show: (marks) => { mode.marks = marks; this.draw(); }, use: (brush) => { mode.brush = brush; }, list: () => keyboard.lit, name: (idx) => keyboard.name(idx), chosen: () => this.editor.key } }, this.more(id)));
      const v = this.view(id);
      if (v && v.view.means) mode.past = new History(v.view.means);
    }
  }

  more() { return {}; }                                    // (id): what a view of this tab gets besides

  enter(id) { if (this.modes[id]) this.mode = id; }
  place(id = this.mode) { return ["editor", this.group, id]; }                // the address of a mode

  view(id) { return this.app.features.views.get(id); }
  sure(id) { const v = this.view(id); return !!v && !!v.state && sure(v.state, this.app.features.here(v)); }
  get now() { return this.view(this.mode); }
  get marks() { return this.ids.length ? this.modes[this.mode].marks : null; }
  get brush() { return this.ids.length ? this.modes[this.mode].brush : null; }

  /* This tab is what the user is looking at. */
  get open() { return this.ids.length > 0 && this.editor.tab === this.group && this.app.path[0] === "editor" && !this.app.shown; }
  /* What Keyboard.show() gets when it is. */
  get picture() { return { selected: this.editor.key }; }

  draw() {
    if (this.editor.tab !== this.group) return;
    this.keyboard.use(this.brush);
    this.keyboard.show(this.picture);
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
    if (!this.can(back) || this.keyboard.stroke) return false;
    const { now } = this, { past } = this.modes[this.mode], was = now.state.data, data = back ? past.back() : past.again();
    this.app.features.draft(now, data);
    this.stepped(was, data);
    this.app.paint();
    return true;
  }

  stepped() { }                                            // (was, is): a tab may have something to show then

  /* ---------------------------------------------------------------- what is shown */
  update() {
    const { app, editor } = this;
    if (!this.ids.length) return;
    this.tabs.show(this.mode);
    this.panel.setAttribute("aria-labelledby", `${this.panel.id}-${this.mode}`);
    for (const id of this.ids) {
      const { panel, scene, foot, past } = this.modes[id], here = id === this.mode;
      this.tabs.wait(id, app.waits(id));
      panel.hidden = scene.hidden = !here;
      foot.hidden = !here || editor.tab !== this.group;
      if (this.sure(id)) past.check(this.view(id).state.data);
    }
    // the views are told when what is around them changes: the layout of the keys, the one that is selected, what else is waiting
    const sig = JSON.stringify(this.around);
    if (sig !== this.sig) { this.sig = sig; for (const id of this.ids) app.features.repaint(id); }
    if (this.open) app.features.show(this.mode);            // it is read now, and not when the panel says something next
    const { now } = this;
    this.reread.title = app.t("read_kb");
    lock(this.reread, !now || !now.state || app.why() || now.busy);
  }

  get around() { return [this.app.layout, this.editor.key, this.ids.map((id) => this.app.waits(id))]; }
}
