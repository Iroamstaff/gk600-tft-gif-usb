// SPDX-License-Identifier: MIT
/* The macros: 100 slots, that the keys call by their number; how much room they take; and beside the list the one that is open, event after
   event (events.js). Taking one away leaves a hole, and no other one moves.

   The keyboard has room for 48 packets. It takes a 49th, over the Fn layer: nothing is sent then, nor given to a key. Nor does it look whether
   there is a macro in the slot that a key plays: before one goes, the keys that still play it are named, in the keyboard as in what waits. */

import { dot, icon, lock, make, note, pictogram, say, tool } from "/app/dom.js";
import { Events } from "/app/events.js";
import { sure } from "/app/modes.js";
import { events, flat, left, rows } from "/app/steps.js";

const FEW = 2;                                             // the keys that a line of the list can name
const LETTERS = 40;                                        // in a name, at most

let ctx, state = null, line = null, last = [], asking = false;                              // last: the table that was shown last, whole
const $ = {}, names = new Map();                           // the names of the macros without any event yet: they are not macros, only this page knows them

/* ---------------------------------------------------------------- the table */
const may = () => !!state && sure(state);                  // never one that nobody read: sent, it would take the place of the whole table
const table = () => (may() ? state.data.macros : []);
/* What a gesture starts from. The keyboard may have left while the user was recording: what he pressed goes in the table that was there. */
const whole = () => (may() ? state.data.macros : last);
const holds = (m) => !!m && m.steps.length > 0;
const number = (slot) => String(slot + 1).padStart(2, "0");
const slots = () => ctx.words.lists.macro_slots;
const nameOf = (slot) => (holds(whole()[slot]) ? ctx.macros.named(whole()[slot], slot) : names.get(slot) || "");
const called = (slot) => ctx.t("name", { slot: number(slot) }) + (nameOf(slot) ? ` · ${nameOf(slot)}` : "");
const steps = (m) => JSON.stringify(m ? m.steps : []);
/* The slots that are not as the keyboard holds them. */
const changes = ({ data, held }) => Array.from({ length: Math.max(data.macros.length, held ? held.macros.length : 0) }, (_, i) => i).filter((i) => (held ? steps(data.macros[i]) !== steps(held.macros[i]) : holds(data.macros[i])));

/* The same table with another macro in this slot; null: none, and the holes stay where they are. */
function other(slot, macro) {
  const all = [...whole()];
  while (all.length < slot) all.push(null);
  all[slot] = macro;
  while (all.length && !all[all.length - 1]) all.pop();
  return all;
}

const put = (slot, macro) => ctx.change({ macros: other(slot, macro) });
const macro = (slot, list) => ({ name: nameOf(slot) || ctx.macros.unnamed(slot), steps: list });

/* ---------------------------------------------------------------- what the user does */
/* What the open one is from now on. Without a step left it is no macro any more: the question is the same as when it is taken away. */
function give(all) {
  if (!all.length) return remove();
  put(ctx.slot(), macro(ctx.slot(), flat(all)));
  return true;
}

function rename() {
  const slot = ctx.slot(), name = Array.from($.name.value.trim().replace(/\s+/g, " ")).slice(0, LETTERS).join("").trim(), now = table()[slot];
  if (holds(now)) put(slot, { ...now, name: name || ctx.macros.unnamed(slot) }); else names.set(slot, name);
  draw();
}

/* The first slot without a macro, and that no key plays: a key would play the new one without anybody having said so. */
function free() {
  const { of } = ctx.macros.users, all = table();
  return Array.from({ length: slots() }, (_, i) => i).find((i) => !holds(all[i]) && !of.has(i)) ?? -1;
}

function create() {
  const slot = free();
  if (slot < 0) return;
  ctx.open(slot, true);
  if ($.name.offsetParent) $.name.focus();
}

/* Who plays it is looked at first, in both layers, and in the keyboard as in what waits. true: it is gone. */
async function remove() {
  const slot = ctx.slot(), was = steps(table()[slot]);
  if (asking) return false;
  asking = true;
  try { return await agreed(slot) && ctx.slot() === slot && steps(table()[slot]) === was && drop(slot); } finally { asking = false; }        // or it is another one now
}

function drop(slot) {
  names.set(slot, nameOf(slot));
  put(slot, null);
  ctx.say(ctx.t("removed", { slot: number(slot) }));
  return true;
}

