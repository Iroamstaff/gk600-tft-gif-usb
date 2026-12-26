// SPDX-License-Identifier: MIT
/* packing.js - what goes in a profile and what comes out of it, and the window that asks before each of them: kept on this PC, imported, opened
   as changes that wait, applied to the keyboard (board 21). Each one says what is in the profile, block by block, and what would be lost. Only
   the last one writes to the keyboard, once the user agreed to the name of the profile, to the keyboard and to the blocks. What is done
   with the answers is in shelf.js. */

import { button, icon, lock, make, newId, note, say, tick, tool } from "/app/dom.js";
import { nameOf } from "/app/keyboard.js";
import { several } from "/app/pending.js";

const FORMAT = "gk600-profile", VERSION = 1;               // gk600/app/profiles.py
const NAME = 60;                                           // letters in a name, at most
const INSIDE = { macros: "macros", keys: "actions", fnkeys: "actions" };      // what a feature wraps, and a profile does not
const CUSTOM = "custom";                                   // the mode of the lights that shows the colours of the keys
const BEFORE = ["bad_request", "too_long"];                // refused as a whole: nothing was written

/* ---------------------------------------------------------------- a profile, and what the features take */
/* Is it one that this panel understands? */
export const ours = (p) => !!p && p.format === FORMAT && p.version === VERSION;

const blank = (colours) => !Object.keys((colours || {}).colours || {}).length;                   // no colour at all: sent, it would turn the lights off

/* The blocks that are in it, among all the ones that can be. */
export const inside = (p, blocks) => blocks.filter((id) => p[id] != null && !(id === "colours" && blank(p[id])));

/* What a profile keeps of a block, or null: nobody ever gave the keyboard anything there. data: every setting of its feature. */
function bare(id, data) {
  if (INSIDE[id]) return data[INSIDE[id]];
  if (id === "colours") return blank(data) ? null : { colours: data.colours, brightness: data.brightness };
  return id === "lighting" && data.effect === CUSTOM ? { effect: CUSTOM, brightness: data.brightness } : data;
}

/* The other way: { feature: what it is given }. The colours go with the mode that shows them: when the profile has both, they are one change. */
export function unpack(p, blocks) {
  const out = Object.fromEntries(inside(p, blocks).map((id) => [id, INSIDE[id] ? { [INSIDE[id]]: p[id] } : p[id]])), { colours, lighting } = out;
  if (colours && lighting && lighting.effect === CUSTOM) { out.colours = { ...colours, brightness: lighting.brightness ?? colours.brightness }; delete out.lighting; }
  return out;
}

/* ---------------------------------------------------------------- what the windows are made of */
/* One line for each block: a pictogram, its name, and what there is to say of it. */
export class Blocks {
  constructor(app) { this.app = app; this.el = make("ul", { class: "blocks" }); }
  show(lines) {
    const now = JSON.stringify([lines, this.app.lang]);
    if (now === this.now) return;
    this.now = now;
    this.el.replaceChildren(...lines.map(({ id, pic = "check", text }) => make("li", { "data-block": id }, icon(pic), make("span", {}, this.app.t("block." + id)), text && make("span", { class: "help" }, text))));
  }
}

/* The keyboard on the cable: its name and its firmware. */
const target = (app, kb = app.status.keyboard) => (kb ? `${nameOf(kb, app)} · ${kb.firmware}` : app.t("nav.noUsb"));

/* Something the user has to know, with what can be done about it. show(null): nothing. */
class Alert {
  constructor(...more) { this.el = make("div", { class: "alert", role: "alert", hidden: true }, icon("warning"), make("div", {}, this.head = make("strong"), this.text = make("p"), more)); }
  show(head, text = "", pic = "warning") {
    this.el.hidden = !head;
    if (!head) return;
    if (this.pic !== pic) { this.pic = pic; this.el.firstChild.replaceWith(icon(pic)); }
    if (this.head.textContent !== head) this.head.textContent = head;
    if (this.text.textContent !== text) this.text.textContent = text;
    this.text.hidden = !text;
  }
}

/* A window over the page, about one profile: what it is about, a question, what is in it, its two buttons, and why the second one waits. closed: a
   promise of what it was closed with; undefined: the user changed his mind. Nothing closes it while something is being written (busy). */
