// SPDX-License-Identifier: MIT
/* events.js - one macro, event after event, each one with the pause after it. They are recorded, or added by hand, moved, taken away; a
   simulation lights them one after the other, and does nothing else. This knows nothing of the slots: it is shown the rows of one of them
   (steps.js), and says what they are from now on, once for each gesture. */

import { record } from "/app/capture.js";
import { Menu, button, choice, icon, list, lock, make, newId, note, pictogram, say, tick, tool } from "/app/dom.js";
import { events, flat, keysOf, lasts, left, length, pause, press, presses, release, spaced } from "/app/steps.js";

const FIXED_MS = 20;                                       // between two events, unless the user wants his own rhythm
const SEEN_MS = 200;                                       // the simulation leaves the time to see each row, even when the keyboard does not
const NONE = "", KINDS = ["tap", "down", "up"];
const spread = (bytes) => bytes.replace(/..(?=.)/g, "$& ").toUpperCase();

export class Events {
  /* give(rows): a gesture is over; a promise, false when the user thought better of it. draw(): something else has changed here: whoever has
     this calls update() again. */
  constructor(ctx, { give, draw }) {
    Object.assign(this, { ctx, give, draw, key: null, rows: [], may: false, over: false, selected: null, editing: null, told: "", recording: false, ear: null, heard: [], play: null, steady: true, how: KINDS[0] });
    [this.shortest, this.longest] = ctx.words.lists.macro_delays;
    this.build();
  }

  /* ---------------------------------------------------------------- drawn once */
  build() {
    const form = newId("add");
    this.start = tool("record", "record", "", () => this.record());
    this.add = tool("add", "plus", "", () => { this.quiet(); this.form.hidden = !this.form.hidden; this.draw(); }, { "aria-controls": form });
    this.fixed = tick((on) => { this.steady = on; }, make("span", {}, ""));
    this.fixed.input.checked = true;
    this.which = list(() => this.draw(), { "aria-labelledby": form + "-which" });
    this.kind = choice(KINDS.map((id) => [id, make("span", { t: "event." + id })]), (id) => { this.how = id; }, { "t-label": "event.how" });
    this.insert = button("event.insert", () => this.put(), { pic: "plus", cls: "wide", attrs: { "data-do": "insert" } });
    this.form = make("div", { class: "stack adding", id: form, hidden: true }, make("div", { class: "field-of" }, make("h3", { id: form + "-which", t: "event.which" }), this.which.el), this.kind.el, this.insert);
    this.idle = make("div", { class: "stack" }, make("div", { class: "pair" }, this.start, this.add), this.fixed.el, this.form);

    this.count = make("span", { class: "measure" });
    this.stop = button("event.stop", () => this.halt(), { pic: "stop", cls: "main wide", attrs: { "data-do": "stop" } });
    this.busy = make("div", { class: "stack", hidden: true }, make("p", { class: "row slim" }, make("span", { class: "with-icon" }, make("i", { class: "dot" }), make("strong", { t: "event.recording" })), this.count), this.stop, note("keyboard", { t: "event.hint" }));

    this.where = note("info");
    this.none = note("info", { t: "event.none" });
    this.head = make("p", { class: "row slim" }, make("span", { class: "eyebrow", t: "event.list" }), make("span", { class: "help", t: "event.after" }));
    this.list = make("ol", { class: "events", "t-label": "event.list", on: { click: (e) => this.click(e), keydown: (e) => this.keydown(e) } });
    this.menu = new Menu();
    this.only = note("info", { t: "event.only" });
    this.rise = pictogram("rise", "rise", "event.rise", () => this.move(-1));
    this.sink = pictogram("sink", "sink", "event.sink", () => this.move(1));
    this.bin = pictogram("cut", "trash", "event.remove", () => this.remove());
    this.simulate = tool("simulate", "play", "small", () => this.simulating());
    this.tools = make("div", { class: "row toolbar" }, make("div", { class: "tools" }, this.rise, this.sink, this.bin), this.simulate);

    this.says = note("info", { "aria-live": "polite" });
    this.held = make("div", { class: "row slim holding" });
    const alert = (word, fix) => make("div", { class: "alert", role: "status" }, icon("warning"), make("div", {}, word, fix));
    this.stuck = alert(this.stays = make("p"), button("event.release", () => this.free(), { pic: "plus", cls: "small", attrs: { "data-do": "release" } }));
    this.early = alert(make("p", { t: "event.firstWhy" }), button("event.firstRemove", () => this.remove(0), { pic: "trash", cls: "small", attrs: { "data-do": "lead" } }));
    this.el = make("div", { class: "sequence" }, make("div", { class: "stack" }, this.idle, this.busy, this.where, this.says, this.early, this.stuck, this.none, this.head), this.list, this.only, this.held, this.tools, this.menu.el);
  }

