// SPDX-License-Identifier: MIT
/* shell.js - the frame around everything: the bar at the top with the four destinations, the one that is open, the strip
   of what is waiting at the bottom. For a while, something else can take the place of a destination: the list of what is
   waiting, the draft of the screen, its repair, a long write. It holds what the views share: the panel's last status, the words, the
   preferences of this PC, the features. It decides nothing about the keyboard: it shows what the panel says, and passes on
   what the user asks. gk600/app/README.md says how a view is made. */

import { Words } from "/app/actions.js";
import { ask, dot, icon, logo, make, ring } from "/app/dom.js";
import { Editor } from "/app/editor.js";
import { Features } from "/app/features.js";
import { fields } from "/app/fields.js";
import { journal } from "/app/log.js";
import { Macros } from "/app/macros.js";
import { Detail, Strip, strip, where } from "/app/pending.js";
import { Preferences } from "/app/preferences.js";
import { Profiles } from "/app/profiles.js";
import { Repair } from "/app/repair.js";
import { Review } from "/app/review.js";
import { Warning, missing } from "/app/risk.js";
import { Screen } from "/app/screen.js";
import { Sequences } from "/app/sequences.js";
import { Shelf } from "/app/shelf.js";
import { Transfer } from "/app/transfer.js";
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

export class App {
  constructor({ token, repo, tokens, words, news }) {
    Object.assign(this, { repo, tokens, words, news, status: null, lost: null, moved: false, sent: null, path: [], catalogue: null, kept: true, places: null, shown: null, warning: null, width: "" });
    this.panel = transport(token);
    const fr = /^fr/i.test(navigator.language || "fr"), lang = remember("gk600-lang"), layout = remember("gk600-kbl");
    this.lang = ["fr", "en"].includes(lang) ? lang : fr ? "fr" : "en";
    this.layout = ["fr", "us"].includes(layout) ? layout : this.lang === "fr" ? "fr" : "us";
    this.ask = (question) => ask(this, question);
    this.features = new Features({
      get: this.panel.get, post: this.panel.post, send: this.panel.send, lang: () => this.lang, text: (key) => this.t(key), error: (e) => this.sentence(e.key),
      why: () => this.why(), view: (def) => (def.view4 ? import(def.view4) : fields()),
      changed: (def, now, before, mine) => this.changed(def, now, before, mine), done: (def, verb, ok) => this.done(def, verb, ok),
    });
    this.now = follow(this.panel, (status, lost) => this.tell(status, lost));
  }

  /* ---------------------------------------------------------------- words */
  t(key, params) {
    if (key.startsWith("feature.")) return this.nameOf(key.slice(8));
    if (key.startsWith("mode.")) return this.features.t(this.def(key.slice(5)), "mode");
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

  count(n) { return String(n).replace(".", this.lang === "fr" ? "," : "."); }
  minutes(n) { return this.t("time.minutes", { n: this.count(n.toFixed(1)) }); }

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
    addEventListener("beforeunload", (e) => { if (!this.leaving && this.status && (this.status.pending.length || writing(this.status) || this.places && (this.places.macros.recording || this.shelf.writing))) { e.preventDefault(); e.returnValue = ""; } });
    addEventListener("pagehide", () => this.panel.bye());
    addEventListener("pageshow", (e) => { if (e.persisted) { this.leaving = false; this.now(); } });      // back from the other interface
    document.addEventListener("click", (e) => {
      if (e.target.closest("[aria-disabled=true]")) { e.preventDefault(); e.stopImmediatePropagation(); }
      else if (e.target.closest("[data-older]")) this.leaving = true;                      // the panel keeps what is waiting
    }, true);
    document.addEventListener("keydown", (e) => this.shortcut(e));
    addEventListener("hashchange", () => { if (this.places) this.go(location.hash.slice(1).split("/")); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.now(); });
    await this.now();
  }

  build() {
    this.links = new Map(PLACES.map(([id, pic]) => [id, make("button", { type: "button", "data-place": id, on: { click: () => this.go([id]) } }, icon(pic), make("span", { t: "nav." + id }), dot())]));
    this.links.get("settings").append(this.newer = ring());
    this.link = make("span", { class: "link-state" }, icon("usb"), make("span"), make("span", { class: "measure" }));
    this.bar = make("header", { class: "bar" }, make("span", { class: "brand" }, logo(), make("span", {}, make("b", {}, "GK600"), make("i", {}, " Panel"))),
      make("nav", { "t-label": "nav.main" }, [...this.links.values()]), this.link,
      this.help = make("button", { type: "button", class: "icon-button", "data-help": true, on: { click: () => this.go(["settings", "about"]) } }, icon("help"), make("span")));
    this.main = make("main");
    this.strip = new Strip((what) => ({ detail: () => this.show("detail"), job: () => this.show("job"), close: () => this.hide(), log: () => journal(this), risk: () => this.warn(false), retry: () => this.now(), fix: () => this.go(this.spot("macros")) }[what]()));
    this.voice = make("div", { class: "unseen", "aria-live": "polite" });
    document.body.replaceChildren(this.bar, this.main, this.strip.el, this.voice);
    document.documentElement.lang = this.lang;
    this.fill(document.body);
  }