class Box {
  constructor(app, { pic, go = pic, about = "", title }) {
    const head = newId("box"), why = newId("box");
    Object.assign(this, { app, pic: go, busy: false, value: undefined, wrong: "" });
    this.about = make("p", { class: "eyebrow" }, about);
    this.body = make("div", { class: "stack" });
    this.alert = new Alert();
    this.why = note("info", { id: why, "aria-live": "polite" });
    this.no = button("nav.cancel", () => this.close(), { attrs: { "data-do": "no" } });
    this.yes = tool("yes", go, "main", () => this.go(), { "aria-describedby": why });
    this.el = make("dialog", { class: "dialog asks", "aria-labelledby": head, on: { cancel: (e) => { if (this.busy) e.preventDefault(); }, keydown: (e) => { if (e.key === "Escape" && this.busy) e.preventDefault(); } } },
      make("header", { class: "head" }, make("span", { class: "tile" }, icon(pic)), make("div", {}, this.about, make("h2", { id: head }, title)),
        make("button", { type: "button", class: "icon-button", "t-label": "nav.close", on: { click: () => this.close() } }, icon("close"))),
      this.body, make("div", { class: "actions" }, this.no, this.yes));
    this.closed = new Promise((done) => this.el.addEventListener("close", () => { this.el.remove(); done(this.value); }));
  }

  show() {
    document.body.append(this.el);
    this.app.fill(this.el);
    this.update();
    this.el.showModal();
    (this.first || this.no).focus();
    if (this.first) this.first.select();
  }

  close(value) { if (!this.busy) { this.value = value; this.el.close(); } }
  says(code) { return this.app.t(code === "bad_request" ? "import.bad" : code === "risk_changed" ? "apply.moved" : "e_" + code); }

  /* text: under everything else; stop: it is why the second button waits. word, pic: what this one says. */
  foot(text, stop, word, pic = this.pic) {
    this.why.hidden = !text;
    this.why.firstChild.replaceWith(icon(stop ? "lock" : "info"));
    say(this.why, text);
    lock(this.yes, stop || this.busy);
    this.yes.firstChild.replaceWith(icon(pic));
    say(this.yes, word);
  }

  /* The panel checks the profile, and keeps it in a file of its own. */
  async keep(profile) {
    this.busy = true; this.wrong = ""; this.update();
    let id = null;
    try { id = (await this.app.panel.post("/api/profiles/save", { profile })).id; } catch (e) { this.wrong = e.key || "failed"; }
    this.busy = false;
    if (id) this.close({ id, name: profile.name, n: inside(profile, this.app.shelf.blocks).length }); else this.update();
  }
}

/* The name of a profile. done(): Enter. */
function field(app, value, box, done) {
  const id = newId("name"), input = make("input", { type: "text", id, class: "field", maxlength: NAME, value: value.slice(0, NAME), autocomplete: "off", spellcheck: "false",
    on: { input: () => box.update(), keydown: (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); done(); } } } });
  return { input, el: make("div", {}, make("label", { for: id, t: "keep.name" }), input), get value() { return input.value.trim(); } };
}

/* ---------------------------------------------------------------- kept on this PC */
/* The keyboard is read again, block by block, and what waits stays. What waits goes in the profile if the user wants it to. What could not be
   read is left out: the copy is not whole, and the button says so. */
export class Keep extends Box {
  constructor(app) {
    super(app, { pic: "save", title: app.t("profile.save") });
    const { list } = app.shelf, names = (list || []).map((p) => p.name), day = app.t("keep.new", { day: app.shelf.day(new Date(), "long") });
    let name = day, n = 1;
    while (names.includes(name)) name = `${day} (${++n})`;
    Object.assign(this, { held: {}, now: "", mine: true });                    // held: { block: what the keyboard holds, as it was just read }
    this.name = field(app, name, this, () => { if (!this.missing.length) this.go(); });
    this.first = this.name.input;
    this.blocks = new Blocks(app);
    this.with = tick((on) => { this.mine = on; this.update(); }, make("span", { t: "keep.drafts" }), { cls: "switch" });
    this.with.input.dataset.do = "mine";
    this.reread = button("read_kb", () => { this.first.focus(); this.read(); }, { pic: "refresh", cls: "small", attrs: { "data-do": "reread" } });
    this.part = new Alert(this.reread);
    this.light = note("info", { t: "profile.lighting" });
    this.body.append(this.name.el, this.blocks.el, this.with.el, this.light, this.part.el, this.alert.el, this.why);
  }

  show() { super.show(); this.read(); }

  async read() {
    if (this.now) return;
    const { shelf } = this.app;
    this.held = {};
    this.about.textContent = target(this.app);
    for (const id of shelf.blocks) {
      if (!this.el.open) return;                           // the user changed his mind
      this.now = id; this.update();
      const state = await shelf.read(id);
      if (state) this.held[id] = state.held;
    }
    this.now = ""; this.update();
  }