  /* ---------------------------------------------------------------- what is recorded */
  /* Where what is new goes: after the row that is selected, or at the end. */
  get place() { return this.selected === null ? this.rows.length : this.selected + 1; }
  with(more) { return [...this.rows.slice(0, this.place), ...more, ...this.rows.slice(this.place)]; }

  /* The pauses are all the same, or the user's own; the one after the last key is not known. */
  get taken() {
    const { heard, steady, shortest, longest } = this, after = (i) => (!heard[i + 1] ? shortest : steady ? FIXED_MS : Math.min(longest, Math.max(shortest, Math.round(heard[i + 1].at - heard[i].at))));
    return heard.map(({ t, code }, i) => ({ event: { t, code }, pause: pause(after(i)) }));
  }

  /* What the macro would be if it stopped now; null when nothing is being recorded. */
  get live() { return this.recording ? this.with(this.taken) : null; }

  record() {
    if (!this.may || this.over || this.recording) return;
    this.quiet();
    Object.assign(this, { recording: true, heard: [], told: "" });
    this.draw();
    this.stop.focus();                                     // the keys are only heard as long as the focus is in here
    this.ear = record({ zone: this.el, heard: (all) => { this.heard = all; this.draw(); this.see(this.place + all.length - 1); }, ended: (why) => this.halt(why) });
  }

  /* It is over: all that was heard is one gesture. why: "lost", "full" (no room left); anything else is the user's own wish, and needs no word. */
  halt(why) {
    if (!this.recording) return;
    if (this.ear) this.ear();
    const { taken, place } = this, rows = this.with(taken), inside = this.el.contains(document.activeElement);
    Object.assign(this, { ear: null, recording: false, heard: [], told: ["lost", "full"].includes(why) ? "event." + why : "" });
    if (taken.length) { this.selected = place + taken.length - 1; this.give(rows); }
    this.draw();
    if (inside) this.start.focus();
  }

  /* ---------------------------------------------------------------- what the user does with the rows */
  /* One more gesture is coming: the simulation, the menu and the field of a pause are over. */
  quiet() {
    if (this.play) clearTimeout(this.play.timer);
    this.play = this.editing = null;
    this.told = "";
    this.menu.close();
  }

  /* The user is going somewhere else: the next time, he starts from the top again. */
  rest() { this.halt(); this.quiet(); this.selected = null; this.list.scrollTop = 0; }

  select(i, part) { this.quiet(); this.selected = i; this.draw(); if (part) this.focus(i, part); }
  focus(i, part) { const row = this.list.children[i], e = row && row.querySelector(`[data-part=${part}]`); if (e) e.focus(); }
  see(i) { const row = this.list.children[i]; if (row) row.scrollIntoView({ block: "nearest" }); }

  click(e) {
    const on = e.target.closest("[data-part]"), i = on ? this.at(on) : -1;
    if (i < 0) return;
    const { part } = on.dataset;
    if (part === "pick") this.select(i, part);
    if (part === "after") this.edit(i);
    if (part === "more") this.offer(i, on);
  }

  at(e) { return [...this.list.children].indexOf(e.closest("li")); }

