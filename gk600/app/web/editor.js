// SPDX-License-Identifier: MIT
/* editor.js - the first destination: the keyboard in the middle, and beside it what is done to the thing that was chosen.
   Three tabs: the keys, the lights, the screen. The screen has its own tabs: one for each feature of the group "screen"
   that this keyboard has, and the two files that are still in the older interface.

   A feature of the screen draws in its tab, and under the keyboard (ctx.scene). One that is prepared from files or themes
   (kind "media") can also take the place of the keyboard for a while (ctx.over): the address says what is open there, and
   its view is told (open). gk600/app/README.md says what else ctx holds. */

import { button, choice, fact, icon, later, list, lock, make, note, tabs } from "/app/dom.js";
import { Keyboard, modelOf } from "/app/keyboard.js";
import { Drops } from "/app/pending.js";

const TABS = [["keys", "nav.keys", "keyboard"], ["light", "nav.lighting", "sun"], ["screen", "nav.screen", "screen"]];
const LATER = [["home", "part.home", 30], ["boot", "part.boot", 40]];          // no folder yet: their place among the tabs
const HERE = ["saved", "pending", "sending", "failed"];    // a layer this keyboard has, for sure
export const LAYOUTS = [["fr", "AZERTY · ISO"], ["us", "QWERTY · ANSI"]];

export class Editor {
  constructor(app) {
    Object.assign(this, { app, tab: "screen", wanted: null, sub: "theme", over: null, key: null, leds: null, zoom: 2, urls: {}, frames: {}, home: null });
    this.screen = app.screen;                              // its draft
    this.keyboard = new Keyboard(app, (idx) => this.pick(idx));
    this.features = app.features.list.filter((def) => def.group === "screen");
    this.subs = this.features.map((def) => [def.id, def.id === "theme" ? "tft.themes" : "feature." + def.id, def.order]).concat(LATER).sort((a, b) => a[2] - b[2]).map(([id, word]) => [id, word]);
    this.build();
  }

  /* ---------------------------------------------------------------- what is drawn once */
  build() {
    const { app } = this;
    this.maker = make("p", { class: "eyebrow" }); this.model = make("h1");
    const opener = () => { const b = button("nav.openPanel", () => this.open(b), { pic: "panel", cls: "small opener" }); return b; };
    this.tabs = tabs(TABS, (id, clicked) => { app.go(["editor", id]); if (clicked && id === "screen") this.open(this.tabs.get(id)); }, { label: "nav.editor", panel: "under" });
    this.layout = list((v) => app.setLayout(v), { "t-label": "prefs.layout" });
    this.layout.el.classList.add("plain");

    this.under = { keys: make("div"), light: this.legend(), screen: make("div", { class: "stack" }) };
    this.scenes = Object.fromEntries(this.features.map((def) => [def.id, make("div", { hidden: true })]));       // under the keyboard
    this.overs = Object.fromEntries(this.features.filter((def) => def.kind === "media").map((def) => [def.id, make("section", { class: "scene instead", hidden: true }, opener())]));       // in its place
    this.under.screen.append(...Object.values(this.scenes));
    this.scene = make("section", { class: "scene" },
      make("header", { class: "head" }, make("div", {}, this.maker, this.model), opener()),
      make("div", { class: "tabrow" }, this.tabs.el, this.layout.el), this.keyboard.el,
      this.underPanel = make("div", { id: "under", role: "tabpanel" }, Object.values(this.under)));

    this.closer = make("button", { type: "button", class: "icon-button closer", "t-label": "nav.closePanel", on: { click: () => this.close() } }, icon("close"));
    this.drops = [];
    this.beside = { keys: this.aboutKey("later.keys", ["keys", "fnkeys"]), light: this.aboutKey("later.light", ["colours", "lighting"], true), screen: this.aboutScreen() };
    this.review = button("tft.review", () => app.show("review"), { pic: "next", cls: "main", attrs: { "aria-describedby": "review-why", "data-do": "review" } });
    this.foot = make("div", { class: "foot" }, this.reviewWhy = note("info", { id: "review-why" }), this.review);
    this.feet = Object.fromEntries(Object.keys(this.overs).map((id) => [id, make("div", { class: "foot", hidden: true })]));       // the button of a view, when it is not the draft's
    const escape = (e) => { if (e.key === "Escape" && this.el.hasAttribute("data-open")) { e.stopPropagation(); this.close(); } };
    this.side = make("aside", { class: "inspector", "t-label": "nav.inspector", on: { keydown: escape } },
      make("div", { class: "panel" }, this.closer, Object.values(this.beside)), this.foot, Object.values(this.feet));
    this.el = make("div", { class: "place over" }, this.scene, Object.values(this.overs), this.side);
    if ("ResizeObserver" in window) new ResizeObserver(() => this.fit()).observe(this.frame.parentElement);
  }

