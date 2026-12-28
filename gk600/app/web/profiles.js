// SPDX-License-Identifier: MIT
/* profiles.js - the third destination: the profiles of this PC, and the backups the panel makes by itself (board 20). Looking at one of them says
   nothing to the keyboard. What they are and what is done with them is in shelf.js; the windows that ask first, in packing.js. The address holds
   the one that is open. */

import { Drawer, button, chip, icon, lock, make, note, picker, say, tool } from "/app/dom.js";
import { Blocks } from "/app/packing.js";
import { several } from "/app/pending.js";
import { KEEP } from "/app/shelf.js";

const FEW = 5;                                             // how many backups are shown at first: there is one more each time the panel is started

/* An id, from its address. */
function plain(part) {
  try { return decodeURIComponent(part || ""); } catch (e) { return ""; }
}

export class Profiles {
  constructor(app) {
    Object.assign(this, { app, shelf: app.shelf, id: null, all: false, sig: "" });
    this.drawer = new Drawer(app, () => this.scene.querySelector("[aria-current]"));
    this.build();
  }

  build() {
    const { app, shelf } = this;
    this.file = picker(".json,application/json", (file) => shelf.bring(file));
    this.bring = button("profile.import", () => this.file.click(), { pic: "receive", cls: "small", attrs: { "data-do": "import" } });
    this.keep = button("profile.save", () => shelf.keep(), { pic: "save", cls: "small", attrs: KEEP });
    this.count = chip();
    this.mine = make("section", { class: "card slots", "data-role": "mine" });
    this.read = tool("read", "refresh", "small", () => shelf.readAll());
    this.backups = make("div");
    this.more = make("button", { type: "button", class: "link", "data-do": "more", on: { click: () => { this.all = !this.all; this.update(); } } }, icon("down"), make("span"));
    this.lost = make("div", { class: "alert", "data-role": "lost", role: "alert", hidden: true }, icon("warning"), make("div", {}, make("strong", { t: "profile.lost" }), this.lostWhy = make("p")), button("nav.retry", () => shelf.load(), { pic: "refresh", cls: "small", attrs: { "data-do": "retry" } }));
    this.told = make("div", { class: "alert", "data-role": "told", hidden: true }, icon("info"), make("div", {}, make("p")));
    this.scene = make("section", { class: "scene" },
      make("header", { class: "head" }, make("h1", { t: "nav.profiles" }), make("div", { class: "actions" }, this.drawer.opener(), this.bring, this.keep, this.file)),
      make("p", { class: "lead", t: "profile.scope" }), this.lost, this.told,
      make("header", { class: "row" }, make("h2", { t: "profile.pc" }), this.count), this.mine,
      make("header", { class: "row" }, make("h2", { t: "profile.auto" }), this.read),
      make("section", { class: "card slots", "data-role": "backups" }, this.backups, this.more, note("info", { t: "profile.limit" })));

    this.kind = make("p", { class: "eyebrow" }); this.name = make("h2"); this.when = make("p", { class: "measure" });
    this.blocks = new Blocks(app);
    this.light = note("info", { t: "profile.lighting" });
    const act = (word, pic, what, run) => button(word, () => { const p = this.open; if (p) run(p); }, { pic, cls: "small", attrs: { "data-do": what } });
    this.pair = make("div", { class: "pair" }, act("profile.export", "send", "export", (p) => shelf.give(p)), act("profile.delete", "trash", "delete", (p) => this.remove(p)));
    this.one = make("div", { class: "stack" }, this.kind, this.name, this.when, make("hr"), this.blocks.el, make("hr"), this.light, this.pair);
    this.none = make("p", { class: "lead", t: "profile.pick" });
    this.why = note("lock", { id: "profile-why" });
    this.draft = tool("propose", "folder", "", () => { const p = this.open; if (p) shelf.open(p); });
    this.apply = tool("apply", "send", "main", () => { const p = this.open; if (p) shelf.apply(p); }, { "aria-describedby": "profile-why" });
    this.foot = make("div", { class: "foot" }, this.why, this.draft, this.apply);
    this.el = make("div", { class: "place over profiles" }, this.scene, this.drawer.draw(make("div", { class: "about" }, this.one, this.none), this.foot));
  }

  /* The one that is open, as the panel says it is. */
  get open() { return this.shelf.get(this.id); }

  enter([id], was) {
    if (id) this.id = plain(id); else if (this.open) this.app.address(this.shelf.place(this.open));                  // it was left there
    if (was !== "profiles") { this.shelf.told = null; this.shelf.load(); }         // another window may have kept one
    this.update();
  }

  /* The one the user picks. On a narrow window it comes over the list; on a very narrow one it is below it. */
  pick(p) {
    const from = document.activeElement;
    this.shelf.told = null;
    this.app.go(this.shelf.place(p));
    this.drawer.open(from);
    if (this.app.width === "tall") this.one.scrollIntoView({ block: "start" });
  }

