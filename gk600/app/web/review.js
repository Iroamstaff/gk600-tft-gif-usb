// SPDX-License-Identifier: MIT
/* review.js - the draft of the screen, checked before it is sent: everything one write puts on the screen, a line for each
   part, and on the right the keyboard it goes to. Its pictures are drawn by the panel from the very bytes that are ready.

   What the user looks at is one thing that was prepared, for the keyboard with that number (link.plug). Anything else
   there, or another keyboard, and it has to be looked at again: `seen` says what was checked. The last button only shows
   once nothing is missing any more, and sends nothing else than what was checked. */

import { Picture, button, chip, fact, icon, lock, make, note, tick } from "/app/dom.js";
import { nameOf } from "/app/keyboard.js";
import { missing } from "/app/risk.js";

const PICS = { home: "image", boot: "play" };

export class Review {
  constructor(app) {
    this.app = app; this.seen = null; this.turn = 0; this.wrong = null; this.lines = new Map();
    this.back = make("button", { type: "button", class: "back", on: { click: () => app.hide() } }, icon("back"), make("span", { t: "tft.back" }));
    this.title = make("h1", { tabindex: "-1", t: "tft.draft" });
    this.list = make("div", { class: "card lines" });
    this.gif = tick((on) => this.flip(on), make("span", { class: "what" }, make("strong", { t: "tft.withGif" }), this.gifSays = make("span")), { cls: "switch" });
    this.gifCard = make("section", { class: "card with-gif" }, icon("image"), this.gif.el);
    this.scene = make("section", { class: "scene" }, make("div", { class: "row" }, this.back, chip({ t: "tft.restart" }, "power")), this.title, make("p", { class: "lead", t: "tft.together" }), this.list, this.gifCard);

    this.model = make("h2"); this.ids = make("p", { class: "measure" });
    this.picture = new Picture(app.panel.get, "tft");
    this.count = { gif: make("span", { class: "measure" }), screen: make("span", { class: "measure" }), time: make("span", { class: "measure" }) };
    this.facts = make("div", { class: "facts" }, this.gifFact = fact("tft.themeGif", this.count.gif), fact("nav.tft", this.count.screen), fact("tft.estimate", this.count.time));
    const [w, h] = app.tokens.tft.tramePx;
    this.fine = make("div", { class: "stack" }, this.picture.el, make("p", { class: "caption" }, make("span", { t: "tft.preparedHome" }), make("span", { class: "measure" }, `${w} × ${h} px`)), this.facts, note("info", { t: "tft.rebuild" }));
    this.relock = make("button", { type: "button", class: "link", "data-do": "relock", on: { click: () => this.clear() } }, icon("lock"), make("span", { t: "risk.clear" }));
    const merge = button("variant.merge", () => {}, { pic: "copy", cls: "wide", attrs: { "aria-describedby": "merge-why", "data-do": "merge" } });
    lock(merge, true);                                     // with the folders of the home picture and of the boot animation
    this.clash = make("div", { class: "stack", hidden: true }, make("div", { class: "alert" }, icon("warning"), make("div", {}, this.clashTitle = make("strong"), this.clashText = make("p"))), make("p", { t: "variant.choose" }),
      merge, note("lock", { t: "variant.later", id: "merge-why" }),
      button("variant.source", () => this.useTheme(), { pic: "layers", cls: "wide", attrs: { "data-do": "source" } }), note("info", { t: "variant.asked" }));
    this.why = note("info", { id: "send-why" });
    this.go = button("tft.sendScreen", () => this.act(), { pic: "send", cls: "main", attrs: { "aria-describedby": "send-why", "data-do": "go" } });
    this.side = make("aside", { class: "inspector", "t-label": "tft.target" }, make("div", { class: "panel" }, make("div", { class: "stack target" }, make("header", { class: "row slim" }, make("p", { class: "eyebrow", t: "tft.target" }), this.relock), this.model, this.ids, this.clash, this.fine)),
      make("div", { class: "foot" }, this.why, this.go));
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  /* ---------------------------------------------------------------- what is being looked at */
  enter() { this.title.focus(); this.check(); }

  /* The user looks at what is ready now. What is on its way is waited for, and a GIF that went through is not sent twice. */
  async check() {
    const { app } = this, turn = ++this.turn;
    this.seen = this.wrong = null;
    this.update();
    if (app.screen.error) app.screen.again();
    else if (app.screen.gifSent) app.screen.change({ gif: false });
    else if (app.screen.stale) app.screen.change({});
    await app.screen.settled();
    if (turn !== this.turn || app.shown !== "review") return;
    const { ready } = app.screen, kb = app.status.keyboard;
    this.seen = ready && { item: ready.item, plug: kb ? kb.plug : null };
    this.update();
  }

  async flip(on) { this.seen = null; this.app.screen.change({ gif: on }); await this.check(); }

  async useTheme() {
    const { app } = this, { others, ready } = app.screen;
    if (!await app.ask({ title: "variant.source", text: "variant.drop", body: [others.map((f) => f.name).join(", ")], yes: "variant.source" })) return;
    for (const { id } of others) try { await app.panel.post(`/api/features/${id}/draft`, { data: null }); } catch (e) { app.say(app.sentence(e.key)); }
    await app.now();
    if (ready) this.title.focus();
  }

  async clear() { await this.app.relock(); this.title.focus(); }

  /* Dropped, or sent: there is nothing to look at any more. */
  get alive() { const { screen } = this.app; return !!screen.ready && (screen.waits || !!screen.running); }

  /* ---------------------------------------------------------------- what can be done now */
  /* One thing at a time, the first that is missing: [what the button does (null: nothing yet), its word, why, pictogram]. */
  next() {
    const { app, seen } = this, { screen, status } = app, { ready } = screen, kb = status.keyboard, send = ready && ready.options.gif ? "tft.sendBoth" : "tft.sendScreen";
    if (screen.error) return ["check", "tft.again", app.sentence(screen.error), "warning"];
    if (screen.running || !seen) return [null, send, app.t("tft.wait"), "info"];
    if (screen.others.length) return [null, send, app.t("variant.kept"), "lock"];
    const lift = missing(status, true);
    if (!(lift && lift.scope === "all") && app.why()) return [null, send, app.why(), "lock"];
    if (kb.plug !== seen.plug) return ["check", "tft.again", app.t("tft.moved"), "warning"];
    if (ready.item !== seen.item) return ["check", "tft.again", app.t("tft.stale"), "warning"];
    if (this.wrong) return ["check", "tft.again", app.sentence(this.wrong), "warning"];
    if (lift) return ["warn", "risk.warning", app.t({ all: "risk.why.all", risk: "risk.why.risk", replace: "risk.why.replace" }[lift.scope === "all" ? "all" : lift.level]), "lock"];
    return ["send", send, app.t(kb.risk ? "tft.readyRisk" : "tft.ready"), kb.risk ? "lock" : "info"];
  }

  async act() {
    const [what] = this.next(), { app, seen } = this;
    if (what === "check") this.check();
    else if (what === "warn") { await app.warn(true, this.about()); this.update(); }
    else if (what === "send") {
      const error = await app.transfer.start("theme", seen.item, seen.plug);
      if (error) { this.wrong = error; if (error === "file_again") { this.wrong = null; app.screen.change({}); this.check(); } this.update(); }
    }
  }

  /* ---------------------------------------------------------------- what is shown */
  get layers() { return this.app.screen.layers.filter((def) => this.app.places.editor.visible(def.id)); }

  /* "Theme, home, startup and standby clock. GIF kept." */
  about() {
    const { app } = this, { ready } = app.screen, names = ["part.theme", "part.home"].concat(ready.info.boot ? "part.boot" : []).map((w) => app.t(w)).concat(ready.layers.map((id) => app.def(id).texts[app.lang].title));
    return `${new Intl.ListFormat(app.lang).format(names.map((n, i) => (i ? n.toLowerCase() : n)))}. ${app.t(ready.options.gif ? "risk.withGif" : "risk.noGif")}`;
  }

  /* One line for each part of the write: [id, name, what it is, a detail, address of its picture, or a file that is not in it]. */
  parts() {
    const { app } = this, { screen } = app, { ready } = screen, { options, info } = ready, t = (k, p) => app.t(k, p), picture = (view) => `/api/features/theme/picture?view=${view}`;
    const other = (id) => screen.others.find((f) => f.id === id), clash = (id) => ({ id, name: t("part." + id), text: `${other(id).name} · ${t("variant.own")}`, wrong: t("variant.solve") });
    const kept = options.keep_home && (app.screen.state("theme") || {}).home;
    const boot = info.boot && [t("tft.themeBoot"), info.boot.frames < info.boot.frames_in && t("tft.keptFrames", { n: info.boot.frames, of: info.boot.frames_in })].filter(Boolean).join(" · ");
    return [
      { id: "theme", name: t("part.theme"), text: `${ready.name} · ${t("tft.menus")}`, detail: t("lang." + options.lang), picture: picture("menus") },
      other("home") ? clash("home") : { id: "home", name: t("part.home"), text: options.keep_home ? kept || t("tft.keepHome") : t("tft.themeHome"), detail: "160 × 65 px", picture: picture("home") },
      other("boot") ? clash("boot") : { id: "boot", name: t("part.boot"), text: boot || t("tft.keepBoot"), detail: info.boot ? t("tft.slots", { used: info.boot.slots, max: info.boot.max }) : "", picture: info.boot && picture("boot") },
      ...this.layers.map((def) => {
        const in_ = screen.layer(def.id), gone = !in_ && !!screen.state(def.id).held;
        return Object.assign({ id: def.id, name: app.nameOf(def.id), text: t(gone ? "tft.removed" : "tft.none"), warn: gone }, in_);
      }),
    ];
  }

  line(id) {
    if (!this.lines.has(id)) {
      const l = { picture: new Picture(this.app.panel.get, "thumb"), tile: make("span", { class: "tile" }, icon(PICS[id] || this.app.iconOf(id))), name: make("strong"), text: make("span"), detail: make("span", { class: "measure" }) };
      l.el = make("button", { type: "button", class: "line", "data-line": id, on: { click: () => this.app.go(["editor", "screen", id]) } }, l.picture.el, l.tile, make("span", { class: "what" }, l.name, l.text), l.mark = icon("warning"), l.detail, icon("next"));
      this.lines.set(id, l);
    }
    return this.lines.get(id);
  }

  update() {
    const { app } = this, { screen, status } = app, { ready } = screen, kb = status && status.keyboard;
    if (!this.alive) return;
    const parts = this.parts(), { others } = screen, [what, word, why, pic] = this.next(), num = (n) => app.t("tft.pages", { n });
    const order = parts.map((p) => p.id).join();
    if (order !== this.order) this.list.replaceChildren(...parts.map((p) => this.line(p.id).el));
    this.order = order;
    for (const p of parts) {
      const l = this.line(p.id);
      l.picture.el.hidden = !p.picture; l.tile.hidden = !!p.picture;
      l.picture.show(p.picture, p.picture && ready.item);
      l.name.textContent = p.name; l.text.textContent = p.text; l.detail.textContent = p.wrong || p.detail || "";
      l.mark.toggleAttribute("hidden", !p.wrong && !p.warn);
      l.el.toggleAttribute("data-wrong", !!p.wrong);
    }
    const theme = (screen.state("theme").themes || []).find((x) => x.id === ready.theme);
    this.gifCard.hidden = !(theme && theme.gif);
    this.gif.input.checked = this.app.screen.running ? !!screen.last.gif : ready.options.gif;
    this.gifSays.textContent = app.t(ready.options.gif ? "tft.gifFirst" : "tft.keepGif");

    this.model.textContent = nameOf(kb, app);
    this.ids.textContent = kb ? `${kb.vid}:${kb.pid} / ${kb.firmware}` : "";
    this.clash.hidden = !others.length; this.fine.hidden = !!others.length;
    this.clashTitle.textContent = app.t(others.length === 1 ? "variant.one" : "variant.two");
    this.clashText.textContent = app.t("variant.conflict", { name: ready.name });
    this.picture.show("/api/preview/" + ready.item, ready.item);
    this.picture.el.setAttribute("aria-busy", !!screen.running);
    this.gifFact.hidden = !ready.options.gif;
    this.count.gif.textContent = num(ready.info.gif_pages); this.count.screen.textContent = num(ready.info.screen_pages);
    this.count.time.textContent = app.minutes(ready.info.minutes);
    this.relock.hidden = !(kb && kb.risk) || app.busy;

    lock(this.go, !what || app.transfer.starting);
    this.go.classList.toggle("main", what !== "check");
    this.go.firstChild.replaceWith(icon({ check: "refresh", warn: "lock", send: "send" }[what] || (pic === "lock" ? "lock" : "send")));
    this.go.lastChild.textContent = app.t(word);
    this.why.firstChild.replaceWith(icon(pic));
    this.why.lastChild.textContent = why;
  }
}
