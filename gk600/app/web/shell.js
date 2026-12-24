// SPDX-License-Identifier: MIT
/* shell.js - the frame around everything: the bar at the top with the four destinations, the one that is open, the strip
   of what is waiting at the bottom. It holds what the views share: the panel's last status, the words, the preferences of
   this PC, the features. It decides nothing about the keyboard: it shows what the panel says, and passes on what the user
   asks. gk600/app/README.md says how a view is made. */

import { ask, dot, icon, later, logo, make } from "/app/dom.js";
import { Editor } from "/app/editor.js";
import { Features } from "/app/features.js";
import { fields } from "/app/fields.js";
import { Detail, Drops, Strip, strip, where } from "/app/pending.js";
import { Preferences } from "/app/preferences.js";
import { follow, transport, writing } from "/app/transport.js";

const PLACES = [["editor", "keyboard"], ["macros", "macros"], ["profiles", "layers"], ["settings", "sliders"]];
const FIRST = ["editor", "screen"], ORDER = ["screen", "keys", "light", "macros", "settings"];

/* What this PC remembers. Some browsers refuse: it then lasts as long as the page. */
function remember(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
    return localStorage.getItem(key) === value;
  } catch (e) { return value === undefined ? null : false; }
}

/* A destination that is still in the older interface. ids: the parts it is about. */
class Older {
  constructor(app, word, text, ids) {
    this.drops = new Drops(app, ids);
    this.el = make("div", { class: "place alone" }, make("section", { class: "scene" }, make("h1", { t: word }), make("section", { class: "card" }, later(text), this.drops.el)));
  }
  enter() { }
  update() { this.drops.update(); }
}

export class App {
  constructor({ token, version, tokens, words }) {
    Object.assign(this, { version, tokens, words, status: null, lost: null, moved: false, sent: null, path: [], catalogue: null, kept: true, places: null, width: "" });
    this.panel = transport(token);
    const fr = /^fr/i.test(navigator.language || "fr"), lang = remember("gk600-lang"), layout = remember("gk600-kbl");
    this.lang = ["fr", "en"].includes(lang) ? lang : fr ? "fr" : "en";
    this.layout = ["fr", "us"].includes(layout) ? layout : this.lang === "fr" ? "fr" : "us";
    this.ask = (question) => ask(this, question);
    this.features = new Features({
      get: this.panel.get, post: this.panel.post, lang: () => this.lang, text: (key) => this.t(key), error: (e) => this.sentence(e.key),
      why: () => this.why(), view: (def) => (def.view4 ? import(def.view4) : fields()),
      changed: (def, now, before, mine) => this.changed(def, now, before, mine), done: (def, verb, ok) => this.done(def, verb, ok),
    });
    this.now = follow(this.panel, (status, lost) => this.tell(status, lost));
  }

  /* ---------------------------------------------------------------- words */
  t(key, params) {
    if (key.startsWith("feature.")) return this.nameOf(key.slice(8));
    let s = this.words[this.lang][key] ?? this.words.en[key] ?? (key.startsWith("e_") ? this.t("e_failed") : key);
    for (const [name, value] of Object.entries(params || {})) s = s.split("{" + name + "}").join(value);
    return s;
  }

  sentence(code) { return this.t("e_" + code); }
  errorOf(id) {                                            // why something is still waiting, in its feature's own words if it has any
    const code = this.status.features[id].error, d = this.def(id);
    return d ? this.features.sentence(d, { key: code }) : this.sentence(code);
  }

  fill(root) {
    for (const e of root.querySelectorAll("[data-t]")) e.textContent = this.t(e.dataset.t);
    for (const e of root.querySelectorAll("[data-t-label]")) e.setAttribute("aria-label", this.t(e.dataset.tLabel));
  }

  def(id) { return this.features.list.find((d) => d.id === id); }
  nameOf(id) { const d = this.def(id); return d ? d.texts[this.lang].nav || d.texts[this.lang].title : this.t("part." + id); }
  iconOf(id) { const d = this.def(id); return (d && d.icon) || "sliders"; }