/* Nothing is asked when no key plays it, for sure. */
async function agreed(slot) {
  await ctx.macros.keysRead();
  const { of, unsure } = ctx.macros.users, keys = of.get(slot) || [], body = [called(slot)];
  if (keys.length) body.push(ctx.t("remove.keys", { keys: keys.map(where).join(", ") }));
  for (const layer of unsure) body.push(ctx.t("remove.unsure", { layer: ctx.layer(layer) }));
  if (body.length === 1) return true;
  const to = keys.find((k) => k.now) || keys[0];
  return ctx.ask({ title: "macro.deleteTitle", yes: "macro.anyway", body: body.concat(ctx.t("remove.risk", { slot: number(slot) })), other: to && { word: "macro.key", leaves: true, run: () => ctx.key(to) } });
}

/* A key, and where it plays the macro when it is not everywhere. */
const where = ({ name, held, now }) => (held && now ? name : ctx.t(held ? "where.held" : "where.now", { key: name }));

/* ---------------------------------------------------------------- drawn once */
const gauge = (id) => {
  const value = make("span", { class: "measure" }), part = make("i"), title = make("strong", { w: "gauge." + id });
  return { value, part, title, el: make("div", { class: "gauge", role: "meter", "aria-valuemin": 0 }, make("div", { class: "row slim" }, title, value), make("span", { class: "part" }, part)) };
};

export function mount(el, context) {
  ctx = context;
  line = new Events(ctx, { give, draw });

  $.new = tool("new", "plus", "", create);
  ctx.tools.append($.new);
  $.gauges = { macros: gauge("macros"), bytes: gauge("bytes"), packets: gauge("packets") };
  $.used = make("span");
  $.reread = tool("reread", "refresh", "small", () => ctx.reread());
  $.list = make("div", { class: "card lines slots" });
  ctx.scene.append(make("section", { class: "card gauges" }, Object.values($.gauges).map((g) => g.el)),
    make("header", { class: "row" }, make("div", { class: "with-icon" }, make("h2", { w: "list" }), make("span", { class: "chip" }, $.used)), $.reread), $.list);
  $.limit = make("div", { class: "alert", role: "alert" }, icon("warning"), make("div", {}, $.over = make("strong"), $.protect = make("p")));
  ctx.low.prepend($.limit);

  $.title = make("h2");
  $.bin = pictogram("delete", "trash", "macro.delete", () => { line.rest(); remove(); });
  $.name = make("input", { type: "text", maxlength: LETTERS, autocomplete: "off", spellcheck: "false", on: { change: rename, keydown: (e) => { if (e.key === "Enter") $.name.blur(); } } });
  $.named = make("label", { class: "named" }, icon("pencil"), $.name);
  $.keys = note("keyboard");
  $.pick = note("info");
  $.open = make("div", { class: "stack" }, $.named, $.keys);
  el.append(make("header", { class: "row" }, $.title, $.bin), $.pick, $.open, line.el);

  $.why = note("info", { id: "macros-why" });
  $.drop = tool("drop", "close", "wide quiet", () => ctx.back(state.held));
  $.send = tool("send", "send", "main", () => ctx.send(true), { "aria-describedby": "macros-why" });
  ctx.foot.append($.why, $.drop, $.send);
}

/* ---------------------------------------------------------------- what is shown */
export function update(s) {
  const gone = state && line.recording && (s.here !== state.here || s.plug !== state.plug);
  state = s;
  draw();
  if (gone) queueMicrotask(() => line.halt("lost"));       // the keyboard has just been unplugged, or another one came
}

function draw() {
  if (!state || !ctx.shown()) return;
  const on = may(), slot = ctx.slot(), all = table(), { live } = line, now = on && live ? other(slot, macro(slot, flat(live))) : all;
  if (on) last = all;
  const size = on ? ctx.macros.scale.of(now) : null, beyond = now.length > slots(), over = !!size && size.over > 0, users = ctx.macros.users;
  if (live && over) queueMicrotask(() => line.halt("full"));
  meters(now, size);
  list(on, now, users);
  open(on, slot, users);
  if (on && slot !== null) line.update(slot, rows((all[slot] || {}).steps), { may: on, over });
  $.limit.hidden = !over && !beyond;
  if (over || beyond) { $.over.textContent = beyond ? ctx.t("beyond", { n: slots() }) : ctx.t("over", { n: ctx.words.number(size.over) }); $.protect.textContent = ctx.t(beyond ? "beyondWhy" : "protect"); }
  foot(on, size, over, beyond, users);
  ctx.drawn();
}