  /* What each block puts in the profile (value; null: nothing), and where it comes from (how). */
  get entries() {
    const { app, held, now } = this, { features, shelf } = app;
    const all = shelf.blocks.map((id) => {
      const { def, state: s } = features.views.get(id), whole = (data) => data && { ...Object.fromEntries(Object.entries(def.settings).map(([k, d]) => [k, d.default])), ...data };
      const wrong = s.pending && s.changes === null && !!s.error, value = (data) => (data ? bare(id, whole(data)) : null);
      if (this.mine && s.pending && !wrong) return { id, how: "draft", value: value(s.data) };
      if (!(id in held)) return { id, how: now === id ? "reading" : now ? "next" : s.readable ? "lost" : "cannot", value: null };
      return { id, how: value(held[id]) === null ? "none" : this.mine && wrong ? "wrong" : "read", value: value(held[id]) };
    });
    const [colours, lighting] = ["colours", "lighting"].map((id) => all.find((e) => e.id === id));
    if (colours && lighting && colours.how === "draft" && colours.value && lighting.how !== "draft") Object.assign(lighting, { how: "with", value: { effect: CUSTOM, brightness: colours.value.brightness } });
    return all;
  }

  get missing() { return this.entries.filter(({ how }) => ["reading", "next", "lost", "cannot"].includes(how)); }

  update() {
    const { app, now, entries, missing, busy } = this, { shelf } = app, t = (word, params) => app.t(word, params), there = entries.filter(({ value }) => value !== null), why = app.why();
    this.blocks.show(entries.map(({ id, how, value }) => ({ id, pic: { reading: "refresh", next: "more", none: "close", lost: "warning", cannot: "warning", wrong: "warning" }[how] || (value === null ? "close" : "check"), text: how === "next" ? "" : how === "reading" ? t("state.reading") : t("keep." + (value === null && how === "draft" ? "none" : how)) })));
    this.with.el.hidden = !shelf.blocks.some((id) => app.waits(id));
    this.with.input.checked = this.mine;
    this.light.hidden = !there.some(({ id, how }) => id === "lighting" && how === "read");
    const lost = !now && missing.length > 0;
    this.part.show(lost && t("keep.partial"), lost ? [t("keep.missing", { blocks: shelf.some(missing.map(({ id }) => id)) }), why].filter(Boolean).join(" ") : "");
    this.reread.hidden = missing.every(({ how }) => how === "cannot");
    lock(this.reread, why);
    this.alert.show(this.wrong && this.says(this.wrong));
    const stop = now ? t("keep.reading") : !there.length ? t("keep.nothing") : !this.name.value ? t("keep.noName") : "";
    this.foot(stop || (this.with.el.hidden ? t("keep.quiet") : t("keep.still")), !!stop, t(lost && there.length ? "keep.anyway" : "profile.save"));
    this.name.input.readOnly = busy;
  }

  async go() {
    if (this.busy || this.now) return;
    await this.app.features.saved();
    const there = this.entries.filter(({ value }) => value !== null), name = this.name.value;
    if (there.length && name && !this.now) await this.keep(Object.assign({ format: FORMAT, version: VERSION, name }, Object.fromEntries(there.map(({ id, value }) => [id, value]))));
  }
}

/* ---------------------------------------------------------------- imported */
/* A file of the user, once he has seen what is in it. It joins the others: nothing goes to the keyboard. */
export class Import extends Box {
  constructor(app, profile, file) {
    super(app, { pic: "receive", about: file, title: app.t("import.title") });
    const { shelf } = app, ids = inside(profile, shelf.blocks), saved = typeof profile.saved === "string" ? shelf.full(profile.saved) : "";
    this.profile = profile;
    this.name = field(app, String(profile.name || ""), this, () => this.go());
    this.first = this.name.input;
    this.body.append(this.name.el, make("div", { class: "card about" }, make("div", { class: "row" }, make("strong", {}, app.t(...several("profile.blocks", ids.length))), make("span", { class: "measure" }, saved)), make("p", {}, `${shelf.sentence(ids)}.`),
      profile.backup && note("info", { t: "import.backup" })), this.alert.el, this.why);
  }

  update() {
    const { app } = this, named = !!this.name.value;
    this.alert.show(this.wrong && this.says(this.wrong));
    this.foot(app.t(named ? "import.quiet" : "keep.noName"), !named, app.t("profile.import"));
  }