  /* How to read a key: the square is its light, the outline says it is selected, the ring outside it has the focus. */
  legend() {
    const sample = (word, on, led, focus) => {
      const k = make("span", { class: "key sample" + (focus ? " focused" : ""), "aria-pressed": on, "data-painted": led }, make("span", { class: "legend" }, "Z"));
      k.style.setProperty("--led", this.app.tokens.couleur.accent);
      return make("div", {}, k, make("span", { t: word }));
    };
    return make("section", { class: "card" }, make("header", { class: "row" }, make("h2", { t: "led.read" }), make("span", { class: "measure" }, "LED " + this.app.tokens.couleur.accent)),
      make("div", { class: "samples", "aria-hidden": "true" }, sample("led.rest", false), sample("led.isPainted", false, true), sample("led.isSelected", true),
        sample("led.both", true, true), sample("led.focus", true, true, true)));
  }

  /* What is still in the older interface can be dropped from here. */
  dropsFor(...ids) { const d = new Drops(this.app, ids); this.drops.push(d); return d.el; }

  aboutKey(word, ids, light) {
    const name = make("h2"), hint = note("info", { t: light ? "led.hint" : "keyboard.hint" });
    const led = light && fact("led.colour", make("span", { class: "led" }, make("i"), make("span", { class: "measure" })));
    const el = make("div", { class: "stack about" }, name, led, hint, light && make("p", { class: "hint", "data-role": "leds" }, icon("info"), make("span")), this.dropsFor(...ids), later(word));
    return Object.assign(el, { name, led, hint });
  }

  aboutScreen() {
    const { app } = this, [width, height] = app.tokens.tft.tramePx;
    this.zooms = choice([[1, "1×"], [2, "2×"]], (n) => { this.zoom = n; this.fit(); }, { "t-label": "tft.zoom" });
    this.image = make("img", { alt: "", hidden: true });
    this.canvas = make("canvas", { hidden: true, width, height });
    this.empty = make("p", {});
    this.frame = make("div", { class: "tft", role: "img", "t-label": "tft.preview" }, this.image, this.canvas, this.empty);
    this.caption = make("span");
    this.wrong = make("p", { class: "hint", hidden: true, role: "alert" }, icon("warning"), make("span"));
    this.subtabs = tabs(this.subs, (id, clicked) => app.go(["editor", "screen", id].concat(clicked && id === "theme" ? "local" : [])), { label: "nav.screen", panel: "sub", cls: "tabs small" });
    this.parts = Object.fromEntries(this.subs.map(([id]) => [id, make("div", { class: "stack", "data-feature": id })]));
    for (const [id] of LATER) this.parts[id].append(make("h2", { t: "part." + id }), this.file(id), this.dropsFor(id), later("later." + id));
    return make("div", { class: "stack" }, make("header", { class: "row" }, make("h2", { t: "tft.preview" }), this.zooms.el), this.frame,
      make("p", { class: "caption" }, icon("screen"), this.caption, make("span", { class: "measure" }, `${width} × ${height} px`)), this.wrong,
      this.subtabs.el, this.subPanel = make("div", { id: "sub", role: "tabpanel" }, Object.values(this.parts)));
  }

