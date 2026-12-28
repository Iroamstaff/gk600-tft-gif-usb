// SPDX-License-Identifier: MIT
/* editor.js - the first destination: the keyboard in the middle, and beside it what is done to the thing that was chosen.
   Three tabs: the keys (keymap.js), the lights (lights.js), the screen. The screen has its own tabs: one for each feature of the
   group "screen" that this keyboard has.

   A feature of the screen draws in its tab, and under the keyboard (ctx.scene). One that is prepared from files or themes
   (kind "media") can also draw over the preview (ctx.overlay), and take the place of the keyboard for a while (ctx.over): the
   address says what is open there, and its view is told (open). gk600/app/README.md says what else ctx holds. */

import { Drawer, button, choice, icon, list, lock, make, note, tabs } from "/app/dom.js";
import { Steps } from "/app/history.js";
import { Keyboard, modelOf } from "/app/keyboard.js";
import { Keymap } from "/app/keymap.js";
import { Lights } from "/app/lights.js";

const TABS = [["keys", "nav.keys", "keyboard"], ["light", "nav.lighting", "sun"], ["screen", "nav.screen", "screen"]];
const HERE = ["saved", "pending", "sending", "failed"];    // a layer this keyboard has, for sure
const EMPTY = { gif: "tft.emptyGif", boot: "tft.emptyBoot" };                  // the tabs whose preview is an animation of their own
export const LAYOUTS = [["fr", "AZERTY · ISO"], ["us", "QWERTY · ANSI"]];

export class Editor {
  constructor(app) {
    Object.assign(this, { app, tab: "screen", wanted: null, sub: "theme", over: null, key: null, zoom: 2, urls: {}, frames: {}, home: null });
    this.screen = app.screen;                              // its draft
    this.keyboard = new Keyboard(app, (idx, painted) => this.pick(idx, painted));
    this.groups = { keys: new Keymap(this), light: new Lights(this) };               // the tabs that are about the keys
    this.steps = new Steps(app, () => Object.values(this.groups).find((group) => group.open) || null);
    this.features = app.features.list.filter((def) => def.group === "screen");
    this.subs = this.features.map((def) => [def.id, def.id === "theme" ? "tft.themes" : "feature." + def.id]);
    this.build();
  }

  /* ---------------------------------------------------------------- what is drawn once */
  build() {
    const { app } = this;
    this.maker = make("p", { class: "eyebrow" }); this.model = make("h1");
    this.drawer = new Drawer(app);
    const opener = () => this.drawer.opener(), { shelf } = app;
    this.profile = make("button", { type: "button", class: "btn small profile", "data-do": "profile", "aria-haspopup": "menu", "aria-expanded": false, on: { click: () => shelf.choose(this.profile) } }, icon("layers"), this.profileName = make("span"), icon("down"));
    this.tabs = tabs(TABS, (id, clicked) => { app.go(["editor", id]); if (clicked && id === "screen") this.open(this.tabs.get(id)); }, { label: "nav.editor", panel: "under" });
    this.layout = list((v) => app.setLayout(v), { "t-label": "prefs.layout" });
    this.layout.el.classList.add("plain");

    const { keys, light } = this.groups;
    this.under = { keys: keys.under, light: light.under, screen: make("div", { class: "stack" }) };
    this.scenes = Object.fromEntries(this.features.map((def) => [def.id, make("div", { hidden: true })]));       // under the keyboard
    this.overs = Object.fromEntries(this.features.filter((def) => def.kind === "media").map((def) => [def.id, make("section", { class: "scene instead", hidden: true }, opener())]));       // in its place
    this.under.screen.append(...Object.values(this.scenes));
    this.scene = make("section", { class: "scene" },
      make("header", { class: "head" }, make("div", {}, this.maker, this.model), make("div", { class: "actions" }, this.profile, opener())),
      make("div", { class: "tabrow" }, this.tabs.el, make("div", { class: "tools" }, this.layout.el, this.steps.el)), this.keyboard.el,
      this.underPanel = make("div", { id: "under", role: "tabpanel" }, Object.values(this.under)));

    this.beside = { keys: keys.el, light: light.el, screen: this.aboutScreen() };
    this.review = button("tft.review", () => app.show("review"), { pic: "next", cls: "main", attrs: { "aria-describedby": "review-why", "data-do": "review" } });
    this.foot = make("div", { class: "foot" }, this.reviewWhy = note("info", { id: "review-why" }), this.review);
    this.feet = Object.fromEntries(Object.keys(this.overs).map((id) => [id, make("div", { class: "foot", hidden: true })]));       // the button of a view, when it is not the draft's
    this.el = make("div", { class: "place over" }, this.scene, Object.values(this.overs), this.drawer.draw(Object.values(this.beside), [this.foot, Object.values(this.feet), keys.feet, light.feet].flat()));
    if ("ResizeObserver" in window) new ResizeObserver(() => this.fit()).observe(this.frame.parentElement);
  }