  /* The next one takes its place, in the list and under the focus. */
  async remove(p) {
    const { shelf } = this, group = p.backup ? shelf.backups : shelf.mine, at = group.findIndex((x) => x.id === p.id);
    if (!await shelf.remove(p)) return;
    const next = p.backup ? shelf.backups : shelf.mine, other = next[Math.min(at, next.length - 1)];
    this.id = other ? other.id : null;
    this.app.go(other ? shelf.place(other) : ["profiles"]);
    if (this.el.hasAttribute("data-open")) this.drawer.close();
    (this.scene.querySelector("[aria-current]") || this.keep).focus();
  }

  /* ---------------------------------------------------------------- what is shown */
  update() {
    const { app, shelf } = this, { list, mine, backups, lost, told, busy } = shelf, t = (word, params) => app.t(word, params);
    if (list && !this.open) {                              // none yet, or it is gone: the one the keyboard has, or the newest
      const first = shelf.current || mine[0] || backups[0] || null;
      this.id = first ? first.id : null;
      if (app.path[0] === "profiles") app.address(first ? shelf.place(first) : ["profiles"]);
    }
    this.lost.hidden = !lost;
    if (lost) this.lostWhy.textContent = [app.sentence(lost), list && t("profile.stale")].filter(Boolean).join(" ");
    this.told.hidden = !told;
    if (told) { this.told.firstChild.replaceWith(icon(told.pic)); this.told.querySelector("p").textContent = t(told.word, told.params); }
    this.count.hidden = !mine.length;
    this.count.says.textContent = t(...several("profile.count", mine.length));
    this.drawLists(list, mine, backups);

    const why = app.why(), reading = busy === "all";
    say(this.read, t(reading ? "profile.reading" : "profile.read"));
    lock(this.read, why || busy || !list);
    lock(this.keep, !list);
    lock(this.bring, !list);
    this.drawOpen(this.open, why);
  }

  drawLists(list, mine, backups) {
    const { app, shelf, all, id } = this, t = (word, params) => app.t(word, params), at = backups.findIndex((p) => p.id === id);
    const few = all || at >= FEW ? backups : backups.slice(0, FEW), rest = backups.length - FEW;
    const sig = JSON.stringify([app.lang, id, list && [mine, few].map((group) => group.map((p) => [p.id, p.name, p.saved, p.parts])), rest]);
    if (sig === this.sig) return;
    this.sig = sig;
    const focused = this.scene.contains(document.activeElement) && document.activeElement.dataset.profile;
    const line = (p) => make("button", { type: "button", class: "line", "data-profile": p.id, "aria-current": p.id === id ? "true" : null, on: { click: () => this.pick(p) } }, icon(p.backup ? "save" : "layers"),
      make("span", { class: "what" }, make("strong", {}, make("span", { class: "name" }, shelf.name(p))), make("span", {}, p.backup ? [shelf.hour(p.saved), p.parts.length && shelf.sentence(p.parts)].filter(Boolean).join(" · ") : shelf.when(p.saved))),
      make("span", { class: "measure" }, t(...several("profile.blocks", p.parts.length))), icon("next"));
    const says = (word) => make("p", { class: "lead" }, t(word));
    this.mine.replaceChildren(...(mine.length ? mine.map(line) : [says(list ? "profile.none" : "state.reading")]));
    this.backups.replaceChildren(...(few.length ? few.map(line) : [says(list ? "profile.noBackup" : "state.reading")]));
    this.more.hidden = rest <= 0 || at >= FEW;
    this.more.toggleAttribute("data-on", all);
    this.more.setAttribute("aria-expanded", all);
    say(this.more, all ? t("profile.less") : t(...several("profile.more", Math.max(rest, 0))));
    if (focused) this.scene.querySelector(`[data-profile="${CSS.escape(focused)}"]`)?.focus();
  }

  drawOpen(p, why) {
    const { app, shelf } = this, { busy } = shelf, t = (word, params) => app.t(word, params);
    this.one.hidden = this.foot.hidden = !p;
    this.none.hidden = !!p;
    if (!p) return;
    this.kind.textContent = t(p.backup ? "profile.automatic" : "profile.local");
    if (this.name.textContent !== shelf.name(p)) this.name.textContent = shelf.name(p);
    this.when.textContent = shelf.full(p.saved);
    this.blocks.show(p.parts.map((id) => ({ id, text: p.holds[id] ? t("profile.held") : "" })));
    this.light.hidden = !p.parts.includes("lighting");
    const empty = !p.parts.length;
    for (const b of this.pair.children) lock(b, !!busy);
    lock(this.draft, !!busy || empty);
    lock(this.apply, !!busy || empty || why);
    say(this.draft, t("profile.open"));
    say(this.apply, t("profile.apply"));
    const says = shelf.opening ? t("profile.reading") : why;
    this.why.hidden = !says;
    this.why.firstChild.replaceWith(icon(shelf.opening ? "refresh" : "lock"));
    say(this.why, says);
  }
}