  async go() {
    const { backup, ...rest } = this.profile, name = this.name.value;          // it does not come from the panel of this PC: it is the user's now
    if (!this.busy && name) await this.keep({ ...rest, name });
  }
}

/* ---------------------------------------------------------------- opened as changes that wait */
/* Only asked when something of the user waits already in one of its blocks (hits): he says which ones are opened. */
export class Open extends Box {
  constructor(app, p, ids, hits) {
    super(app, { pic: "folder", about: app.shelf.name(p), title: app.t("open.title") });
    this.ids = new Set(ids.filter((id) => !hits.includes(id)));
    const waits = (id, { changes } = app.status.features[id]) => (changes == null ? app.t("pending.toSend") : app.t(...several("pending", changes)));
    const line = (id) => {
      const says = [id === "colours" && p.parts.includes("lighting") && !ids.includes("lighting") && app.t("open.mode"), hits.includes(id) && waits(id)].filter(Boolean).join(" · ");
      const one = tick((on) => { this.ids[on ? "add" : "delete"](id); this.update(); }, make("span", { class: "what" }, make("span", {}, app.t("block." + id)), says && make("span", { class: "help" }, says)));
      one.input.checked = this.ids.has(id);
      one.input.dataset.block = id;
      return one.el;
    };
    this.body.append(make("p", { t: "open.text" }), make("div", { class: "picks" }, ids.map(line)), this.why);
  }

  update() {
    const { app, ids } = this, n = ids.size;
    this.foot(app.t(n ? "open.quiet" : "open.none"), !n, app.t(...several("open.yes", n)));
  }

  go() { if (this.ids.size) this.close([...this.ids]); }
}

/* ---------------------------------------------------------------- applied to the keyboard */
/* A macro goes with the keys that play it. What the profile leaves alone, and that has to be known as well: the layers of the keys when it has
   macros, the macros when one of its keys plays one. */
const plays = ([, a]) => a?.type === "macro";
export function beside(app, p) {
  const layers = app.macros.layers.map((def) => def.id);
  return p.macros ? layers.filter((id) => !p[id]) : layers.some((id) => Object.entries(p[id] || {}).some(plays)) ? ["macros"] : [];
}

/* keys: the ones that would play a slot without a macro once the profile is there. The firmware does not look whether there is one (see lacks()
   of macros.js). unsure: what nobody could read, so that there may be others. */
function orphans(app, p) {
  const { features, macros: { layers }, names } = app, rest = beside(app, p), all = { ...p };
  for (const id of rest) { const v = features.views.get(id); all[id] = v && v.state && v.state.held && features.here(v) ? bare(id, v.state.held) : null; }
  const empty = ([, a]) => !!all.macros && !((all.macros[a.index] || {}).steps || []).length;
  return { keys: layers.filter(({ id }) => p[id] || p.macros).flatMap((def) => Object.entries(all[def.id] || {}).filter(plays).filter(empty).map(([key]) => names.combo(def, Number(key)))), unsure: rest.filter((id) => !all[id]) };
}

/* The panel writes the blocks one after the other, and each one is confirmed by the keyboard. Not all at once: when one of them fails, nobody
   knows how far it went before the keyboard is read again, and then each block of the profile is compared with it. */
export class Apply extends Box {
  constructor(app, p, profile) {
    const { shelf, status } = app, ids = inside(profile, shelf.blocks), [word, params] = several("apply.title", ids.length);
    super(app, { pic: "layers", go: "send", about: shelf.name(p), title: app.t(word, params) });
    Object.assign(this, { p, ids, step: "ask", now: "", plug: (status.keyboard || {}).plug, agreed: false });
    // the colours are sent with the mode that shows them: an effect that waits goes too
    this.hits = () => [...ids, ...(ids.includes("colours") && !ids.includes("lighting") ? ["lighting"] : [])].filter((id) => app.waits(id));
    this.target = make("strong");
    this.blocks = new Blocks(app);
    this.over = tick((on) => { this.agreed = on; this.update(); }, this.what = make("span"));
    this.over.input.dataset.do = "replace";
    const { keys, unsure } = orphans(app, profile);
    this.notes = make("div", { class: "stack" }, make("p", { t: "apply.warning" }),
      ids.includes("lighting") ? note("info", { t: "profile.lighting" }) : ids.includes("colours") && note("info", { t: "apply.mode" }), note("info", { t: app.waits("gif") ? "apply.gif" : "apply.media" }),
      (keys.length || unsure.length) > 0 && make("div", { class: "alert", "data-role": "orphans" }, icon("warning"), make("div", {}, make("strong", { t: "apply.orphans" }),
        keys.length > 0 && make("p", {}, app.t("apply.orphansText", { keys: keys.join(", ") })), unsure.length > 0 && make("p", {}, app.t("apply.unsure", { blocks: shelf.some(unsure) })))),
      this.over.el);
    this.body.append(make("div", { class: "card about" }, this.target, this.names = make("p", {}, `${shelf.sentence(ids)}.`)), this.alert.el, this.blocks.el, this.notes, this.why);
  }