  keydown(e) {
    const { part } = e.target.dataset, i = this.at(e.target), to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: this.rows.length - 1 }[e.key];
    if (!part || this.recording) return;                   // the field of a pause has its own keys
    if (e.key === "Delete") { e.preventDefault(); this.remove(i); return; }
    if (to === undefined) return;
    e.preventDefault();
    if (this.rows[to]) this.select(to, part);
  }

  offer(i, from) {
    const row = this.rows[i], t = (word) => this.ctx.t(word);
    if (this.selected !== i || this.play || this.editing !== null) this.select(i);
    this.menu.open(from.isConnected ? from : this.list.children[i].querySelector("[data-part=more]"), [
      { text: t("event.change"), pic: "clock", run: () => this.edit(i), off: !this.may || !row.pause || row.pause.t !== "delay" },
      { text: t("event.rise"), pic: "rise", run: () => this.move(-1, "more"), off: !this.can(-1) },
      { text: t("event.sink"), pic: "sink", run: () => this.move(1, "more"), off: !this.can(1) },
      { text: t("event.remove"), pic: "trash", run: () => this.remove(i, "more"), off: !this.may },
    ]);
  }

  /* A pause at the very beginning stays there: it belongs to no event. */
  can(by) { const { rows, selected: i } = this; return this.may && i !== null && !!rows[i] && !!rows[i].event && !!rows[i + by] && !!rows[i + by].event; }

  move(by, part) {
    if (!this.can(by)) return;
    const rows = [...this.rows], i = this.selected, to = i + by;
    [rows[i], rows[to]] = [rows[to], rows[i]];
    this.quiet();
    this.selected = to;
    this.give(rows);
    this.draw();
    this.see(to);
    if (part) this.focus(to, part);
  }

  /* An event that this panel does not know goes only if the user says so: it could not be made again here. */
  async remove(i = this.selected, part = "pick") {
    const { key, may } = this, row = this.rows[i], from = document.activeElement, inside = this.list.contains(from), sig = JSON.stringify(row);
    if (!row || !may) return;
    this.quiet();
    if (row.event && row.event.t === "raw" && !await this.ctx.ask({ title: "event.rawTitle", text: "event.rawText", yes: "event.remove", body: [spread(row.event.bytes)] })) return;
    if (this.key !== key || JSON.stringify(this.rows[i]) !== sig) return;                      // it changed meanwhile
    const rows = this.rows.filter((_, n) => n !== i);
    if (!await this.give(rows)) return;
    this.selected = rows.length ? Math.min(i, rows.length - 1) : null;
    this.draw();
    if (!rows.length) this.start.focus(); else if (inside || !from.offsetParent) this.focus(this.selected, part);
  }

  /* The keys that are still down at the end are released there. */
  free() {
    const { rows, may, shortest } = this, more = release(left(rows));
    if (!may || !more.length) return;
    this.quiet();
    this.selected = rows.length + more.length - 1;
    this.give([...rows, ...spaced(more, this.steady ? FIXED_MS : shortest, shortest)]);
    this.draw();
    this.focus(this.selected, "pick");
  }

  /* ---------------------------------------------------------------- the pause after an event */
  edit(i) {
    const row = this.rows[i];
    if (!this.may || !row || !row.pause || row.pause.t !== "delay") return;
    this.quiet();
    Object.assign(this, { selected: i, editing: i });
    this.draw();
    const field = this.list.children[i].querySelector("input");
    field.focus();
    field.select();
  }

  /* gone: the user went away from the field without a key. What is not a pause stays there until it is one, or until Escape. */
  typed(field, gone) {
    const { editing: i, rows, shortest, longest } = this, ms = Number(field.value), right = field.value.trim() !== "" && Number.isInteger(ms) && ms >= shortest && ms <= longest;
    if (i === null || !field.isConnected) return;
    field.setAttribute("aria-invalid", !right);
    field.closest("li").querySelector(".hint").hidden = right;
    if (!right) return;
    this.editing = null;
    if (ms !== rows[i].pause.ms) this.give(rows.map((r, n) => (n === i ? { event: r.event, pause: pause(ms) } : r)));
    this.draw();
    if (!gone) this.focus(i, "after");
  }

  field(e) {
    if (e.key === "Enter") { e.preventDefault(); this.typed(e.target); }
    if (e.key !== "Escape") return;
    e.stopPropagation();
    const { editing } = this;
    this.editing = null;
    this.draw();
    this.focus(editing, "after");
  }

  /* ---------------------------------------------------------------- added by hand */
  /* What the list holds: the ready-made shortcuts, whole; what is held down; every other key; the buttons of the mouse. */
  get offered() {
    const { ctx, words = ctx.words } = this, { shortcuts, usages, mods, mouse, macro_buttons } = words.lists, [first] = keysOf({ mods: 1 });
    return [[NONE, ctx.t("action.choose")], [ctx.t("key.known"), shortcuts.map((s, i) => ["ready " + i, words.said(s)])],
      [ctx.t("key.held"), mods.map((_, i) => first + i).map((code) => ["key " + code, words.printed(usages.find((u) => u.code === code))])],
      ...words.families().map(([name, all]) => [name, all.map(([code, text]) => ["key " + code, text])]),
      [ctx.t("action.mouse"), macro_buttons.map((id) => ["button " + id, words.said(mouse.find((m) => m.id === id))])]];
  }

  put() {
    const [type, which] = this.which.select.value.split(" "), { shortcuts } = this.ctx.words.lists, { place, shortest } = this;
    if (!this.may || !which) return;
    const keys = type === "ready" ? keysOf(shortcuts[which]) : [type === "key" ? Number(which) : which], more = spaced(press(keys, type === "ready" ? "tap" : this.how), this.steady ? FIXED_MS : shortest, shortest), rows = this.with(more);
    this.quiet();
    this.selected = place + more.length - 1;
    this.give(rows);
    this.draw();
    this.see(this.selected);
    this.ctx.say(more.map(({ event }) => this.named(event).join(" ")).join(", "));
  }

  /* ---------------------------------------------------------------- the simulation: nothing is pressed, nothing is sent */
  simulating() {
    const again = !this.play;
    this.quiet();
    if (again) { this.play = { at: -1 }; this.next(); } else this.draw();
  }

  next() {
    const { play, rows } = this, row = rows[++play.at];
    if (row) play.timer = setTimeout(() => this.next(), Math.max(SEEN_MS, row.pause ? length(row.pause) : 0));
    else Object.assign(this, { play: null, told: "event.simulated" });
    this.draw();
    this.see(play.at);
  }

  /* ---------------------------------------------------------------- what is shown */
  /* An event: [the key, or what it is in bytes; what happens to it]. null: a pause at the beginning. */
  named(event) {
    const { t, words } = this.ctx;
    if (!event) return ["", t("event.first")];
    if (event.t === "raw") return [spread(event.bytes), t("event.raw")];
    return [event.button ? words.said(words.lists.mouse.find((m) => m.id === event.button)) : words.usage(event.code), t(presses(event) ? "event.down" : "event.up")];
  }

  number(i) { return i + (this.rows[0] && !this.rows[0].event ? 0 : 1); }                      // of an event: a pause at the beginning is none
  ms(n) { return this.ctx.t("event.ms", { n: this.ctx.words.number(n) }); }

  /* key: which macro these rows are the ones of. Another one: whatever was being done to the last one is over. may: they can be changed; over: there
     is no room for more. */
  update(key, rows, { may, over }) {
    if (key !== this.key) { this.quiet(); Object.assign(this, { key, selected: null }); this.form.hidden = true; }
    Object.assign(this, { rows, may, over });
    if (this.selected !== null && this.selected >= rows.length) this.selected = null;
    if (this.editing !== null && (!may || !rows[this.editing])) this.editing = null;
    if (this.play && !rows[this.play.at]) this.quiet();
    this.show();
  }

  show() {
    const { ctx, recording, may, over, play, selected, told } = this, rows = this.live || this.rows, n = events(flat(rows)), down = left(rows), early = !!rows.length && !rows[0].event, middle = selected !== null && selected < this.rows.length - 1;
    this.idle.hidden = recording; this.busy.hidden = this.only.hidden = !recording;
    say(this.start, ctx.t("event.record")); say(this.add, ctx.t("event.add")); say(this.fixed.el, ctx.t("event.fixed", { n: FIXED_MS }));
    lock(this.start, !may || over); lock(this.add, !may);
    this.add.setAttribute("aria-expanded", !this.form.hidden);
    const now = events(flat(this.taken));
    this.count.textContent = ctx.t(now === 1 ? "macro.size.one" : "macro.size.many", { n: now });
    if (!this.form.hidden) {
      const { value } = this.which.select, ready = value.startsWith("ready");
      this.which.fill(this.offered, value);
      this.kind.show(this.how);
      this.kind.el.hidden = ready;
      lock(this.insert, !may || !value);
    }
    this.where.hidden = !middle || this.form.hidden && !recording;
    if (middle) say(this.where, ctx.t("event.where", { n: this.number(selected) }));
    this.says.hidden = !told;
    if (told) say(this.says, ctx.t(told, { ms: this.ms(lasts(rows)) }));
    this.says.firstChild.replaceWith(icon(told === "event.simulated" ? "check" : "info"));
    this.none.hidden = !!rows.length || recording;
    this.head.hidden = this.list.hidden = !rows.length;
    this.paint(rows);
    this.tools.hidden = recording || !rows.length;
    lock(this.rise, !this.can(-1)); lock(this.sink, !this.can(1)); lock(this.bin, !may || selected === null);
    say(this.simulate, ctx.t(play ? "event.simulateStop" : "event.simulate"));
    this.simulate.firstChild.replaceWith(icon(play ? "stop" : "play"));
    lock(this.simulate, !play && (!n || over || early));
    this.held.hidden = !play;
    if (play) this.holding(left(rows.slice(0, play.at + 1)));
    this.early.hidden = !early || recording;
    this.stuck.hidden = !down.length || recording || !!play || early;                         // one thing at a time
    if (down.length) this.stays.textContent = ctx.t(down.length === 1 ? "event.left.one" : "event.left.many", { keys: down.map((key) => this.cap(key)).join(", ") });
    for (const alert of [this.early, this.stuck]) lock(alert.querySelector(".btn"), !may);
  }

  cap(key) { return this.named(typeof key === "string" ? { t: "mdown", button: key } : { t: "down", code: key })[0]; }

  holding(keys) { this.held.replaceChildren(make("span", { class: "help" }, this.ctx.t("event.holding")), make("span", { class: "caps" }, keys.length ? keys.map((key) => make("kbd", {}, this.cap(key))) : "–")); }

  /* Only the rows that are not what they were are drawn again: there may be hundreds of them, and the focus is in one of them. */
  paint(rows) {
    const { list, selected, editing, play, recording, may, ctx: { words: { app } } } = this, was = document.activeElement, i = list.contains(was) ? this.at(was) : -1, { part } = was.dataset || {}, stop = selected ?? 0;
    const fresh = recording && this.heard.length ? this.place + this.heard.length - 1 : -1;     // its pause is not over
    rows.forEach((row, n) => {
      const how = { on: n === selected && !recording, now: !!play && n === play.at, field: n === editing, stop: n === stop, free: may && !recording, open: n === fresh }, sig = JSON.stringify([row, how, app.lang, app.layout, n]), old = list.children[n];
      if (old && old.sig === sig) return;
      const e = Object.assign(this.row(row, n, how), { sig });
      if (old) old.replaceWith(e); else list.append(e);
    });
    while (list.children.length > rows.length) list.lastChild.remove();
    if (part && !was.isConnected) this.focus(Math.min(i, rows.length - 1), part);
  }

  row({ event, pause: after }, n, { on, now, field, stop, free, open }) {
    const { ctx, ctx: { words } } = this, [cap, says] = this.named(event), ms = after && after.t === "delay" ? this.ms(after.ms) : after ? spread(after.bytes) : "…", tab = stop ? 0 : -1, own = { type: "button", tabindex: tab }, nth = this.number(n), raw = !!event && event.t === "raw";
    const input = field && make("input", { type: "number", class: "code", min: this.shortest, max: this.longest, step: 1, value: after.ms, "aria-label": ctx.t("event.delay", { n: nth }), on: { keydown: (e) => this.field(e), blur: (e) => this.typed(e.target, true) } });
    return make("li", { class: "event", "data-on": on, "data-now": now },
      make("button", { ...own, class: "pick", "data-part": "pick", "aria-pressed": on, "aria-disabled": !free }, event ? make("kbd", {}, cap) : icon("clock"), make("span", { class: raw ? "help" : null }, says)),
      field ? input : make("button", { ...own, class: "measure", "data-part": "after", "aria-label": `${ctx.t("event.delay", { n: nth })} : ${ms}`, "aria-disabled": !free || !after || after.t !== "delay" }, open ? "…" : ms),
      make("button", { ...own, class: "icon-button", "data-part": "more", "aria-haspopup": "menu", "aria-expanded": false, "aria-label": ctx.t("event.actions", { n: nth }), "aria-disabled": !free }, icon("more")),
      field && make("p", { class: "hint", hidden: true, role: "alert" }, icon("warning"), make("span", {}, ctx.t("event.delayPrompt", { low: this.shortest, high: words.number(this.longest) }))));
  }
}
