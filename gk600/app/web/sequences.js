// SPDX-License-Identifier: MIT
/* sequences.js - the second destination: the macros. What they are is drawn by their feature (gk600/features/macros/view4.js); what is here is
   the place around it: the slot that is open (its number is in the address), the way back from each gesture, and the way back to a key, for the
   user who came from one.

   Its view gets, besides what every view gets (gk600/features/README.md):
     ctx.tools, ctx.scene     a place beside the title, and the one of the list
     ctx.low, ctx.foot        a place that stays in sight under the list, and the one of its buttons at the bottom of the inspector
     ctx.slot(), ctx.open(slot, clicked)      the one that is open, or null; another one
     ctx.shown()              is it what the user looks at?
     ctx.change(data)         one gesture of the user: one change that is not sent yet, and one step to go back
     ctx.back(data)           what is waiting is dropped for `data`, what the keyboard holds; null: nobody knows, and the user is asked first
     ctx.words, ctx.macros    what things are called (actions.js); who plays what, how much room it takes (macros.js)
     ctx.from()               the key the user came from, or null; ctx.key(one) goes to a key that plays a macro, ctx.layer(def) names a layer
     ctx.reread()             the macros and both layers, once more from the keyboard
     ctx.drawn()              it has just drawn something else: what is around it may have to follow
     ctx.say(text)            for those who do not see what has just changed
   and exports, besides means(data), changed(state) and spot(state):
     rest()                   the user goes somewhere else: whatever is going on stops
     recording()              the keys of the user are being listened to */

import { Drawer, icon, make, say, tool } from "/app/dom.js";
import { History, Steps } from "/app/history.js";
import { sure } from "/app/modes.js";

export class Sequences {
  constructor(app) {
    Object.assign(this, { app, macros: app.macros, slot: null, past: new History(), wrong: "", sig: "" });
    this.steps = new Steps(app, () => (this.open ? this : null));
    this.drawer = new Drawer(app, () => this.scene.querySelector("[aria-current]"));
    this.build();
  }

  build() {
    this.tools = make("div", { class: "tools" }, this.steps.el);
    this.scene = make("div", { class: "stack" });
    this.choose = tool("give", "back", "", () => this.give());
    this.leaving = make("button", { type: "button", class: "btn quiet", "data-do": "return", t: "seq.leave", on: { click: () => this.macros.give() } });
    this.from = make("strong"); this.why = make("span", { class: "help", "aria-live": "polite" });
    this.bar = make("section", { class: "card shared", hidden: true, "t-label": "seq.bar" }, icon("keyboard"), make("div", { class: "what" }, this.from, this.why), make("div", { class: "actions" }, this.leaving, this.choose));
    this.low = make("div", { class: "low" }, this.bar);
    this.panel = make("div", { class: "stack", "data-feature": "macros" });
    this.foot = make("div", { class: "foot" });
    this.el = make("div", { class: "place over sequences" }, make("section", { class: "scene" }, make("header", { class: "head" }, make("h1", { t: "nav.macros" }), make("div", { class: "actions" }, this.drawer.opener(), this.tools)), this.scene, this.low), this.drawer.draw(this.panel, this.foot));
  }

  async mount() {
    const { app, macros } = this, { features } = app;
    await features.mount("macros", this.panel, {
      tools: this.tools, scene: this.scene, low: this.low, foot: this.foot, words: app.names, macros, ask: app.ask,
      slot: () => this.slot, open: (slot, clicked) => this.show(slot, clicked), shown: () => this.open, say: (text) => app.say(text),
      change: (data) => this.change(data), back: (data) => this.drop(data), reread: () => this.reread(), drawn: () => this.follow(),
      from: () => macros.from, key: ({ layer, key }) => macros.toKey(layer, key), layer: (def) => features.t(def, "title"),
    });
    if (this.view) this.past = new History(this.view.view.means);
  }

  get view() { return this.app.features.views.get("macros"); }
  get sure() { const v = this.view; return !!v && !!v.state && sure(v.state, this.app.features.here(v)); }
  get open() { const { app } = this; return app.path[0] === "macros" && !app.shown; }
  get recording() { return !!this.view && this.view.view.recording(); }

  /* ---------------------------------------------------------------- where the user is */
  /* number: the slot, 01 to 100, from the address. was: the destination the user comes from: only edit() of macros.js, which comes after this,
     knows of a key. */
  enter([number], was) {
    if (was !== "macros") this.macros.from = null;
    this.leave();
    if (/^\d{2,3}$/.test(number || "") && this.macros.has(Number(number) - 1)) this.slot = Number(number) - 1;
    else if (this.slot !== null) this.app.address(["macros", this.macros.at(this.slot).number]);
    this.update();
  }

  /* The user looks at something else: his keys are not listened to any more. */
  leave() { this.wrong = this.sig = ""; if (this.view) this.view.view.rest(); }

  /* The one that is open. On a narrow window it comes over the list; on a very narrow one it is below it. */
  show(slot, clicked) {
    const from = document.activeElement;
    this.app.go(["macros", this.macros.at(slot).number]);
    if (clicked) this.drawer.open(from);
    if (clicked && this.app.width === "tall") this.panel.parentElement.scrollIntoView({ block: "start" });
  }

