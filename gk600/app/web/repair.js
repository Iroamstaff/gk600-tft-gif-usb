// SPDX-License-Identifier: MIT
/* repair.js - the repair of the screen, looked at before it is sent (board 31): the menus, the icons, the home picture and the
   boot animation of a GK600, from the backup this PC has. Its pictures are drawn by the panel from the very bytes that will be
   written: none of them is in this project.

   Same rule as for a draft (review.js): what is looked at is one thing that was prepared, for the keyboard with that number. It
   can only be sent with the whole backup, once its pictures were there to be seen, and when nothing of the user waits for the
   same places: he looks at his draft, or drops it, nothing goes away without him. The GIF is somewhere else: the one of the
   keyboard stays, and one that waits is not concerned. */

import { Picture, button, chip, choice, fact, icon, lock, make, note } from "/app/dom.js";
import { nameOf } from "/app/keyboard.js";

const VIEWS = [["home", "part.home"], ["menus", "repair.menus"], ["boot", "part.boot"]];
export const REFERENCE = { full: ["check", "prefs.full"], menus: ["warning", "prefs.partial"] }, NONE = ["warning", "prefs.noReference"];

export class Repair {
  constructor(app) {
    Object.assign(this, { app, ready: null, seen: null, wrong: null, turn: 0, view: "home", pictures: {} });
    const picture = (id) => { this.pictures[id] = new Picture(app.panel.get, "thumb"); return this.pictures[id].el; };
    const line = (id, mark, title, text, ...more) => make("div", { class: "line", "data-line": id }, mark, make("span", { class: "what" }, title, text), more);
    this.back = make("button", { type: "button", class: "back", on: { click: () => app.hide() } }, icon("back"), make("span", { t: "prefs.maintenance" }));
    this.title = make("h1", { tabindex: "-1", t: "repair.title" });
    this.names = make("p");
    this.conflict = make("div", { class: "alert", "data-role": "conflict", hidden: true }, icon("warning"), make("div", {}, make("strong", { t: "repair.conflict" }), this.names,
      make("div", { class: "actions" }, button("tft.reviewAgain", () => this.look(), { pic: "back", cls: "small", attrs: { "data-do": "draft" } }), this.out = button("repair.drop", () => this.drop(), { pic: "close", cls: "small quiet", attrs: { "data-do": "drop" } }))));
    this.own = make("div", { class: "alert", "data-role": "own", hidden: true }, icon("warning"), make("div", {}, make("p", { t: "repair.own" })));
    this.goes = make("strong"); this.gone = make("span"); this.theme = make("span", { class: "measure" });
    this.scene = make("section", { class: "scene" }, make("div", { class: "row" }, this.back, chip({ t: "tft.restart" }, "power")), this.title, make("p", { class: "lead", t: "repair.lead" }), this.conflict, this.own,
      make("div", { class: "card lines tight" }, line("menus", picture("menus"), make("strong", { t: "repair.menus" }), make("span", { t: "repair.standard" })),
        line("home", picture("home"), make("strong", { t: "part.home" }), make("span", { t: "repair.standard" })),
        line("boot", picture("boot"), make("strong", { t: "part.boot" }), make("span", { t: "repair.animation" })),
        line("theme", make("span", { class: "tile" }, icon("layers")), this.goes, this.gone, this.theme),
        line("kept", make("span", { class: "tile" }, icon("check")), make("strong", { t: "repair.kept" }), make("span", { t: "repair.stays" }))),
      note("info", { t: "repair.flash" }));

    const [w, h] = app.tokens.tft.tramePx;
    this.model = make("h2"); this.ids = make("p", { class: "measure" });
    this.views = choice(VIEWS.map(([id, word]) => [id, make("span", { t: word })]), (id) => { this.view = id; this.update(); }, { class: "seg words", "t-label": "repair.preview" });
    this.large = new Picture(app.panel.get, "tft");
    this.reference = chip(); this.pages = make("span", { class: "measure" }); this.time = make("span", { class: "measure" });
    this.why = note("info", { id: "repair-why" });
    this.go = button("repair.title", () => this.act(), { pic: "refresh", cls: "main", attrs: { "aria-describedby": "repair-why", "data-do": "repair" } });
    this.side = make("aside", { class: "inspector", "t-label": "tft.target" }, make("div", { class: "panel" }, make("div", { class: "stack target" }, make("p", { class: "eyebrow", t: "tft.target" }), this.model, this.ids,
      this.views.el, this.large.el, make("p", { class: "caption" }, make("span", { t: "repair.drawn" }), make("span", { class: "measure" }, `${w} × ${h} px`)),
      make("div", { class: "facts" }, fact("prefs.reference", this.reference), fact("repair.command", make("span", { class: "measure" }, "04 38")), fact("nav.tft", this.pages), fact("tft.estimate", this.time)))),
    make("div", { class: "foot" }, this.why, this.go));
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  /* ---------------------------------------------------------------- what is being looked at */
  enter() { this.title.focus(); this.check(); }

  /* The panel gets it ready, and its pictures are waited for: what could not be seen cannot be sent. */
  async check() {
    const { app } = this, turn = ++this.turn;
    let ready = null, wrong = null;
    this.seen = this.wrong = null;
    this.update();
    try { ready = await app.panel.post("/api/repair"); } catch (e) { wrong = "e_" + e.key; }
    if (turn !== this.turn || app.shown !== "repair") return;
    this.ready = ready;
    const there = await Promise.all(VIEWS.map(([view]) => this.pictures[view].show(ready && `${ready.preview}?view=${view}`, ready && ready.id)));
    if (turn !== this.turn || app.shown !== "repair") return;
    if (ready && !there.every(Boolean)) wrong = "repair.noPicture";
    const kb = app.status.keyboard;
    this.wrong = wrong;
    this.seen = wrong ? null : { item: ready.id, plug: kb ? kb.plug : null };
    this.update();
  }

  /* What waits for the places it goes over: the theme, the user's files, the layers. */
  waiting() { const { app } = this, parts = app.screen.parts.map((def) => def.id); return app.status.pending.filter((id) => parts.includes(id)); }

  look() {
    const { app } = this;
    app.go(["editor", "screen", this.waiting()[0]]);
    if (app.screen.wanted) app.show("review");
  }

  async drop() {
    const { app } = this;
    if (!await app.ask({ title: "repair.drop", text: "repair.dropText", yes: "repair.drop" })) return;
    await app.screen.drop();
    this.title.focus();                                    // the button that was used is gone
  }

  /* ---------------------------------------------------------------- the last button */
  /* What it does now: [what, its words, why, pictogram]. what: null, it waits. */
  next() {
    const { app, seen } = this, { status } = app, kb = status.keyboard, send = "repair.title", lift = app.lifts(true);
    if (status.reference !== "full") return [null, send, app.t("repair.needsAll"), "lock"];
    if (!(lift && lift.scope === "all") && app.why()) return [null, send, app.why(), "lock"];
    if (this.waiting().length) return [null, send, app.t("repair.resolve"), "lock"];
    if (this.wrong) return ["check", "tft.again", app.t(this.wrong), "warning"];
    if (!seen) return [null, send, app.t("tft.wait"), "info"];
    if (kb.plug !== seen.plug) return ["check", "tft.again", app.t("tft.moved"), "warning"];
    if (lift) return ["warn", "risk.warning", app.t("risk.why." + (lift.scope === "all" ? "all" : lift.level)), "lock"];
    return ["send", send, app.t(kb.risk ? "tft.readyRisk" : "tft.ready"), kb.risk ? "lock" : "info"];
  }

  async act() {
    const [what] = this.next(), { app, seen } = this;
    if (what === "check") this.check();
    else if (what === "warn") { await app.warn(true, app.t("repair.about")); this.update(); }
    else if (what === "send") {
      const error = await app.transfer.start("repair", seen.item, seen.plug);
      if (error === "file_again") this.check();            // it was looked at in another window since: once more, then another click
      else if (error) { this.wrong = "e_" + error; this.update(); }
    }
  }

  /* ---------------------------------------------------------------- what is shown */
  update() {
    const { app, ready, view } = this, { status } = app, t = (k, p) => app.t(k, p);
    if (!status) return;
    const kb = status.keyboard, waiting = this.waiting(), [what, word, why, pic] = this.next(), clock = app.has("clock"), { held } = app.screen.state("theme") || {};
    this.conflict.hidden = !waiting.length;
    lock(this.out, app.busy);
    this.names.textContent = t("repair.conflictText", { names: waiting.map((id) => `${app.nameOf(id)} · ${status.features[id].changes ?? t("pending.unknown")}`).join(" / ") });
    this.own.hidden = !(kb && kb.needs.screen === "replace");
    this.goes.textContent = t(clock ? "repair.themeClock" : "part.theme");
    this.gone.textContent = t(clock ? "repair.goneBoth" : "repair.gone");
    this.theme.textContent = held ? held.name : "";

    this.model.textContent = nameOf(kb, app);
    this.ids.textContent = kb ? `${kb.vid}:${kb.pid} / ${kb.firmware}` : "";
    const [mark, state] = REFERENCE[status.reference] || NONE, moves = view === "boot" && !matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.reference.set(mark, t(state));
    this.views.show(view);
    this.large.show(ready && `${ready.preview}?view=${moves ? "play" : view}`, ready && ready.id + view);
    this.pages.textContent = ready ? t("tft.pages", { n: ready.info.pages }) : "";
    this.time.textContent = ready ? app.minutes(ready.info.minutes) : "";

    lock(this.go, !what || app.transfer.starting);
    this.go.classList.toggle("main", what !== "check");
    this.go.firstChild.replaceWith(icon(what === "warn" || pic === "lock" && !what ? "lock" : "refresh"));
    this.go.lastChild.textContent = t(word);
    this.why.firstChild.replaceWith(icon(pic));
    this.why.lastChild.textContent = why;
  }
}
