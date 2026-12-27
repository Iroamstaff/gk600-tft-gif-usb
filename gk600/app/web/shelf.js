// SPDX-License-Identifier: MIT
/* shelf.js - the profiles of this PC, for everybody in the page: the list as the panel gives it, how they are called, which one the keyboard has,
   and what can be done with them. A profile is a file of the panel (gk600/app/profiles.py): the page keeps nothing of it. The place where they
   are is in profiles.js; the windows that ask before something is done, in packing.js. */

import { Menu, save } from "/app/dom.js";
import { Apply, Import, Keep, Open, beside, inside, ours, unpack } from "/app/packing.js";
import { several } from "/app/pending.js";

const SOON_MS = 300, WAIT_MS = 50;
const MENU = 8;                                            // how many of them the editor offers, the newest first
const LARGEST = 1 << 20;                                   // a file, in bytes: the panel takes no more
const PLACE = { fr: "fr-FR", en: "en-GB" };
export const KEEP = { "data-do": "keep", "aria-keyshortcuts": "Control+S", title: "Ctrl + S" };             // the buttons that do what Ctrl + S does (shell.js)

/* The same text for two things that are the same, whatever the order they were written in. */
const text = (x) => JSON.stringify(x, (_, v) => (v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v));

const gone = ({ key = "internal" }) => (key === "bad_request" ? "profile.gone" : "e_" + key);                  // what went wrong with one of them

export class Shelf {
  /* list: null as long as nobody knows. lost: why it could not be read again. told: what the last action came to, see tell(). busy: the
     profile something is being done with, or "all": the keyboard is being read. opening: it is being read for that profile. */
  constructor(app) {
    Object.assign(this, { app, list: null, blocks: [], lost: "", told: null, busy: "", opening: false, box: null, menu: new Menu(), stale: false, asking: null, sign: "" });
    document.body.append(this.menu.el);
  }

  /* ---------------------------------------------------------------- what the panel says of them */
  /* The list once more: a promise, over once it is as new as the question. */
  load() {
    this.stale = true;
    if (!this.asking) this.asking = this.ask();
    return this.asking;
  }

  async ask() {
    while (this.stale) {
      this.stale = false;
      try {
        const { profiles, blocks } = await this.app.panel.get("/api/profiles");
        Object.assign(this, { list: profiles, blocks, lost: "" });
      } catch (e) { this.lost = e.key || "failed"; }        // the last one that is known stays
    }
    this.asking = null;
    this.app.paint();
  }