  /* Ctrl + S: what the keyboard has, on this PC. Never the page, that the browser would offer to keep. While the keys of the user are listened to
     (capture.js), it does not come here. */
  shortcut(e) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || (e.key || "").toLowerCase() !== "s") return;
    e.preventDefault();
    if (this.places && !e.repeat) this.shelf.keep();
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
    this.macros = new Macros(this);
    this.names = new Words(this, this.macros);
    this.shelf = new Shelf(this);
    this.screen = new Screen(this);
    this.detail = new Detail(this); this.review = new Review(this); this.repair = new Repair(this); this.transfer = new Transfer(this);
    this.over = { detail: this.detail, review: this.review, repair: this.repair, job: this.transfer };
    const places = {
      editor: new Editor(this),
      macros: new Sequences(this),
      profiles: new Profiles(this),
      settings: new Preferences(this),
    };
    this.main.replaceChildren(...Object.values(places).concat(Object.values(this.over)).map((p) => p.el));
    this.places = places;
    this.fill(this.main);
    this.go(location.hash.length > 1 ? location.hash.slice(1).split("/") : FIRST);
    for (const place of [places.settings, places.macros, places.editor]) await place.mount();
    this.fill(this.main);
    this.features.update(this.status);
    if (writing(this.status) && !this.shown) this.show("job");        // the page was loaded again in the middle of a write
    this.paint();
    document.documentElement.dataset.ready = "";           // for the tests: everything is in its place
  }

  /* ---------------------------------------------------------------- where we are */
  /* path: a destination, then a tab, then a part of this tab (of the screen, the lights, the layers of the keys), then what is open there: something
     in place of the keyboard, or the number of a key. The macros: the number of a slot. */
  go(path) {
    const [place, ...rest] = Object.hasOwn(this.places, path[0]) ? path : FIRST, was = this.path[0];
    this.address([place, ...rest]);
    this.shown = null;
    this.places[place].enter(rest, was);
    this.paint();
    this.links.get(place).scrollIntoView({ block: "nearest", inline: "nearest" });       // a narrow window does not show them all
  }

  /* The same place, said more precisely. */
  address(path) { this.path = path; history.replaceState(null, "", "#" + path.join("/")); }

  /* "detail", "review", "repair" or "job", in place of the destination; then back to it, where the user was. */
  show(what) {
    if (!this.shown) this.from = document.activeElement;
    this.shown = what;
    if (what === "detail") this.moved = false;
    this.paint();
    this.over[what].enter();
  }

  hide() {
    const back = this.shown === "detail" ? this.strip.button : this.from;
    this.shown = null;
    this.paint();
    (back && back.isConnected && back.offsetParent ? back : this.links.get(this.path[0])).focus();
  }

  /* What the user must accept before the keyboard can be used, or (screen) before its screen is written; null: nothing. */
  lifts(screen) { return missing(this.status, screen); }

  /* The warning. true: the user typed the word, and the panel lifted its lock. Nothing was sent. */
  async warn(screen, what) {
    const lift = this.lifts(screen);
    if (!lift || this.warning) return false;
    this.warning = new Warning(this, lift, what);
    const yes = await this.warning.answer;
    this.warning = null;
    this.paint();
    return yes;
  }

  /* The user stopped the panel (update.js): nothing is asked to it any more, and the page can go without a question. */
  ended() { this.leaving = true; this.now.stop(); }

  /* The locks again, for a keyboard nobody tried, or its screen. */
  async relock() {
    try { await this.panel.post("/api/risk/clear", {}); this.say(this.t("risk.cleared")); } catch (e) { this.say(this.sentence(e.key)); }
    await this.now();
  }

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
      if (this.transfer) this.transfer.known(status);
      const { keyboard, job, pending } = status, last = this.status && this.status.job;
      // A write of the screen restarts the keyboard: the one that comes back then is not another one.
      const over = !!job && job.state === "done" && !(last && last.id === job.id && last.state === "done"), ours = over || !!job && job.state === "running";
      if (over && this.status) this.confirm({ job });       // not one that was over before the page was opened
      this.status = status;
      pending.sort((a, b) => this.rank(a) - this.rank(b));
      if (keyboard && this.plug && keyboard.plug !== this.plug && !ours) this.moved = true;
      if (keyboard) this.plug = keyboard.plug;
      if (!pending.length) this.moved = false;
      if (this.warning && !this.warning.busy && !this.warning.fits(keyboard)) { this.warning.close(false); this.say(this.sentence("risk_changed")); }
    }
    if (status && !this.places && !this.opening) this.opening = this.open().catch((e) => { this.opening = null; console.error("open", e); });
    this.features.update(status || this.features.last || { features: {} });
    this.paint();
  }

  /* What the keyboard has just accepted, or what is kept on this PC now: said for a moment, then the strip goes back to the rest. */
  confirm(what) {
    this.sent = what;
    clearTimeout(this.sentTimer);
    this.sentTimer = setTimeout(() => { this.sent = null; this.paint(); }, this.tokens.dureeMs.confirmation);
  }

  get busy() { return writing(this.status); }

  /* The order of the destinations and of their tabs, then the panel's own. */
  rank(id) { const [place, tab] = this.where(id), ids = Object.keys(this.status.features); return ORDER.indexOf(place === "editor" ? tab : place) * ids.length + ids.indexOf(id); }
  where(id) { return where(id, (this.def(id) || {}).group); }
  /* The same, down to the very thing that was changed when its view says which one. */
  spot(id) { const v = this.features.views.get(id), at = v && v.state && v.view.spot && v.view.spot(v.state); return this.where(id).concat(at || []); }
  waits(id) { return !!this.status && this.status.pending.includes(id); }
  waitsIn(...path) { return !!this.status && this.status.pending.some((id) => path.every((p, i) => this.where(id)[i] === p)); }
  has(id) { return !!this.places && this.places.editor.visible(id) && !!this.def(id); }

  /* Which sections of its form were changed: the words of the list. A view may have better ones. */
  changedIn(id) {
    const v = this.features.views.get(id), d = this.def(id);
    if (v && v.state && v.state.prepared) return v.state.prepared.name;
    if (v && v.state && v.view.changed) return v.view.changed(v.state) || this.t("pending.toSend");
    if (!v || !v.state || !v.state.held) return this.t("pending.toSend");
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
    if (!this.places) return;
    this.screen.changed(def, now, before, mine);
    if (def.kind === "media" && def.id !== "theme") this.features.repaint("theme");              // the gallery says which files of its own wait
    this.paint();
  }

  done(def, verb, ok) {
    if (verb === "send" && ok) this.confirm({ id: def.id });
    this.now();
  }

  say(text) { this.voice.textContent = text; }

  /* What there is to read about the panel itself, next to the question mark: a newer version, or what the last one brought. */
  get notice() { const { update, news } = this.status || {}; return update && update.available ? this.t("update.short", { tag: update.tag }) : news ? this.t("news.short") : ""; }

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
    const { notice } = this;
    this.help.lastChild.textContent = notice; this.help.lastChild.hidden = !notice;
    this.help.setAttribute("aria-label", [this.t("nav.help"), notice].filter(Boolean).join(" · "));
    const newer = !!s && s.update.available;                  // it takes some room: in a narrow window, the destination stays in sight
    if (this.newer.hidden === newer) { this.newer.hidden = !newer; this.links.get(this.path[0] || FIRST[0]).scrollIntoView({ block: "nearest", inline: "nearest" }); }

    const what = strip(this, (key, p) => this.t(key, p), (id) => this.nameOf(id), (id) => this.errorOf(id));
    this.strip.show(what, this.shown, this);
    const kind = what ? what.kind : "";
    if (kind !== this.kind && kind && !["pending", "writing", "written"].includes(kind)) this.say([what.title, ...what.parts].join(". "));      // a long write speaks for itself
    this.kind = kind;

    if (!this.places) return;
    this.transfer.tell();
    this.shelf.follow();
    if (this.shown === "review" && !this.review.alive) { this.hide(); return; }
    for (const [id, place] of Object.entries(this.places)) {
      const gone = !place.el.hidden && (!!this.shown || id !== this.path[0]);
      place.el.hidden = !!this.shown || id !== this.path[0];
      if (gone && place.leave) place.leave();              // the user looks at something else now
    }
    for (const [id, one] of Object.entries(this.over)) one.el.hidden = id !== this.shown;
    (this.shown ? this.over[this.shown] : this.places[this.path[0]]).update();
    document.title = `GK600 · ${this.shown === "job" ? this.transfer.title.textContent : this.t({ detail: "pending.title", review: "tft.draft", repair: "repair.title" }[this.shown] || "nav." + this.path[0])}`;
  }
}