  /* For somebody who has just come: the one that is open, or a new one. */
  focus() { (this.scene.querySelector("[aria-current]") || this.tools.querySelector("[data-do=new]")).focus(); }

  /* ---------------------------------------------------------------- what the user does, and the way back */
  /* There is no way back to what nobody is sure of: it would take the place of the whole table. */
  change(data) {
    const { view: v, past, app } = this;
    if (!this.sure) past.clear(); else if (!past.add(v.state.data, data)) return false;
    app.features.draft(v, data);
    app.paint();
    return true;
  }

  async drop(data) {
    if (data) this.change(data);
    else if (await this.app.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) this.app.features.drop(this.view);
  }

  can(back) { return this.sure && !this.recording && (back ? this.past.done : this.past.undone).length > 0; }

  /* The macro that comes back, or goes, is the one that is shown then. */
  step(back) {
    if (!this.can(back)) return false;
    const { view: v, past, app } = this, was = v.state.data.macros, data = back ? past.back() : past.again();
    app.features.draft(v, data);
    const differ = Array.from({ length: Math.max(was.length, data.macros.length) }, (_, i) => i).filter((i) => JSON.stringify(was[i] || null) !== JSON.stringify(data.macros[i] || null));
    if (differ.length === 1 && differ[0] !== this.slot) this.show(differ[0]);
    app.paint();
    return true;
  }

  async reread() {
    const { features } = this.app;
    this.leave();
    for (const id of ["macros", ...this.macros.layers.map((def) => def.id)]) { const v = features.views.get(id); if (v) await features.read(v, true); }
  }

  /* ---------------------------------------------------------------- back to the key */
  /* This macro, for the key the user came from. The panel is asked where the layer stands first: another keyboard, another layout or another
     action since then, and the user decides again. Nothing goes to the keyboard. */
  async give() {
    const { app, macros, slot, macros: { from } } = this;
    this.leave();
    if (this.same) { macros.give(); return; }
    await app.features.saved();
    await app.features.fresh(from.layer);
    if (macros.from !== from || this.slot !== slot || !this.open) return;                      // the user did not wait
    const why = macros.differs, { empty } = macros.at(slot);
    if (why === "unread" || empty || macros.full) { this.wrong = why === "unread" ? "seq.unread" : ""; app.paint(); return; }
    if (why && !await app.ask({ title: "seq.changed", yes: "seq.anyway", body: [app.t("seq.changed." + why, { key: from.name }), app.t("seq.now", { key: from.name, does: app.names.line(macros.does) })] })) return;
    if (macros.from === from && this.slot === slot && this.open && !macros.at(slot).empty && !macros.full && macros.differs !== "unread") macros.give(slot);
  }

  /* The key already plays the one that is open. */
  get same() { const { does, from } = this.macros; return !!from && !!does && does.type === "macro" && does.index === this.slot; }

  /* ---------------------------------------------------------------- what is shown */
  get around() {
    const { app, macros, slot } = this, states = macros.layers.map((def) => { const v = app.features.views.get(def.id); return v && v.state && [v.state.rev, v.busy, app.features.here(v)]; });
    return [app.layout, app.lang, slot, macros.from, states];
  }

  update() {
    const { app, macros, view: v } = this;
    if (!v || !v.state) return;
    if (macros.known && this.slot !== null && !macros.has(this.slot)) this.slot = null;            // it was beyond the last one, and it is gone
    if (this.slot === null && macros.known) { const first = macros.slots.find((s) => !s.empty); if (first) { this.slot = first.index; app.address(["macros", first.number]); } }
    if (this.sure) this.past.check(v.state.data);
    app.features.show("macros");                           // read now, and not when the panel says something next; then whoever plays them
    if (macros.known || !macros.readable) macros.lookAtKeys();
    const sig = JSON.stringify(this.around);
    if (sig !== this.sig) {
      this.sig = sig;
      app.features.repaint("macros");
      const line = this.slot !== this.seen && this.scene.querySelector("[aria-current]");
      if (line) { this.seen = this.slot; line.scrollIntoView({ block: "nearest" }); }             // it may be far down the list
    }
    this.follow();
  }

  follow() { this.steps.update(); this.showBar(); }

  /* Only for the user who came from a key. */
  showBar() {
    const { app, macros, macros: { from }, slot, same } = this, t = (word, params) => app.t("seq." + word, params), at = slot === null ? null : macros.at(slot);
    this.bar.hidden = !from;
    if (!from) return;
    if (macros.differs !== "unread") this.wrong = "";
    const stops = same ? "" : !at ? "pick" : at.empty ? "empty" : macros.full ? "full" : this.recording ? "recording" : "";
    this.from.textContent = t("from." + from.layer);
    this.why.textContent = this.wrong ? app.t(this.wrong) : stops ? t(stops) : same ? t(at.waits ? "first" : "ready", { key: from.name }) : t("why");
    say(this.choose, t(same ? "return" : "choose", { key: from.name }));
    this.choose.classList.toggle("main", same && !at.waits);
    this.leaving.hidden = same;
    this.choose.setAttribute("aria-disabled", !!stops);
  }
}
