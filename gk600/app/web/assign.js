// SPDX-License-Identifier: MIT
/* assign.js - the form with everything that can be given to a key: a key or a shortcut, a media key, the mouse, a macro, nothing. It knows
   nothing of the layers: it is shown what the key does, and says what was chosen instead once the choice is whole. One that is not
   yet (a shortcut without a key, a macro without its slot) is only shown, and says so. */

import { CTRL, DEFAULT, TIMES, join, sign, split } from "/app/actions.js";
import { listen } from "/app/capture.js";
import { icon, list, make, note } from "/app/dom.js";

const KINDS = ["default", "key", "media", "mouse", "macro", "disabled"];       // disabled: whole by itself, so nobody goes through it on the way to another
const NONE = "";                                           // nothing chosen yet, in a list
const TWICE = 2;                                           // how many times a macro is played, until the user says it
const BOXES = [0, 1, 2, 3, 6, 4, 5, 7];                    // the ones that are held: on the left, Alt Gr, then on the right
const FAMILIES = ["letters", "digits", "symbols", "editing", "functions", "numpad"];
const within = (n, low, high) => n >= low && n <= high;

/* Where a key goes in the list of all of them: by what is printed on it, then by its usage. */
function family(usage, name) {
  if (/^[A-Z]$/.test(name)) return "letters";
  if (within(usage, 0x1e, 0x27)) return "digits";
  if (within(usage, 0x3a, 0x45) || within(usage, 0x68, 0x73)) return "functions";
  if (within(usage, 0x53, 0x63)) return "numpad";
  return within(usage, 0x28, 0x2c) || within(usage, 0x39, 0x52) || usage === 0x65 ? "editing" : "symbols";
}

/* The keys of a shortcut, drawn one by one. */
export const caps = (names) => make("span", { class: "caps" }, names.flatMap((name, i) => [i > 0 && make("span", {}, "+"), make("kbd", {}, name)]));

/* A button whose words change: say(button, text). */
export const tool = (what, pic, cls, click, props = {}) => make("button", Object.assign({ type: "button", class: "btn " + cls, "data-do": what, on: { click } }, props), icon(pic), make("span"));
export const say = (e, text) => { if (e.lastChild.textContent !== text) e.lastChild.textContent = text; };          // otherwise a screen reader says it again

export class Assign {
  /* id: what the names of its fields begin with. give(action): a whole choice. draw(): something else has changed in the form; whoever has it
     calls update() again. */
  constructor(ctx, id, { give, draw }) {
    Object.assign(this, { ctx, id, chosen: give, draw, key: null, now: DEFAULT, trying: null, ear: null, away: false, name: "" });
    this.words = ctx.words; this.macros = ctx.macros;
    this.parts = { key: this.drawShortcut(), media: this.drawMedia(), mouse: this.drawMouse(), macro: this.drawMacro() };
    this.kind = this.list("kind", "action.name", (kind) => this.choose(kind));
    this.about = note("info");
    this.el = make("div", { class: "stack" }, make("hr"), this.kind.box, this.about, Object.values(this.parts));
  }

  /* ---------------------------------------------------------------- drawn once */
  field(name, title, ...inside) { return make("div", { class: "field-of" }, make("h3", { id: `${this.id}-${name}`, t: title }), ...inside); }

  list(name, title, pick) {
    const l = list(pick, { "aria-labelledby": `${this.id}-${name}` });
    return Object.assign(l, { box: this.field(name, title, l.el) });
  }

  drawShortcut() {
    this.combination = make("span");
    this.hear = tool("hear", "pencil", "small", () => this.listen());
    this.heard = note("info", { "aria-live": "polite" });
    this.known = this.list("known", "key.known", (i) => { if (i === NONE) this.draw(); else this.give(join(this.words.lists.shortcuts[i])); });
    this.usage = this.list("usage", "key.byHand", (code) => this.press({ code: Number(code) }));
    this.boxes = BOXES.map((i) => {
      const mod = this.words.lists.mods[i], says = make("span"), input = make("input", { type: "checkbox", "data-mod": mod.bit, on: { change: () => this.press({ mods: split(this.shown).mods ^ mod.bit }) } });
      return { mod, input, says, el: make("label", {}, input, says) };
    });
    this.usage.box.append(make("div", { class: "chips", role: "group", "t-label": "key.held" }, this.boxes.map((b) => b.el)));
    return make("div", { class: "stack" }, this.field("combination", "key.combination", make("div", { class: "row slim" }, this.combination, this.hear), this.heard), this.known.box, this.usage.box);
  }

