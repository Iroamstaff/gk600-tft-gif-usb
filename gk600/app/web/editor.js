// SPDX-License-Identifier: MIT
/* editor.js - the first destination: the keyboard in the middle, and beside it what is done to the thing that was chosen.
   Three tabs: the keys, the lights, the screen. The screen has its own tabs: its files, then one for each feature that
   adds a layer to it (the standby clock), when this keyboard has it.

   A feature of the screen draws in its tab, and under the keyboard (ctx.scene). ctx.show(address) puts a picture in the
   preview, ctx.pick() opens the themes. */

import { button, choice, fact, icon, later, list, make, note, tabs } from "/app/dom.js";
import { Keyboard } from "/app/keyboard.js";
import { Drops } from "/app/pending.js";
import { Screen } from "/app/screen.js";

const TABS = [["keys", "nav.keys", "keyboard"], ["light", "nav.lighting", "sun"], ["screen", "nav.screen", "screen"]];
const FILES = [["gif", "tft.gif"], ["theme", "tft.themes"], ["home", "tft.home"], ["boot", "tft.boot"]];
const HERE = ["saved", "pending", "sending", "failed"];    // a feature this keyboard has, for sure
export const LAYOUTS = [["fr", "AZERTY · ISO"], ["us", "QWERTY · ANSI"]];

