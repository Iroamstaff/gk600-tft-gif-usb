// SPDX-License-Identifier: MIT
/* review.js - the draft of the screen, checked before it is sent: everything one write puts on the screen, a line for each
   part, and on the right the keyboard it goes to. Its pictures are drawn by the panel from the very bytes that are ready, and
   where each part comes from is what the panel says of these bytes: the theme, a file of the user, what the keyboard already
   had, or the backup of a GK600. A file can give its place back to the theme's own picture, and take it again.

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
    this.gif = tick((gif) => this.change({ gif }), make("span", { class: "what" }, make("strong", { t: "tft.withGif" }), this.gifSays = make("span")), { cls: "switch" });
    this.gifCard = make("section", { class: "card with-gif" }, icon("image"), this.gif.el);
    this.unknown = make("div", { class: "alert", "data-role": "unknown" }, icon("warning"), make("div", {}, make("strong", { t: "from.unknown" }), make("p", { t: "from.unknownText" })), button("from.pick", () => app.go(["editor", "screen", "theme", "local"]), { pic: "layers", cls: "small", attrs: { "data-do": "pick" } }));
    this.scene = make("section", { class: "scene" }, make("div", { class: "row" }, this.back, chip({ t: "tft.restart" }, "power")), this.title, make("p", { class: "lead", t: "tft.together" }), this.unknown, this.list, this.gifCard);

    this.model = make("h2"); this.ids = make("p", { class: "measure" });
    this.picture = new Picture(app.panel.get, "tft");
    this.count = { gif: make("span", { class: "measure" }), screen: make("span", { class: "measure" }), time: make("span", { class: "measure" }) };
    this.facts = make("div", { class: "facts" }, this.gifFact = fact("tft.themeGif", this.count.gif), fact("nav.tft", this.count.screen), fact("tft.estimate", this.count.time));
    const [w, h] = app.tokens.tft.tramePx;
    this.fine = make("div", { class: "stack" }, this.picture.el, make("p", { class: "caption" }, make("span", { t: "tft.preparedHome" }), make("span", { class: "measure" }, `${w} × ${h} px`)), this.facts, note("info", { t: "tft.rebuild" }));
    this.relock = make("button", { type: "button", class: "link", "data-do": "relock", on: { click: () => this.clear() } }, icon("lock"), make("span", { t: "risk.clear" }));
    this.why = note("info", { id: "send-why" });
    this.go = button("tft.sendScreen", () => this.act(), { pic: "send", cls: "main", attrs: { "aria-describedby": "send-why", "data-do": "go" } });
    this.side = make("aside", { class: "inspector", "t-label": "tft.target" }, make("div", { class: "panel" }, make("div", { class: "stack target" }, make("header", { class: "row slim" }, make("p", { class: "eyebrow", t: "tft.target" }), this.relock), this.model, this.ids, this.fine)),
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

  /* Something else in it: the GIF of the theme, or where a part comes from. It has to be looked at again. */
  async change(more) { this.seen = null; this.app.screen.change(more); await this.check(); }

  async clear() { await this.app.relock(); this.title.focus(); }

  /* Dropped, or sent: there is nothing to look at any more. */
  get alive() { const { screen } = this.app; return !!screen.running || screen.wanted; }

  /* ---------------------------------------------------------------- what can be done now */
  /* One thing at a time, the first that is missing: [what the button does (null: nothing yet), its word, why, pictogram]. */
  next() {
    const { app, seen } = this, { screen, status } = app, { ready } = screen, kb = status.keyboard, send = ready && ready.options.gif ? "tft.sendBoth" : "tft.sendScreen";
    if (screen.error) return ["check", "tft.again", app.sentence(screen.error), "warning"];
    if (screen.running || !seen) return [null, send, app.t("tft.wait"), "info"];
    const lift = missing(status, true);
    if (!(lift && lift.scope === "all") && app.why()) return [null, send, app.why(), "lock"];
    if (kb.plug !== seen.plug) return ["check", "tft.again", app.t("tft.moved"), "warning"];
    if (!ready || ready.item !== seen.item || screen.stale) return ["check", "tft.again", app.t("tft.stale"), "warning"];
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

  /* "Theme, home, startup and standby clock. GIF kept.": what this write changes. */
  about() {
    const { app } = this, { ready } = app.screen, { parts, included } = ready;
    const names = ["theme", "home", "boot"].filter((id) => (ready.theme ? parts[id].from : included.includes(id))).map((id) => app.t("part." + id)).concat(ready.layers.map((id) => app.def(id).texts[app.lang].title));
    return `${new Intl.ListFormat(app.lang).format(names.map((n, i) => (i ? n.toLowerCase() : n)))}. ${app.t(ready.options.gif ? "risk.withGif" : "risk.noGif")}`;
  }

  /* One line for each part of the write: [id, name, where it comes from, a detail, address of its picture, something to notice
     (warn), what can take its place (swap)]. */
  parts() {
    const { app } = this, { screen } = app, { ready } = screen, { parts, info } = ready, t = (k, p) => app.t(k, p), picture = (view) => `/api/features/theme/picture?view=${view}`;
    const from = (id, own) => { const p = parts[id]; return p.from === "theme" ? own : t(p.from === "kept" && p.name === null ? "from.original" : "from." + p.from, { name: p.name }); }, lost = (id) => parts[id].from === "backup";
    const { boot } = info, moves = boot && boot.frames < boot.frames_in && t("tft.keptFrames", { n: boot.frames, of: boot.frames_in });
    return [
      { id: "theme", name: t("part.theme"), text: from("theme", `${ready.name} · ${t("tft.menus")}`), detail: lost("theme") ? "" : t("lang." + ready.options.lang), picture: picture("menus"), warn: lost("theme") },
      { id: "home", name: t("part.home"), text: from("home", t("tft.themeHome")), detail: "160 × 65 px", picture: picture("home"), warn: lost("home"), swap: this.swap("home") },
      { id: "boot", name: t("part.boot"), text: parts.boot.from ? [from("boot", t("tft.themeBoot")), moves].filter(Boolean).join(" · ") : t("tft.keepBoot"), detail: boot ? t("tft.slots", { used: boot.slots, max: boot.max }) : "", picture: boot && picture("boot"), swap: this.swap("boot") },
      ...this.layers.map((def) => {
        const in_ = screen.layer(def.id), held = !!screen.state(def.id).held, gone = held && lost(def.id);
        return Object.assign({ id: def.id, name: app.nameOf(def.id), text: t(gone ? "tft.removed" : held ? "tft.untouched" : "tft.none"), warn: gone }, in_);
      }),
    ];
  }

  /* The other choice for a part a file of the user can take: [its words, the wish it makes], or null. The file stays ready. */
  swap(id) {
    const { app } = this, { ready } = app.screen, { prepared, sources } = app.screen.state(id) || {}, { from } = ready.parts[id];
    if (from === "file") return [app.t(sources.includes("theme") ? "from.theme." + id : "from.leave." + id), { [id]: sources.includes("theme") ? "theme" : "kept" }];
    return prepared ? [app.t("from.again", { name: prepared.name }), { [id]: "file" }] : null;
  }

  line(id) {
    if (!this.lines.has(id)) {
      const l = { picture: new Picture(this.app.panel.get, "thumb"), tile: make("span", { class: "tile" }, icon(PICS[id] || this.app.iconOf(id))), name: make("strong"), text: make("span"), detail: make("span", { class: "measure" }) };
      l.go = make("button", { type: "button", class: "line", "data-line": id, on: { click: () => this.app.go(["editor", "screen", id]) } }, l.picture.el, l.tile, make("span", { class: "what" }, l.name, l.text), l.mark = icon("warning"), l.detail, icon("next"));
      l.swap = make("button", { type: "button", class: "link", "data-swap": id, on: { click: () => this.change(l.wish) } }, icon("undo"), make("span"));
      l.el = make("div", { class: "part" }, l.go, l.swap);
      this.lines.set(id, l);
    }
    return this.lines.get(id);
  }

  update() {
    const { app } = this, { screen, status } = app, { ready } = screen, kb = status && status.keyboard;
    if (!this.alive) return;
    if (!ready) { lock(this.go, true); this.why.lastChild.textContent = app.t("tft.wait"); return; }        // the first one, on its way
    const parts = this.parts(), [what, word, why, pic] = this.next(), num = (n) => app.t("tft.pages", { n });
    const order = parts.map((p) => p.id).join();
    if (order !== this.order) this.list.replaceChildren(...parts.map((p) => this.line(p.id).el));
    this.order = order;
    for (const p of parts) {
      const l = this.line(p.id);
      l.picture.el.hidden = !p.picture; l.tile.hidden = !!p.picture;
      l.picture.show(p.picture, p.picture && ready.item);
      l.name.textContent = p.name; l.text.textContent = p.text; l.detail.textContent = p.detail || "";
      l.mark.toggleAttribute("hidden", !p.warn);
      l.swap.hidden = !p.swap;
      if (p.swap) [l.swap.lastChild.textContent, l.wish] = p.swap;
      lock(l.swap, !!screen.running);
    }
    this.unknown.hidden = ready.parts.theme.from !== "backup";
    const theme = (screen.state("theme").themes || []).find((x) => x.id === ready.theme);
    this.gifCard.hidden = !(theme && theme.gif);
    this.gif.input.checked = screen.running ? !!screen.last.gif : ready.options.gif;
    this.gifSays.textContent = app.t(ready.options.gif ? "tft.gifFirst" : "tft.keepGif");

    this.model.textContent = nameOf(kb, app);
    this.ids.textContent = kb ? `${kb.vid}:${kb.pid} / ${kb.firmware}` : "";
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