  /* From the page, each time something may have changed: which profiles the keyboard has is asked again once it holds something else. */
  follow() {
    const { app } = this, { status, features, path, shown } = app;
    if (this.box) this.box.update();
    if (shown || !["editor", "profiles"].includes(path[0])) return;
    const sign = JSON.stringify([status.keyboard && status.keyboard.plug, features.list.filter((def) => def.kind === "block").map((def) => status.features[def.id].rev)]);
    if (sign === this.sign) return;
    this.sign = sign;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.load(), this.list ? SOON_MS : 0);
  }

  /* The keyboard is being written: the page must not go now. */
  get writing() { return !!this.box && this.box.busy; }

  get(id) { return (this.list || []).find((p) => p.id === id) || null; }
  /* Its address: where it is open. Its id is the name of a file, whatever is in it. */
  place(p) { return ["profiles", encodeURIComponent(p.id)]; }
  get mine() { return (this.list || []).filter((p) => !p.backup); }
  get backups() { return (this.list || []).filter((p) => p.backup); }

  /* The one the keyboard has: each of its blocks was read there, and is the same. The most complete one, then the newest. null: none, or
     nobody knows. */
  get current() { return this.mine.filter((p) => p.parts.length && p.parts.every((id) => p.holds[id])).sort((a, b) => b.parts.length - a.parts.length)[0] || null; }

  /* ---------------------------------------------------------------- words */
  /* A day, the way people say it: month "short", "long" or "2-digit". The year only when it is another one, or in figures. */
  day(date, month) {
    const figures = month === "2-digit", year = figures || date.getFullYear() !== new Date().getFullYear();
    return isNaN(date) ? "" : date.toLocaleDateString(PLACE[this.app.lang], { day: figures ? month : "numeric", month, ...(year ? { year: "numeric" } : {}) });
  }

  /* When it was kept: "2026-12-24 18:36", on the clock of this PC. */
  date(saved) { return new Date(saved.replace(" ", "T")); }
  hour(saved) { return isNaN(this.date(saved)) ? "" : saved.slice(11, 16); }
  when(saved) { return [this.day(this.date(saved), "short"), this.hour(saved)].filter(Boolean).join(" · "); }
  full(saved) { return [this.day(this.date(saved), "2-digit"), this.hour(saved)].filter(Boolean).join(" "); }

  /* The panel names its backups itself, in English. */
  name(p) { const day = p.backup && this.day(this.date(p.saved), "long"); return day ? this.app.t("profile.backup", { day }) : p.name; }

  /* Blocks, in a sentence: "macros, touches et couche Fn". */
  some(ids) { return new Intl.ListFormat(PLACE[this.app.lang]).format(ids.map((id) => this.app.t("block." + id + ".in"))); }
  sentence(ids) { const text = this.some(ids); return text.charAt(0).toUpperCase() + text.slice(1); }
  /* What waits in them: "Touches · 3, Couleurs par touche · 4". */
  waiting(ids) { return ids.map((id) => [this.app.t("block." + id), this.app.status.features[id].changes].filter((x) => x != null).join(" · ")).join(", "); }

  /* word: what the last action came to, where they are; "": nothing any more. */
  tell(word = "", params = {}, pic = "warning") { this.told = word ? { word, params, pic } : null; if (word) this.app.say(this.app.t(word, params)); this.app.paint(); }

  /* ---------------------------------------------------------------- the keyboard */
  /* A block, once more from the keyboard; what waits stays. Where it stands then, or null: it could not be read. */
  async read(id) {
    const { features } = this.app, v = features.views.get(id);
    while (v && v.busy) await new Promise((again) => setTimeout(again, WAIT_MS));
    return v && v.state && !this.app.why() && await features.read(v, true, true) && !v.state.unread ? v.state : null;
  }

  /* Blocks that have to be known now: what waits in them, that another window may have changed, and what the keyboard has there, that is only read
     when nobody did it yet. */
  async need(ids) {
    const { features } = this.app;
    this.opening = true; this.app.paint();
    for (const id of ids) {
      await features.fresh(id);
      const { state } = features.views.get(id);
      if (state.unread && state.readable) await this.read(id);
    }
    this.opening = false; this.app.paint();
  }

  /* All of them: the ones nobody had read since the keyboard was plugged in go in its automatic backup. */
  async readAll() {
    if (this.busy) return;
    const lost = [];
    this.busy = "all"; this.tell();
    for (const id of this.blocks) if (!await this.read(id)) lost.push(id);
    await this.load();
    this.busy = "";
    if (lost.length) this.tell("profile.readSome", { blocks: this.some(lost) }); else this.tell("profile.readAll", {}, "check");
  }

  /* ---------------------------------------------------------------- what can be done with them */
  /* A window, one at a time: a promise of its answer. */
  async show(box) {
    this.box = box;
    box.show();
    const answer = await box.closed;
    this.box = null;
    return answer;
  }

  /* One thing at a time with one of them; what goes wrong is said where they are. */
  async with(p, work) {
    if (this.busy || this.box) return;
    this.busy = p.id; this.tell();
    try {
      const [{ profile }] = await Promise.all([this.app.panel.post("/api/profiles/get", { id: p.id }), this.app.now()]);
      await work(profile);
    } catch (e) {
      if (!e.key) console.error("profile", e);
      this.tell(gone(e));
      this.load();
    }
    this.busy = "";
    this.app.paint();
  }

  /* It is a file of this PC now: said, and shown where they are. */
  async kept(answer) {
    if (!answer) return;
    const { app } = this, { id, name, n } = answer;
    await this.load();
    app.confirm({ word: "strip.saved", parts: [name, app.t(...several("profile.blocks", n))] });
    if (app.path[0] === "profiles" && !app.shown) app.go(this.place({ id })); else app.paint();
  }

  /* What the keyboard has, and what waits: Ctrl + S too. */
  async keep() {
    if (this.box || document.querySelector("dialog[open]")) return;
    this.tell();
    if (!this.list) await this.load();
    if (this.list && !this.box) await this.kept(await this.show(new Keep(this.app)));
  }

  async bring(file) {
    let p = null;
    this.tell();
    try { p = file.size <= LARGEST ? JSON.parse(await file.text()) : null; } catch (e) { /* not a profile */ }
    if (!ours(p) || !inside(p, this.blocks).length) this.tell("import.bad");
    else if (!this.box) await this.kept(await this.show(new Import(this.app, p, file.name)));
  }

  /* Everything that is in it, in a file of the user's. */
  give(p) {
    return this.with(p, (profile) => {
      const name = profile.backup ? `gk600-backup-${profile.saved || ""}` : `gk600-${profile.name || "profile"}`;
      save(new Blob([JSON.stringify(profile, null, 1)], { type: "application/json" }), name.replace(/[^\w.-]+/g, "_") + ".json");
    });
  }

  async remove(p) {
    const { app } = this;
    if (this.busy || !await app.ask({ title: "profile.deleteTitle", yes: "profile.delete", body: [app.t("profile.deleteText", { name: this.name(p), date: this.full(p.saved) }), app.t("profile.deleteScope")] })) return false;
    this.tell();
    try { await app.panel.post("/api/profiles/delete", { id: p.id }); } catch (e) { this.tell(gone(e)); }
    await this.load();
    return !this.get(p.id);
  }

  /* Its blocks become changes that wait: each one is looked at in its own place, then sent on its own. Nothing goes to the keyboard. It is
     read first where nobody did: only then can anybody say what changes. */
  open(p) {
    return this.with(p, async (profile) => {
      const { app } = this, { features } = app, given = unpack(profile, this.blocks);
      await this.need(inside(profile, this.blocks));
      const same = (id, { data } = features.views.get(id).state) => text({ ...data, ...given[id] }) === text(data);
      // the colours and their mode are one change. Where the keyboard has these colours already, the mode is all that can be left of it
      if (given.colours && !given.lighting && profile.lighting && !app.waits("colours") && same("colours")) {
        given.lighting = { ...profile.lighting, brightness: given.colours.brightness };
        delete given.colours;
      }
      const ids = this.blocks.filter((id) => given[id]);
      const hits = ids.filter((id) => app.waits(id) && !same(id)), chosen = hits.length ? await this.show(new Open(app, p, ids, hits)) : ids;
      if (!chosen) return;
      const wrong = [];
      for (const id of chosen) if (!await this.propose(id, given[id])) wrong.push(id);
      const [first] = chosen.filter((id) => app.waits(id)).sort((a, b) => app.rank(a) - app.rank(b));
      if (wrong.length) this.tell("open.wrong", { blocks: this.some(wrong) });
      else if (first) { app.go(app.spot(first)); app.say(app.t("open.done")); }
      else this.tell("open.same", {}, "check");
    });
  }

  /* One block: what the profile says of it, the rest as it is. Where the user has a way back from each gesture, this is one of them.
     false: the panel does not take it. */
  async propose(id, said) {
    const { features, places } = this.app, v = features.views.get(id), group = places.editor.groups[v.def.group], data = { ...v.state.data, ...said };
    // where nobody knows what the keyboard holds, there is nothing to go back to
    const made = id === "macros" ? places.macros.change(data) : group && group.sure(id) ? group.change(id, data) : !!features.draft(v, data);
    await features.saved();
    if (!made || v.ok !== false) return true;
    await features.fresh(id);
    return false;
  }

  /* To the keyboard, once the user agreed to what is in it. A macro goes with the keys that play it: when only some of them are in the
     profile, what the keyboard has of the others is looked at first. */
  apply(p) {
    return this.with(p, async (profile) => {
      const { app } = this;
      await this.need(beside(app, profile));
      const done = await this.show(new Apply(app, p, profile));
      await this.load();
      if (done) app.confirm({ word: "strip.applied", parts: [this.name(p), app.t(...several("profile.blocks", p.parts.length))] });
    });
  }

  /* From the editor: the ones of this PC. Each one opens where they are, and nothing is applied. */
  async choose(button) {
    const { app } = this;
    if (!this.list) await this.load();
    const now = this.current, all = { text: app.t("profile.all"), pic: "list", run: () => app.go(["profiles"]) };
    if (!this.mine.length) all.run();
    else this.menu.open(button, this.mine.slice(0, MENU).map((p) => ({ text: p.name, pic: p === now ? "check" : "layers", run: () => app.go(this.place(p)) })).concat(all));
  }
}