  drawMedia() {
    this.media = this.list("media", "key.media", (code) => this.give({ type: "media", code: Number(code) }));
    return this.media.box;
  }

  drawMouse() {
    this.mouse = this.list("mouse", "key.mouse", (v) => { const [type, field, value] = v.split(" "); this.give({ type, [field]: value }); });
    return this.mouse.box;
  }

  drawMacro() {
    const id = (name) => `${this.id}-${name}`;
    this.slot = this.list("slot", "macro.slot", (index) => this.play({ index: Number(index) }));
    this.edit = tool("macros", "macros", "", () => this.macros.edit(this.shown.index));
    this.slot.box.append(this.edit);
    this.mode = this.list("mode", "macro.mode", (mode) => this.play({ mode: Number(mode) }));
    this.count = make("input", { type: "number", class: "code", min: 1, max: 255, step: 1, "aria-labelledby": id("count"), "aria-describedby": id("wrong"), on: { change: () => this.repeat() } });
    this.wrong = note("warning", { t: "macro.wrong" });
    this.wrong.id = id("wrong");
    this.times = make("div", { class: "field-of" }, make("div", { class: "row slim" }, make("span", { id: id("count"), t: "macro.count" }), this.count), this.wrong);
    this.title = make("strong", {}, ""); this.why = make("p", {}, "");
    this.tells = make("div", { class: "alert", role: "status" }, icon("info"), make("div", {}, this.title, this.why));
    return make("div", { class: "stack" }, this.slot.box, this.mode.box, this.times, this.tells);
  }

  /* ---------------------------------------------------------------- what the user does */
  get shown() { return this.trying || this.now; }

  give(action) { this.trying = null; this.away = false; this.chosen(action); }
  attempt(action) { this.trying = action; this.away = false; this.draw(); }

  choose(kind) {
    if (kind === "default" || kind === "disabled") this.give({ type: kind });
    else if (kind === this.kindOf(this.now)) { this.trying = null; this.draw(); } else this.attempt({ type: kind });
  }

  press(more) {
    const shortcut = Object.assign(split(this.shown), more);
    if (shortcut.mods || shortcut.code) this.give(join(shortcut)); else this.attempt({ type: "key" });
  }

  /* The slot first. A macro that is played several times is played twice, until the user says how many. */
  play(more) {
    const { index, mode = 0, count } = Object.assign({}, this.shown, more);
    this.give({ type: "macro", index, mode, count: mode !== TIMES ? 1 : more.mode === undefined ? count : TWICE });
  }

  repeat() {
    const n = Number(this.count.value), right = Number.isInteger(n) && within(n, Number(this.count.min), Number(this.count.max));
    this.bad(!right);
    if (right) this.play({ count: n });
  }

  bad(on) { this.wrong.hidden = !on; this.count.setAttribute("aria-invalid", on); }

  /* The next key that is pressed, instead of what the button would do with it. */
  listen() {
    if (this.ear) { this.stop(); this.draw(); return; }
    this.away = false;
    this.ear = listen({ within: this.hear, heard: (shortcut) => { this.ear = null; this.give(join(shortcut)); }, ended: (why) => { this.ear = null; this.away = why === "away"; this.draw(); } });
    this.draw();
  }

  stop() { if (this.ear) this.ear(); this.ear = null; }

  /* ---------------------------------------------------------------- what is shown */
  kindOf(a) { return a.type === "wheel" ? "mouse" : a.type; }

  /* What this key does. Another key, or something else for this one: what was being chosen is forgotten. name: the key, in words. */
  update(key, action, name) {
    if (key !== this.key || sign(action) !== sign(this.now)) { this.stop(); this.trying = null; this.away = false; }
    Object.assign(this, { key, name, now: action || DEFAULT });
    this.show();
  }