  /* A file that was chosen in the older interface: its name. */
  file(id) {
    this.names = this.names || {};
    this.names[id] = make("p", { class: "hint" }, icon("image"), make("span", { class: "measure" }));
    return this.names[id];
  }

  /* The features that draw here; the lights of the keys and the two files, which have no folder yet. */
  async mount() {
    const { app } = this, words = { fr: {}, en: {} };
    for (const { id, kind } of [...this.features].sort((a, b) => (a.kind === "media" ? 0 : 1) - (b.kind === "media" ? 0 : 1))) {
      const more = { scene: this.scenes[id], ask: app.ask, show: (url) => this.show(id, url), go: (...path) => app.go(["editor", "screen", ...path]), pick: () => app.go(["editor", "screen", "theme", "local"]) };
      if (kind === "media") Object.assign(more, { over: this.overs[id], foot: this.feet[id], panel: app.panel, now: () => app.now(), beside: () => this.open(document.activeElement), size: app.tokens.tft.tramePx, draw: (bitmap) => this.draw(id, bitmap),
        send: () => this.send(id), warn: () => app.warn(false), locked: () => app.lifts(false), count: (n) => app.count(n), minutes: (n) => app.minutes(n) });
      if (id === "theme") Object.assign(more, { screen: this.screen, layers: () => this.screen.layers.filter((def) => this.visible(def.id)), layer: (other) => this.screen.layer(other), nameOf: (other) => app.nameOf(other), stop: () => this.screen.stop(),
        choose: (theme) => { this.screen.choose(theme); this.open(document.activeElement); } });
      await app.features.mount(id, this.parts[id], more);
    }
    const own = (id, kind, view) => app.features.mount(id, make("div"), {}, { def: { id, kind, settings: {}, texts: words }, view });
    for (const [id] of LATER) await own(id, "file", { mount() {}, update: () => this.update() });
    await app.features.mount("colours", this.under.light, {}, { def: { id: "colours", kind: "block", settings: {}, texts: words },
      view: { mount() {}, update: (s) => { this.leds = s.held || s.pending || !s.readable ? s.data.colours || {} : null; this.lights = s; this.update(); } } });
    this.told = null;
    this.tellViews();
  }

  /* ---------------------------------------------------------------- what is chosen */
  enter([tab, sub, over]) {
    if (TABS.some(([id]) => id === tab)) this.tab = tab;
    if (this.subs.some(([id]) => id === sub)) this.wanted = sub;
    this.over = this.tab === "screen" && this.overs[sub] && over ? over : null;
    this.update();
    this.tellViews();
  }

  /* What is open in place of the keyboard, for the view it belongs to. */
  tellViews() {
    const now = this.over ? this.sub + "/" + this.over : "", back = this.told && !now && !this.scene.contains(document.activeElement);
    if (now === this.told) return;
    this.told = now;
    if (back && !this.app.shown) this.subtabs.get(this.sub).focus();          // the keyboard is back: the focus goes to the tab it was opened from
    for (const id of Object.keys(this.overs)) {
      const v = this.app.features.views.get(id);
      if (v && v.view.open) v.view.open(id === this.sub ? this.over : null);
      else if (!v) this.told = null;                       // not there yet: once it is
    }
    this.showFoot();
  }

  pick(idx) {
    const from = document.activeElement;
    if (idx === "screen") this.app.go(["editor", "screen"]);
    else { this.key = idx; this.app.go(["editor", this.tab === "screen" ? "keys" : this.tab]); }
    this.open(from);
  }

  /* On a narrow window the inspector comes over the keyboard, and gives the focus back when it goes. */
  open(from) {
    if (this.app.width !== "over") return;
    this.from = from;
    this.el.dataset.open = "";
    this.closer.focus();
  }