  /* The other steps: "wrong", refused as a whole; "broken", nobody knows how far it went; "seen", what there is on the keyboard now. */
  get holds() { return (this.app.shelf.get(this.p.id) || { holds: {} }).holds; }

  update() {
    const { app, now, busy, ids } = this, t = (word, params) => app.t(word, params), why = app.why(), moved = !busy && !why && app.status.keyboard.plug !== this.plug;
    if (moved && this.step === "seen") this.step = "broken";       // it is about another keyboard now
    const { step } = this, ask = step === "ask", hits = ask && !busy ? this.hits() : [];
    if (!busy) this.target.textContent = target(app);
    this.notes.hidden = !ask || busy;
    this.over.el.hidden = !hits.length;
    this.what.textContent = t("apply.replace", { what: app.shelf.waiting(hits) });
    const on = ids.filter((id) => this.holds[id]);
    this.names.hidden = ["broken", "seen"].includes(step);           // one by one then
    this.blocks.el.hidden = !this.names.hidden;
    if (!this.blocks.el.hidden) this.blocks.show(ids.map((id) => ({ id, pic: now === id ? "refresh" : step === "seen" ? (this.holds[id] ? "check" : "close") : "more", text: now === id ? t("state.reading") : step === "seen" ? t(this.holds[id] ? "profile.held" : this.holds[id] === false ? "apply.not" : "keep.cannot") : "" })));
    if (step === "wrong") this.alert.show(this.says(this.wrong));
    else if (step === "broken") this.alert.show(t("apply.interrupted"), this.says(this.wrong));
    else if (step === "seen") this.alert.show(on.length === ids.length ? t(...several("apply.all", on.length)) : t("apply.some", { n: on.length, all: ids.length }), t(on.length === ids.length ? "apply.allNext" : "apply.someNext"), on.length === ids.length ? "check" : "warning");
    else this.alert.show("");
    if (busy && !now) this.foot(t("apply.running"), false, t("state.sending"));
    else if (now) this.foot(t("keep.reading"), true, t("read_kb"), "refresh");
    else if (step === "wrong") this.foot("", true, t(...several("apply.yes", ids.length)));
    else if (step === "broken") this.foot(why, !!why, t("read_kb"), "refresh");
    else if (step === "seen" && on.length === ids.length) this.foot("", false, t("nav.close"), "check");
    else {
      const stop = why || (moved ? t("apply.moved") : hits.length && !this.agreed ? t("apply.tick") : "");
      this.foot(stop, !!stop, step === "seen" ? t("apply.again") : t(...several("apply.yes", ids.length)));
    }
    this.no.hidden = step === "seen" && on.length === ids.length;
    lock(this.no, busy);
  }

  async go() {
    if (this.busy) return;
    if (this.step === "broken") await this.look();
    else if (this.step === "seen" && this.ids.every((id) => this.holds[id])) this.close(true);
    else await this.write();
  }

  async write() {
    const { app, p, ids } = this, { features } = app;
    this.step = "ask"; this.busy = true; this.update();
    let error = "";
    await features.saved();
    try { await app.panel.post("/api/profiles/apply", { id: p.id, plug: this.plug }); } catch (e) { error = e.key || "failed"; }
    await app.now();
    for (const id of ids) await features.fresh(id);        // what it holds now, and what still waits
    this.busy = false;
    if (!error) { this.close(true); return; }
    Object.assign(this, { wrong: error, step: BEFORE.includes(error) ? "wrong" : "broken" });
    this.update();
    this.yes.focus();
  }

  /* What there is on the keyboard: read again, and what waits stays. What its firmware never gives stays unknown. */
  async look() {
    const { app: { shelf, features, status }, ids } = this;
    let all = true;
    this.busy = true;
    this.plug = status.keyboard.plug;
    for (const id of ids) { this.now = id; this.update(); all = (!!await shelf.read(id) || !features.views.get(id).state.readable) && all; }
    await shelf.load();
    this.busy = false; this.now = "";
    if (all) this.step = "seen";
    this.update();
    this.yes.focus();
  }
}