  /* ---------------------------------------------------------------- what is drawn once */
  async start() {
    this.build();
    const { seuilDoubleColonne, seuilCompact } = this.tokens.surfacePx;
    this.wide = [["two", seuilDoubleColonne], ["over", seuilCompact]].map(([name, n]) => [name, matchMedia(`(min-width: ${n}px)`)]);
    for (const [, query] of this.wide) query.addEventListener("change", () => this.resize());
    this.resize();
    addEventListener("beforeunload", (e) => { if (!this.leaving && this.status && (this.status.pending.length || writing(this.status))) { e.preventDefault(); e.returnValue = ""; } });
    addEventListener("pagehide", () => this.panel.bye());
    addEventListener("pageshow", (e) => { if (e.persisted) { this.leaving = false; this.now(); } });      // back from the other interface
    document.addEventListener("click", (e) => {
      if (e.target.closest("[aria-disabled=true]")) { e.preventDefault(); e.stopImmediatePropagation(); }
      else if (e.target.closest("[data-older]")) this.leaving = true;                      // the panel keeps what is waiting
    }, true);
    addEventListener("hashchange", () => { if (this.places) this.go(location.hash.slice(1).split("/")); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.now(); });
    await this.now();
  }

  build() {
    this.links = new Map(PLACES.map(([id, pic]) => [id, make("button", { type: "button", "data-place": id, on: { click: () => this.go([id]) } }, icon(pic), make("span", { t: "nav." + id }), dot())]));
    this.link = make("span", { class: "link-state" }, icon("usb"), make("span"), make("span", { class: "measure" }));
    this.bar = make("header", { class: "bar" }, make("span", { class: "brand" }, logo(), make("span", {}, make("b", {}, "GK600"), make("i", {}, " Panel"))),
      make("nav", { "t-label": "nav.main" }, [...this.links.values()]), this.link,
      make("button", { type: "button", class: "icon-button", "t-label": "nav.help", "data-help": true, on: { click: () => this.go(["settings", "about"]) } }, icon("help")));
    this.main = make("main");
    this.strip = new Strip((what) => (what === "detail" ? this.openDetail() : what === "close" ? this.closeDetail() : this.now()));
    this.voice = make("div", { class: "unseen", "aria-live": "polite" });
    document.body.replaceChildren(this.bar, this.main, this.strip.el, this.voice);
    document.documentElement.lang = this.lang;
    this.fill(document.body);
  }

  /* "two" columns, the inspector "over" the scene, or everything one below the other ("tall"). */
  resize() {
    this.width = (this.wide.find(([, query]) => query.matches) || ["tall"])[0];
    document.documentElement.dataset.width = this.width;
  }

  /* Once the panel has said what its features are. Then it is asked only about what changes. */
  async open() {
    await this.features.load();
    this.catalogue = await this.panel.get("/api/catalog");
    this.detail = new Detail(this);
    const places = {
      editor: new Editor(this),
      macros: new Older(this, "nav.macros", "later.macros", ["macros"]),
      profiles: new Older(this, "nav.profiles", "later.profiles", []),
      settings: new Preferences(this),
    };
    this.detail.el = make("div", { class: "place" }, this.detail.scene, this.detail.side);
    this.main.replaceChildren(...Object.values(places).map((p) => p.el), this.detail.el);
    this.places = places;
    this.fill(this.main);
    this.go(location.hash.length > 1 ? location.hash.slice(1).split("/") : FIRST);
    await places.settings.mount();
    await places.editor.mount();
    this.fill(this.main);
    this.features.update(this.status);
    this.paint();
    document.documentElement.dataset.ready = "";           // for the tests: everything is in its place
  }

  /* ---------------------------------------------------------------- where we are */
  /* path: a destination, then a tab, then a tab of the screen. */
  go(path) {
    const [place, ...rest] = Object.hasOwn(this.places, path[0]) ? path : FIRST;
    this.path = [place, ...rest];
    this.shown = false;                                    // the list of what is waiting
    history.replaceState(null, "", "#" + this.path.join("/"));
    this.places[place].enter(rest);
    this.paint();
  }

  openDetail() { this.shown = true; this.moved = false; this.paint(); this.detail.enter(); }
  closeDetail() { this.shown = false; this.paint(); this.strip.button.focus(); }

  setLang(lang) {
    this.lang = document.documentElement.lang = lang;
    this.kept = remember("gk600-lang", lang);
    this.fill(document.body);
    this.features.applyLang();
    this.paint();
  }

  setLayout(layout) { this.layout = layout; this.kept = remember("gk600-kbl", layout); this.paint(); }