  close() { delete this.el.dataset.open; if (this.from) this.from.focus(); }

  /* What goes on its own (the GIF): what is ready now, to the keyboard that is shown now. */
  async send(id) {
    const { app } = this, { prepared } = this.screen.state(id) || {}, { keyboard } = app.status;
    return prepared && keyboard ? app.transfer.start(id, prepared.item, keyboard.plug) : "file_again";
  }

  /* ---------------------------------------------------------------- the preview */
  show(id, url) {
    if (this.urls[id]) URL.revokeObjectURL(this.urls[id]);
    this.urls[id] = url;
    delete this.frames[id];
    this.paintPreview();
  }

  /* An animation, drawn as it plays: large in the preview, small on the keyboard. null: none any more. */
  draw(id, bitmap) {
    const fresh = !this.frames[id] !== !bitmap;
    this.frames[id] = bitmap;
    if (fresh) this.paintPreview();
    if (bitmap && id === this.sub) for (const c of [this.canvas, this.keyboard.canvas]) c.getContext("2d").drawImage(bitmap, 0, 0, c.width, c.height);
  }

  async paintHome() {                                      // the home picture of the theme that is ready, as it will be written
    const { ready } = this.screen, item = ready ? ready.item : null;
    if (item === this.home) return;
    this.home = item;
    let url = null;
    try { url = item && URL.createObjectURL(await this.app.panel.get("/api/preview/" + item)); } catch (e) { /* prepared again meanwhile */ }
    if (item === this.home) this.show("theme", url); else if (url) URL.revokeObjectURL(url);
  }

  paintPreview() {
    const { sub } = this, moving = this.frames[sub], url = moving ? null : this.urls[sub] || (sub === "gif" ? null : this.urls.theme) || null, busy = sub !== "gif" && !!this.screen.running;
    this.canvas.hidden = !moving;
    this.image.hidden = !url;
    if (url && this.image.src !== url) this.image.src = url;
    this.empty.hidden = !!(url || moving);
    this.empty.textContent = this.app.t(sub === "gif" ? "tft.emptyGif" : "tft.empty");
    this.caption.textContent = this.app.t(busy ? "tft.wait" : "tft.simulation");
    this.frame.setAttribute("aria-busy", busy);
    this.keyboard.picture(url, !!moving);
    if (moving && this.painted !== sub) this.draw(sub, moving);
    this.painted = sub;
  }

  fit() {                                                  // twice its size, as long as there is room for it
    const room = this.frame.parentElement.clientWidth, [w] = this.app.tokens.tft.tramePx, edge = 2 * this.app.tokens.espacementPx[1];
    const zoom = room && room < this.zoom * w + edge ? 1 : this.zoom;
    this.zooms.show(zoom);
    this.frame.style.setProperty("--zoom", zoom);
  }

  /* ---------------------------------------------------------------- what the panel says */
  /* A layer only once the keyboard said it has it. What is prepared can be prepared without a keyboard. */
  visible(id) {
    const { status } = this.app;
    return !this.screen.layers.some((def) => def.id === id) || !!(status && status.keyboard && status.features[id] && HERE.includes(status.features[id].status));
  }

  /* The tab that was wanted; the themes when this keyboard does not have it, until it is back. */
  chooseSub() {
    const wanted = this.wanted || (this.screen.layers.find((def) => this.visible(def.id)) || { id: "theme" }).id;
    const sub = this.visible(wanted) ? wanted : "theme";
    if (sub === this.sub) return;
    const lost = !this.visible(this.sub), inside = this.parts[this.sub].contains(document.activeElement) || this.subtabs.get(this.sub) === document.activeElement;
    this.sub = sub;
    if (lost && inside) { this.subtabs.get(sub).focus(); this.app.say(this.app.t("tft.gone")); }
  }