/* The three of them, whatever the list shows; what goes over is said by its number, the bar stops at its end. */
function meters(now, size) {
  const used = now.filter(holds).length, n = (x) => ctx.words.number(x);
  const all = { macros: size && [used, slots()], bytes: size && [size.used, size.capacity], packets: size && [size.packets, size.most] };
  for (const [id, { el, value, part, title }] of Object.entries($.gauges)) {
    const [at, most] = all[id] || [null, null], known = at !== null && at !== undefined;
    if (all[id] && !known && !size.lost) { el.setAttribute("aria-busy", true); continue; }       // the panel is counting: a moment
    el.setAttribute("aria-busy", false);
    value.textContent = all[id] ? `${known ? n(at) : "–"} / ${n(most)}` : "–";
    part.style.setProperty("--part", known ? Math.min(1, at / most) : 0);
    el.toggleAttribute("data-over", known && at > most);
    el.setAttribute("aria-label", title.textContent);
    el.setAttribute("aria-valuemax", most || 0);
    el.setAttribute("aria-valuenow", known ? Math.min(at, most) : 0);
    el.setAttribute("aria-valuetext", value.textContent);
  }
}

/* One line for each slot that holds something, that waits, that a key plays, or that is open; the other ones by their numbers only. */
function list(on, now, { of, unsure }) {
  const slot = ctx.slot(), waiting = new Set(on && state.pending ? changes(state) : []), out = [], n = on ? Math.max(slots(), now.length) : 0;
  const used = now.filter(holds).length, from = ctx.from();
  for (let i = 0; i < n; i++) {
    const m = now[i], keys = of.get(i) || [], last = out[out.length - 1];
    if (holds(m) || waiting.has(i) || keys.length || i === slot || i >= slots()) {
      const open = i === slot, who = [...new Set(keys.map((k) => k.name))], size = holds(m) ? events(m.steps) : 0, down = holds(m) && left(rows(m.steps)).length > 0;
      out.push({ slot: i, open, title: holds(m) ? ctx.macros.named(m, i) : nameOf(i), size, waits: waiting.has(i), who: who.slice(0, FEW), more: who.length - FEW, warns: down && !(open && line.recording) || !holds(m) && keys.length > 0, text: i >= slots() ? "beyondOne" : holds(m) ? "" : keys.length ? "played" : "empty",
        nobody: who.length || !holds(m) ? "" : open && from ? "toGive" : unsure.length ? "unsure" : "nobody" });
    } else if (last && last.to === i - 1) last.to = i; else out.push({ from: i, to: i });
  }
  $.used.parentElement.hidden = !on;
  $.used.textContent = ctx.t(used === 1 ? "used.one" : "used.many", { n: used });
  const room = !on || free() >= 0;
  say($.new, ctx.t("new"));
  lock($.new, !on || !room);
  $.new.title = room ? "" : ctx.t("full", { n: slots() });
  say($.reread, ctx.t("reread"));
  lock($.reread, !state.ready);
  const says = !on ? state.why || (state.busy && state.message) || ctx.t(state.readable ? "unread" : "unknown") : used ? "" : ctx.t(state.readable ? "none" : "unknown");
  fill([...(says ? [{ says }] : []), ...out]);
}

/* Only what is not as it was is drawn again: a click that has begun on a line goes on, and so does the focus. */
function fill(all) {
  const { lang } = state, had = new Map([...$.list.children].map((e) => [e.id, e])), was = document.activeElement, at = $.list.contains(was) ? was.dataset.slot : null;
  const next = all.map((one) => {
    const id = one.says ? "slots-says" : `slot-${one.slot ?? "from-" + one.from}`, sig = JSON.stringify([one, lang]), old = had.get(id);
    return old && old.sig === sig ? old : Object.assign(one.says ? make("p", { class: "lead" }, one.says) : one.from === undefined ? item(one) : hole(one), { id, sig });
  });
  for (const e of had.values()) if (!next.includes(e)) e.remove();
  next.forEach((e, i) => { if ($.list.children[i] !== e) $.list.insertBefore(e, $.list.children[i] || null); });
  if (at !== null && !was.isConnected) $.list.querySelector(`[data-slot="${at}"]`)?.focus();
}

function item({ slot, open, title, size, waits, who, more, warns, text, nobody }) {
  const chips = nobody ? [make("span", { class: "chip", "data-none": true }, ctx.t(nobody))] : who.concat(more > 0 ? "+" + more : []).map((name) => make("span", { class: "chip" }, name));
  return make("button", { type: "button", class: "line", "data-slot": slot, "aria-current": open ? true : null, on: { click: () => ctx.open(slot, true) } }, make("span", { class: "measure" }, number(slot)),
    make("span", { class: "what" }, make("strong", {}, make("span", { class: "name" }, title || ctx.t("name", { slot: number(slot) })), waits && make("i", { class: "dot" }, make("span", { class: "unseen" }, ctx.t("pending.toSend"))), warns && icon("warning")),
      make("span", {}, text ? ctx.t(text) : ctx.t(size === 1 ? "macro.size.one" : "macro.size.many", { n: size }))),
    make("span", { class: "who" }, chips), icon("next"));
}