  show() {
    const { ctx, shown: a, trying } = this, kind = this.kindOf(a);
    this.kind.fill(KINDS.concat(this.now.type === "raw" ? "raw" : []).map((v) => [v, ctx.t("action." + v)]), kind);
    const about = trying ? ctx.t("action.unfinished") : kind === "default" ? ctx.t("factory") : kind === "disabled" ? ctx.t("action.disabledWhy") : kind === "raw" ? ctx.t("action.rawWhy", { bytes: this.words.of(a).more }) : "";
    this.about.hidden = !about;
    say(this.about, about);
    for (const [name, part] of Object.entries(this.parts)) part.hidden = name !== kind;
    if (kind === "key") this.showShortcut(a);
    if (kind === "media") this.offer(this.media, this.named(this.words.lists.media, (m) => m.code), a.code);
    if (kind === "mouse") this.offer(this.mouse, [...this.named(this.words.lists.mouse, (m) => "mouse button " + m.id), ...this.named(this.words.lists.wheel, (w) => "wheel dir " + w.id)],
      a.button ? "mouse button " + a.button : a.dir && "wheel dir " + a.dir);
    if (kind === "macro") this.showMacro(a);
  }

  named(entries, value) { return entries.map((x) => [value(x), this.words.said(x)]); }

  /* undefined: nothing was chosen yet, and the list says so until something is. */
  offer(l, options, value) { l.fill((value === undefined ? [[NONE, this.ctx.t("action.choose")]] : []).concat(options), value === undefined ? NONE : value); }

  showShortcut(a) {
    const { ctx, words, ear } = this, { mods, code } = split(a), any = !!(mods || code), { shortcuts, usages } = words.lists;
    this.combination.replaceChildren(any ? caps(words.caps(a)) : make("span", { class: "help" }, ctx.t("key.none")));
    say(this.hear, ctx.t(ear ? "key.stop" : any ? "key.change" : "key.press"));
    this.hear.setAttribute("aria-pressed", !!ear);
    this.heard.toggleAttribute("data-on", !!ear);
    say(this.heard, ctx.t(ear ? "key.listening" : this.away ? "key.away" : "key.reserved"));
    const ready = shortcuts.findIndex((s) => s.mods === mods && s.code === code);
    this.known.fill([[NONE, ctx.t("action.choose")], ...this.named(shortcuts, (s) => shortcuts.indexOf(s))], ready < 0 ? NONE : ready);
    const groups = Object.fromEntries(FAMILIES.map((f) => [f, []]));
    for (const u of usages) if (u.code < CTRL || u.code === code) groups[family(u.code, words.printed(u))].push([u.code, words.printed(u)]);       // Ctrl, Shift... have their boxes
    groups.letters.sort(([, x], [, y]) => (x < y ? -1 : 1));
    this.usage.fill([[0, ctx.t("key.noKey")], ...FAMILIES.map((f) => [ctx.t("usage." + f), groups[f]])], code);
    for (const { mod, input, says } of this.boxes) { input.checked = !!(mods & mod.bit); says.textContent = words.printed(mod); }
  }

  showMacro({ index, mode = 0, count = TWICE }) {
    const { ctx, macros } = this, { slots, known, readable, view } = macros, slot = slots[index];
    const line = (s) => [s.index, [s.number, s.name || s.size && ctx.t("macro.size" + (s.size === 1 ? ".one" : ".many"), { n: s.size }), !s.empty && s.waits && ctx.t("macro.toSend")].filter(Boolean).join(" · "), s.empty];
    const group = (title, some) => (some.length ? [[ctx.t(title), some.map(line)]] : []);
    this.offer(this.slot, known ? [...group("macro.used", slots.filter((s) => !s.empty)), ...group("macro.free", slots.filter((s) => s.empty))] : slots.map(line), index);
    say(this.edit, ctx.t(known && slot && !slot.empty ? "macro.edit" : "macro.pick"));
    this.mode.box.hidden = !slot;
    this.offer(this.mode, this.named(this.words.lists.macro_modes, (m) => m.mode), mode);
    this.times.hidden = !slot || mode !== TIMES;
    // what the user is typing is left alone, and what is wrong until it is put right
    const about = [this.key, index, mode, count].join();
    if (about !== this.counted || this.count !== document.activeElement && this.wrong.hidden) { this.count.value = count; this.bad(false); }
    this.counted = about;
    const tell = !known && !readable ? "unreadable" : !known && view && view.busy ? "reading" : slot && slot.empty ? "empty" : slot && slot.waits ? "waits" : "";
    this.tells.hidden = !tell;
    this.tells.firstChild.replaceWith(icon(tell === "empty" ? "warning" : "info"));
    if (tell) { say(this.title, ctx.t("macro." + tell + ".title")); say(this.why, ctx.t("macro." + tell + ".text", { key: this.name, n: slot ? slot.number : "" })); }
  }
}