  update() {
    const { app } = this, { status } = app, [maker, model] = modelOf(status && status.keyboard) || ["MSI", "FORGE GK600 TKL"];
    this.maker.textContent = `${maker} / ${app.t("keyboard.kind")}`;
    this.model.textContent = model || app.t("keyboard.unknown");
    this.layout.fill(LAYOUTS, app.layout);
    if (app.catalogue && this.drawn !== app.layout) { this.drawn = app.layout; this.keyboard.draw(app.catalogue, app.layout); }

    this.chooseSub();
    this.tabs.show(this.tab);
    for (const [id] of TABS) {
      this.tabs.wait(id, app.waitsIn("editor", id));
      this.under[id].hidden = this.beside[id].hidden = id !== this.tab;
    }
    this.underPanel.setAttribute("aria-labelledby", "under-" + this.tab);
    this.subtabs.show(this.sub);
    for (const [id] of this.subs) {
      this.subtabs.get(id).hidden = !this.visible(id);
      this.subtabs.wait(id, app.waits(id));
      this.parts[id].hidden = id !== this.sub;
      if (this.scenes[id]) this.scenes[id].hidden = !(id === this.sub || this.features.find((def) => def.id === id).kind === "layer" && this.sub !== "gif");
      if (this.overs[id]) this.overs[id].hidden = !(id === this.sub && this.over);
    }
    this.scene.hidden = !!this.over;
    this.showFoot();
    this.subPanel.setAttribute("aria-labelledby", "sub-" + this.sub);

    this.keyboard.show({ leds: this.tab === "light" ? this.leds : null, selected: this.tab === "screen" ? "screen" : this.key });
    this.updateKey();
    this.updateDraft();
    this.drops.forEach((d) => d.update());
    this.paintPreview();
  }

  updateKey() {
    const { app } = this, name = this.key == null ? "" : this.keyboard.name(this.key), colour = (this.leds || {})[this.key];
    for (const el of [this.beside.keys, this.beside.light]) el.name.textContent = name || app.t("keyboard.choose");
    const { led } = this.beside.light, s = this.lights;
    this.beside.keys.hint.hidden = !!name;
    led.hidden = !name || !this.leds;
    led.querySelector("i").style.setProperty("--led", colour || "transparent");
    led.querySelector(".measure").textContent = colour ? colour.toUpperCase() : app.t("led.none");
    const say = this.beside.light.querySelector("[data-role=leds]"), text = !s ? "" : s.why || (s.message && s.ok !== true ? s.message : "");
    say.hidden = !text;
    say.lastChild.textContent = text;
  }

  /* A view that put something in its own foot gets it; the others lead to the draft. */
  showFoot() {
    const own = this.feet[this.sub], mine = !!own && own.childElementCount > 0;
    for (const foot of Object.values(this.feet)) foot.hidden = this.tab !== "screen" || foot !== own || !mine;
    this.foot.hidden = this.tab !== "screen" || mine;
  }

  /* The button that leads to the draft: the same for every tab whose part goes in the write of the screen. */
  updateDraft() {
    const { app, screen } = this, { error, others } = screen, waits = screen.waits && !screen.running && !error;
    lock(this.review, !waits);
    this.reviewWhy.firstChild.replaceWith(icon(waits && !others.length ? "info" : waits ? "warning" : "lock"));
    this.reviewWhy.lastChild.textContent = app.t(screen.running ? "tft.wait" : !screen.waits ? "tft.switch" : others.length ? "variant.two.why" : screen.ready.options.gif ? "tft.withGifWhy" : "tft.noGifWhy");
    this.wrong.hidden = !error || this.sub === "gif";
    if (error) this.wrong.lastChild.textContent = app.sentence(error);
    for (const [id] of LATER) {
      const waiting = screen.others.find((f) => f.id === id);
      this.names[id].hidden = !waiting;
      if (waiting) this.names[id].lastChild.textContent = waiting.name;
    }
    this.paintHome();
  }
}