  aboutScreen() {
    const { app } = this, [width, height] = app.tokens.tft.tramePx;
    this.zooms = choice([[1, "1×"], [2, "2×"]], (n) => { this.zoom = n; this.fit(); }, { "t-label": "tft.zoom" });
    this.image = make("img", { alt: "", hidden: true });
    this.canvas = make("canvas", { hidden: true, width, height });
    this.empty = make("p", {});
    this.overlays = Object.fromEntries(this.features.filter((def) => def.kind === "media").map((def) => [def.id, make("div", { hidden: true }, make("div", { class: "overlay", hidden: true }))]));       // over the preview: never in it
    this.frame = make("div", { class: "tft", role: "img", "t-label": "tft.preview" }, this.image, this.canvas, this.empty, Object.values(this.overlays));
    this.caption = make("span");
    this.wrong = make("p", { class: "hint", hidden: true, role: "alert" }, icon("warning"), make("span"));
    this.subtabs = tabs(this.subs, (id, clicked) => app.go(["editor", "screen", id].concat(clicked && id === "theme" ? "local" : [])), { label: "nav.screen", panel: "sub", cls: "tabs small" });
    this.parts = Object.fromEntries(this.subs.map(([id]) => [id, make("div", { class: "stack", "data-feature": id })]));
    return make("div", { class: "stack" }, make("header", { class: "row" }, make("h2", { t: "tft.preview" }), this.zooms.el), this.frame,
      make("p", { class: "caption" }, icon("screen"), this.caption, make("span", { class: "measure" }, `${width} × ${height} px`)), this.wrong,
      this.subtabs.el, this.subPanel = make("div", { id: "sub", role: "tabpanel" }, Object.values(this.parts)));
  }

  /* The features that draw here. */
  async mount() {
    const { app } = this;
    for (const { id, kind } of [...this.features].sort((a, b) => (a.kind === "media" ? 0 : 1) - (b.kind === "media" ? 0 : 1))) {
      const more = { scene: this.scenes[id], ask: app.ask, show: (url) => this.show(id, url), go: (...path) => app.go(["editor", "screen", ...path]), pick: () => app.go(["editor", "screen", "theme", "local"]) };
      if (kind === "media") Object.assign(more, { over: this.overs[id], foot: this.feet[id], overlay: this.overlays[id].firstChild, panel: app.panel, screen: this.screen, now: () => app.now(), beside: () => this.open(document.activeElement),
        tft: app.tokens.tft, size: app.tokens.tft.tramePx, draw: (bitmap) => this.draw(id, bitmap), send: () => this.send(id), warn: () => app.warn(false), locked: () => app.lifts(false), count: (n) => app.count(n), minutes: (n) => app.minutes(n) });
      if (id === "theme") Object.assign(more, { layers: () => this.screen.layers.filter((def) => this.visible(def.id)), layer: (other) => this.screen.layer(other), nameOf: (other) => app.nameOf(other) });
      await app.features.mount(id, this.parts[id], more);
    }
    for (const group of Object.values(this.groups)) await group.mount();
    this.told = null;
    this.tellViews();
  }

  /* ---------------------------------------------------------------- what is chosen */
  enter([tab, sub, over]) {
    if (TABS.some(([id]) => id === tab)) this.tab = tab;
    if (this.groups[tab]) this.groups[tab].enter(sub, over);
    if (this.subs.some(([id]) => id === sub)) this.wanted = sub;
    this.over = this.tab === "screen" && this.overs[sub] && over ? over : null;
    if (!sub) this.app.address(this.place);                // what was left open there
    this.update();
    this.tellViews();
  }