/* The slots without anything, side by side: each one can be opened, to make a macro there. */
function hole({ from, to }) {
  const one = (i) => make("button", { type: "button", class: "btn small", "data-slot": i, "aria-label": ctx.t("newIn", { slot: number(i) }), on: { click: () => ctx.open(i, true) } }, number(i));
  if (from === to) return make("div", { class: "hole" }, one(from), make("span", { class: "help" }, ctx.t("empty")));
  return make("details", { class: "hole" }, make("summary", {}, ctx.t("holes", { from: number(from), to: number(to) })), make("div", { class: "numbers" }, Array.from({ length: to - from + 1 }, (_, i) => one(from + i))));
}

/* The one beside the list. */
function open(on, slot, { of, unsure }) {
  const there = slot !== null, keys = there ? of.get(slot) || [] : [], full = there && holds(table()[slot]);
  $.title.textContent = there ? ctx.t("name", { slot: number(slot) }) : ctx.t("pick");
  $.pick.hidden = there;
  say($.pick, ctx.t("pickWhy"));
  $.open.hidden = line.el.hidden = !there || !on;
  $.bin.hidden = !there;
  lock($.bin, !on || !full);
  if (!there) return;
  $.name.setAttribute("aria-label", ctx.t("called"));
  $.name.placeholder = ctx.t("name", { slot: number(slot) });
  $.name.readOnly = !on;
  if ($.name !== document.activeElement || $.of !== slot) $.name.value = nameOf(slot);          // what the user is typing is left alone
  $.of = slot;
  const says = [keys.length && ctx.t("assigned", { keys: keys.map(where).join(", ") }), ...unsure.map((layer) => ctx.t("notRead", { layer: ctx.layer(layer) }))].filter(Boolean);
  $.keys.hidden = !on || !says.length;
  say($.keys, says.join(" "));
}

/* Why the button waits, or how the last exchange went, or what it will do; before that, a key that plays a slot without a macro. */
function foot(on, size, over, beyond, { of }) {
  const s = state, t = (word, params) => ctx.t(word, params), n = on && s.held ? changes(s).length : 0, some = on && s.data.macros.some(holds), goes = s.pending || !s.readable && some;
  const lost = on ? [...of].find(([slot, keys]) => !holds(table()[slot]) && keys.length) : null;                                      // a slot without a macro, that a key plays
  const counted = !!size && size.used !== null, mute = !s.readable && t(some ? "unreadable" : "unknown");
  const [pic, text] = line.recording ? ["lock", t("stopFirst")] : s.why ? ["lock", s.why] : s.busy && s.message && s.ok !== false ? ["info", s.message] : !on ? ["lock", t(s.readable ? "unread" : "unknown")]
    : beyond || over ? ["lock", t(beyond ? "beyondShort" : "overShort")] : s.ok === false || s.error ? ["warning", s.message || ctx.sentence(s.error)] : goes && size.lost ? ["lock", t("check")]
      : lost ? ["warning", t("lost", { slot: number(lost[0]), keys: lost[1].map(where).join(", ") })] : !s.pending && s.ok && s.message === t("sent_ok") ? ["check", s.message]
        : goes ? ["info", [n && t(n === 1 ? "changed.one" : "changed.many", { n }), mute, t("scope")].filter(Boolean).join(" ")] : ["lock", mute || t("nothing")];
  $.why.firstChild.replaceWith(icon(pic));
  say($.why, text);
  $.drop.hidden = !s.pending || line.recording;
  say($.drop, t(s.held ? "drop" : "pending.remove"));
  lock($.drop, s.busy);
  say($.send, t("send"));
  lock($.send, !s.ready || !on || !goes || !counted || over || beyond || line.recording);
}

/* ---------------------------------------------------------------- for the rest of the page */
/* The user goes to another macro, or to another place: what is being recorded or simulated stops here. */
export const rest = () => { if (line) line.rest(); };
export const recording = () => !!line && line.recording;

export const means = ({ macros }) => { const all = macros.map((m) => m && [m.name, m.steps]); while (all.length && !all[all.length - 1]) all.pop(); return all; };
export function changed(s) {
  const all = changes(s).map((slot) => { const m = s.data.macros[slot]; return number(slot) + (m && ctx.macros.named(m, slot) ? ` · ${ctx.macros.named(m, slot)}` : ""); }), n = all.length > FEW + 1 ? FEW : FEW + 1;
  return all.slice(0, n).concat(all.length > n ? `+${all.length - n}` : []).join(" / ");
}
export const spot = (s) => { const [slot] = changes(s); return slot === undefined ? [] : number(slot); };