/* "MSI FORGE GK600 TKL WIRELESS (USB)" -> its maker and its model. */
export function modelOf(kb) {
  if (!kb) return null;
  if (kb.family === "unknown") return [`${kb.vid}:${kb.pid}`, null];
  const [maker, ...model] = kb.name.replace(/\s*\(.*/, "").replace(/ WIRELESS$/, "").split(" ");
  return [maker, model.join(" ")];
}

export class Editor {
  constructor(app) {
    Object.assign(this, { app, tab: "screen", wanted: null, sub: "theme", key: null, leds: null, zoom: 2, urls: {}, home: null });
    this.screen = new Screen(app);
    this.keyboard = new Keyboard(app, (idx) => this.pick(idx));
    this.subs = FILES.concat(this.screen.layers.map((def) => [def.id, "feature." + def.id]));
    this.build();
  }

  /* ---------------------------------------------------------------- what is drawn once */
  build() {
    const { app } = this;
    this.maker = make("p", { class: "eyebrow" }); this.model = make("h1");
    this.opener = button("nav.openPanel", () => this.open(this.opener), { pic: "panel", cls: "small opener" });
    this.tabs = tabs(TABS, (id, clicked) => { app.go(["editor", id]); if (clicked && id === "screen") this.open(this.tabs.get(id)); }, { label: "nav.editor", panel: "under" });
    this.layout = list((v) => app.setLayout(v), { "t-label": "prefs.layout" });
    this.layout.el.classList.add("plain");

    this.under = { keys: make("div"), light: this.legend(), screen: make("div", { class: "stack" }) };
    this.scene = make("section", { class: "scene" },
      make("header", { class: "head" }, make("div", {}, this.maker, this.model), this.opener),
      make("div", { class: "tabrow" }, this.tabs.el, this.layout.el), this.keyboard.el,
      this.underPanel = make("div", { id: "under", role: "tabpanel" }, Object.values(this.under)));

    this.closer = make("button", { type: "button", class: "icon-button closer", "t-label": "nav.closePanel", on: { click: () => this.close() } }, icon("close"));
    this.drops = [];
    this.beside = { keys: this.aboutKey("later.keys", ["keys", "fnkeys"]), light: this.aboutKey("later.light", ["colours", "lighting"], true), screen: this.aboutScreen() };
    this.review = button("tft.review", () => {}, { pic: "next", cls: "main", attrs: { "aria-disabled": true, "aria-describedby": "review-why" } });
    this.foot = make("div", { class: "foot" }, note("lock", { t: "later.review", id: "review-why" }), this.review);
    const escape = (e) => { if (e.key === "Escape" && this.el.hasAttribute("data-open")) { e.stopPropagation(); this.close(); } };
    this.side = make("aside", { class: "inspector", "t-label": "nav.inspector", on: { keydown: escape } },
      make("div", { class: "panel" }, this.closer, Object.values(this.beside)), this.foot);
    this.el = make("div", { class: "place over" }, this.scene, this.side);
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
    const { app } = this, [w, h] = app.tokens.tft.tramePx;
    this.zooms = choice([[1, "1×"], [2, "2×"]], (n) => { this.zoom = n; this.fit(); }, { "t-label": "tft.zoom" });
    this.image = make("img", { alt: "", hidden: true });
    this.empty = make("p", {});
    this.frame = make("div", { class: "tft", role: "img", "t-label": "tft.preview" }, this.image, this.empty);
    this.caption = make("span");
    this.wrong = make("p", { class: "hint", hidden: true, role: "alert" }, icon("warning"), make("span"));
    this.subtabs = tabs(this.subs, (id) => app.go(["editor", "screen", id]), { label: "nav.screen", panel: "sub", cls: "tabs small" });
    this.parts = Object.fromEntries(this.subs.map(([id]) => [id, make("div", { class: "stack", "data-feature": id })]));
    for (const [id, word] of [["gif", "later.gif"], ["theme", "later.themes"], ["home", "later.home"], ["boot", "later.boot"]])
      this.parts[id].append(...(id === "theme" ? this.aboutTheme() : []), this.dropsFor(id), later(word));
    return make("div", { class: "stack" }, make("header", { class: "row" }, make("h2", { t: "tft.preview" }), this.zooms.el), this.frame,
      make("p", { class: "caption" }, icon("screen"), this.caption, make("span", { class: "measure" }, `${w} × ${h} px`)), this.wrong,
      this.subtabs.el, this.subPanel = make("div", { id: "sub", role: "tabpanel" }, Object.values(this.parts)));
  }

  aboutTheme() {
    this.themes = make("div", { class: "chips", role: "radiogroup", "t-label": "tft.themes" });
    this.how = { lang: make("span"), boot: make("span"), gif: make("span") };
    this.facts = make("div", { class: "facts" }, fact("theme.lang", this.how.lang), fact("tft.boot", this.how.boot), fact("tft.gif", this.how.gif));
    return [make("h2", { t: "theme.local" }), this.themes, this.facts];
  }

  /* The features that draw here, and the lights of the keys: a part of the panel that has no folder yet. */
  async mount() {
    const { app } = this;
    for (const def of this.screen.layers) {
      const scene = make("div");
      this.under.screen.append(scene);
      await app.features.mount(def.id, this.parts[def.id], { scene, ask: app.ask, show: (url) => this.show(def.id, url), pick: () => app.go(["editor", "screen", "theme"]) });
    }
    const words = { fr: {}, en: {} };
    await app.features.mount("colours", this.under.light, {}, { def: { id: "colours", kind: "block", settings: {}, texts: words },
      view: { mount() {}, update: (s) => { this.leds = s.held || s.pending || !s.readable ? s.data.colours || {} : null; this.lights = s; this.update(); } } });
  }

  /* ---------------------------------------------------------------- what is chosen */
  enter([tab, sub]) {
    if (TABS.some(([id]) => id === tab)) this.tab = tab;
    if (this.subs.some(([id]) => id === sub)) this.wanted = sub;
    this.update();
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

  /* ---------------------------------------------------------------- the preview */
  show(id, url) {
    if (this.urls[id]) URL.revokeObjectURL(this.urls[id]);
    this.urls[id] = url;
    this.paintPreview();
  }

  async paintHome(theme) {                                 // the home picture of the theme that is ready, as it will be written
    const item = theme ? theme.item : null;
    if (item === this.home) return;
    this.home = item;
    let url = null;
    try { url = item && URL.createObjectURL(await this.app.panel.get("/api/preview/" + item)); } catch (e) { /* prepared again meanwhile */ }
    if (item === this.home) this.show("theme", url); else if (url) URL.revokeObjectURL(url);
  }

  paintPreview() {
    const url = this.urls[this.sub] || this.urls.theme || null, busy = !!this.screen.running;
    this.image.hidden = !url;
    if (url && this.image.src !== url) this.image.src = url;
    this.empty.hidden = !!url;
    this.empty.textContent = this.app.t("tft.empty");
    this.caption.textContent = this.app.t(busy ? "tft.wait" : "tft.simulation");
    this.frame.setAttribute("aria-busy", busy);
    this.keyboard.picture(url);
  }

  fit() {                                                  // twice its size, as long as there is room for it
    const room = this.frame.parentElement.clientWidth, [w] = this.app.tokens.tft.tramePx, edge = 2 * this.app.tokens.espacementPx[1];
    const zoom = room && room < this.zoom * w + edge ? 1 : this.zoom;
    this.zooms.show(zoom);
    this.frame.style.setProperty("--zoom", zoom);
  }

  /* ---------------------------------------------------------------- what the panel says */
  visible(id) {
    const { status } = this.app;
    return !this.parts[id] || FILES.some(([f]) => f === id) || !!(status && status.keyboard && status.features[id] && HERE.includes(status.features[id].status));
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
    }
    this.subPanel.setAttribute("aria-labelledby", "sub-" + this.sub);
    this.foot.hidden = this.tab !== "screen" || this.sub === "gif";

    this.keyboard.show({ leds: this.tab === "light" ? this.leds : null, selected: this.tab === "screen" ? "screen" : this.key });
    this.updateKey();
    this.updateTheme();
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

  updateTheme() {
    const { app } = this, { theme, error } = this.screen, all = (app.status && app.status.themes) || [];
    const sig = JSON.stringify([app.lang, all.map((t) => [t.id, t.name])]);
    if (sig !== this.listed) {
      this.listed = sig;
      this.chips = choice(all.map((t) => [t.id, t.name[app.lang] || t.name.en]), (id) => { this.wanted = "theme"; this.screen.choose(id); });
      this.themes.replaceChildren(...this.chips.el.children);
    }
    const mine = theme && app.waits("theme");
    this.chips.show(mine ? theme.theme : null);
    this.facts.hidden = !mine;
    if (mine) {
      this.how.lang.textContent = app.t("lang." + theme.lang);
      this.how.boot.textContent = app.t(theme.boot ? "tft.fromTheme" : "tft.kept");
      this.how.gif.textContent = app.t(theme.gif ? "tft.fromTheme" : "tft.kept");
    }
    this.wrong.hidden = !error;
    if (error) this.wrong.lastChild.textContent = app.sentence(error);
    this.paintHome(theme);
  }
}