  /* The address of what is open. The tab of the screen, only once the user has chosen one: until then it follows the keyboard. */
  get place() { const group = this.groups[this.tab]; return group ? group.place() : ["editor", "screen"].concat(this.wanted || []); }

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

  /* painted: its light was. The brush stays in the user's hand: nothing opens over the keyboard. */
  pick(idx, painted) {
    const from = document.activeElement;
    if (idx !== "screen") this.key = idx;
    if (painted) { this.app.paint(); return; }
    this.app.go(idx === "screen" ? ["editor", "screen"] : (this.groups[this.tab] || this.groups.keys).place());
    this.open(from);
  }

  /* On a narrow window the inspector comes over the keyboard. */
  open(from) { this.drawer.open(from); }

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
    const { sub } = this, moving = this.frames[sub], url = moving ? null : this.urls[sub] || (EMPTY[sub] ? null : this.urls.theme) || null, busy = sub !== "gif" && !!this.screen.running;
    this.canvas.hidden = !moving;
    this.image.hidden = !url;
    if (url && this.image.src !== url) this.image.src = url;
    this.empty.hidden = !!(url || moving);
    this.empty.textContent = this.app.t(EMPTY[sub] || "tft.empty");
    for (const [id, over] of Object.entries(this.overlays)) over.hidden = id !== sub || !(url || moving);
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
    const { current } = app.shelf, held = current ? app.t("profile.current", { name: current.name }) : app.t("nav.profiles");       // the one the keyboard has, as far as anybody knows
    if (this.profileName.textContent !== held) this.profileName.textContent = this.profile.title = held;             // a long name is cut
    if (app.catalogue && this.drawn !== app.layout) { this.drawn = app.layout; this.keyboard.draw(app.catalogue, app.layout); }

    this.chooseSub();
    this.tabs.show(this.tab);
    for (const [id] of TABS) {
      this.tabs.wait(id, app.waitsIn("editor", id));
      this.under[id].hidden = this.beside[id].hidden = id !== this.tab;
    }
    this.underPanel.setAttribute("aria-labelledby", "under-" + this.tab);
    this.subtabs.show(this.sub);
    const kinds = Object.fromEntries(this.features.map((def) => [def.id, def.kind])), files = this.features.find((def) => def.id === this.sub).accepts.length > 0;       // it has something of its own under the keyboard
    for (const [id] of this.subs) {
      this.subtabs.get(id).hidden = !this.visible(id);
      this.subtabs.wait(id, app.waits(id));
      this.parts[id].hidden = id !== this.sub;
      this.scenes[id].hidden = !(id === this.sub || kinds[id] === "layer" && !files);
      if (this.overs[id]) this.overs[id].hidden = !(id === this.sub && this.over);
    }
    this.scene.hidden = !!this.over;
    for (const group of Object.values(this.groups)) group.update();
    this.steps.el.hidden = this.tab === "screen";
    this.steps.update();
    this.showFoot();
    this.subPanel.setAttribute("aria-labelledby", "sub-" + this.sub);

    const { brush = null, picture = { selected: "screen" } } = this.groups[this.tab] || {};
    this.keyboard.use(brush);
    this.keyboard.show(picture);
    this.updateDraft();
    this.paintPreview();
  }

  /* A view that put something in its own foot gets it; the others lead to the draft. */
  showFoot() {
    const own = this.feet[this.sub], mine = !!own && own.childElementCount > 0;
    for (const foot of Object.values(this.feet)) foot.hidden = this.tab !== "screen" || foot !== own || !mine;
    this.foot.hidden = this.tab !== "screen" || mine;
  }

  /* The button that leads to the draft: the same for every tab whose part goes in the write of the screen. */
  updateDraft() {
    const { app, screen } = this, { error, ready, waits } = screen, go = screen.wanted && !screen.running && !error;
    lock(this.review, !go);
    this.reviewWhy.firstChild.replaceWith(icon(go ? "info" : "lock"));
    this.reviewWhy.lastChild.textContent = app.t(screen.running ? "tft.wait" : !screen.wanted ? "tft.choose" : !waits || !ready.theme ? "tft.oneWrite" : ready.options.gif ? "tft.withGifWhy" : "tft.noGifWhy");
    this.wrong.hidden = !error || this.sub === "gif";
    if (error) this.wrong.lastChild.textContent = app.sentence(error);
    this.paintHome();
  }
}