  /* ---------------------------------------------------------------- what the panel says */
  tell(status, lost) {
    this.lost = lost;
    if (status) {
      const { keyboard, job, pending } = status, last = this.status && this.status.job;
      // A write of the screen restarts the keyboard: the one that comes back then is not another one.
      const ours = !!job && (job.state === "running" || job.state === "done" && !(last && last.id === job.id && last.state === "done"));
      this.status = status;
      pending.sort((a, b) => this.rank(a) - this.rank(b));
      if (keyboard && this.plug && keyboard.plug !== this.plug && !ours) this.moved = true;
      if (keyboard) this.plug = keyboard.plug;
      if (!pending.length) this.moved = false;
    }
    if (status && !this.places && !this.opening) this.opening = this.open().catch((e) => { this.opening = null; console.error("open", e); });
    this.features.update(status || this.features.last || { features: {} });
    this.paint();
  }

  rank(id) { const [place, tab] = this.where(id); return ORDER.indexOf(place === "editor" ? tab : place); }
  where(id) { return where(id, (this.def(id) || {}).group); }
  waits(id) { return !!this.status && this.status.pending.includes(id); }
  waitsIn(...path) { return !!this.status && this.status.pending.some((id) => path.every((p, i) => this.where(id)[i] === p)); }
  has(id) { return !!this.places && this.places.editor.visible(id) && !!this.def(id); }

  /* Which sections of its form were changed: the words of the list. */
  changedIn(id) {
    const v = this.features.views.get(id), d = this.def(id);
    if (!d || !v || !v.state || !v.state.held) return this.t(d ? "pending.toSend" : "later.send");
    const names = Object.keys(d.settings).filter((k) => v.state.data[k] !== v.state.held[k]);
    const sections = d.sections.filter((s) => s.settings.some((k) => names.includes(k))).map((s) => this.features.t(d, "section." + s.id));
    return (sections.length ? sections : names.map((k) => this.features.t(d, k))).join(" / ");
  }

  /* "" when the keyboard can be talked to; otherwise the reason, and what to do about it. */
  why() {
    const s = this.status;
    if (this.lost) return this.sentence(this.lost);
    if (!s) return this.t("state.reading");
    if (s.conflicts.length) return `${this.t("e_conflict")} (${s.conflicts.join(", ")})`;
    if (s.keyboard_error) return this.sentence(s.keyboard_error);
    if (!s.keyboard) return this.t("e_no_keyboard");
    if (writing(s)) return this.t("e_busy");
    const need = s.keyboard.needs.all;
    return need && s.features.settings.locked === need ? this.t("e_risk_needed") : "";
  }

  changed(def, now, before, mine) {
    if (this.status) {                                     // at once, without waiting for the next status
      const { features, pending } = this.status;
      features[def.id] = now;
      this.status.pending = pending.filter((id) => id !== def.id).concat(now.pending ? def.id : []).sort((a, b) => this.rank(a) - this.rank(b));
    }
    if (this.places) { this.places.editor.screen.changed(def, now, before, mine); this.paint(); }
  }

  done(def, verb, ok) {
    if (verb === "send" && ok) {                           // said for a moment, then the strip goes back to the rest
      this.sent = def.id;
      clearTimeout(this.sentTimer);
      this.sentTimer = setTimeout(() => { this.sent = null; this.paint(); }, this.tokens.dureeMs.confirmation);
    }
    this.now();
  }

  say(text) { this.voice.textContent = text; }

  /* ---------------------------------------------------------------- what is shown */
  paint() {
    const s = this.status, kb = s && s.keyboard;
    for (const [id, b] of this.links) {
      if (id === this.path[0]) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
      b.querySelector(".dot").hidden = !this.waitsIn(id);
    }
    const state = this.lost ? "strip.lost" : !s ? "state.reading" : s.conflicts.length ? "nav.conflict" : s.keyboard_error === "several" ? "nav.several" : kb ? "nav.usb" : "nav.noUsb";
    this.link.children[1].textContent = this.t(state);
    this.link.children[2].textContent = kb && !this.lost ? kb.firmware : "";
    this.link.toggleAttribute("data-off", state !== "nav.usb");

    const what = strip(this, (key, p) => this.t(key, p), (id) => this.nameOf(id), (id) => this.errorOf(id)), open = !!this.shown;
    this.strip.show(what, open, this);
    const kind = what ? what.kind : "";
    if (kind !== this.kind && kind && kind !== "pending") this.say([what.title, ...what.parts].join(". "));
    this.kind = kind;

    if (!this.places) return;
    for (const [id, place] of Object.entries(this.places)) place.el.hidden = open || id !== this.path[0];
    this.detail.el.hidden = !open;
    (open ? this.detail : this.places[this.path[0]]).update();
    document.title = `GK600 · ${open ? this.t("pending.title") : this.t("nav." + this.path[0])}`;
  }
}
