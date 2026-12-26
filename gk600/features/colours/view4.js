// SPDX-License-Identifier: MIT
/* The colours of the keys, one by one: a brush beside the keyboard, and the keys it paints. A click, a slide over several keys, a
   whole group: each one is one change that waits, and one step to go back. Nothing goes to the keyboard before the button. */

import { BLACK, Colour } from "/app/colour.js";
import { icon, lock, make, note, slider } from "/app/dom.js";
import { sure } from "/app/lights.js";

const ARROWS = ["up", "left", "down", "right"], MOVES = ["w", "a", "s", "d"];       // the places of a US keyboard: an AZERTY one says ZQSD there
const GROUPS = { moves: (k) => MOVES.includes(k.id), arrows: (k) => ARROWS.includes(k.id), functions: (k) => /^f\d+$/.test(k.id), letters: (k, name) => /^[A-Z]$/.test(name), all: () => true };

let ctx, state = null, ink = null, bright = null, picking = false, says = "", stroke = null;       // bright: the colour the brush had before black; stroke: the gesture going on
const $ = {};

export function mount(el, context) {
  ctx = context;
  const { offer } = ctx.def.settings.colours.of;
  ink = bright = offer[0];
  $.colour = new Colour(ctx.t, offer, { move: hold, done: hold, apart: BLACK });
  const tool = (what, pic, click) => make("button", { type: "button", class: "btn small", "data-do": what, on: { click } }, icon(pic), make("span", { w: what }));
  $.sample = tool("sample", "palette", () => { picking = !picking; says = ""; tools(); draw(); });
  $.off = tool("off", "power", () => hold(ink === BLACK ? bright : BLACK));
  $.says = note("info");
  $.groups = Object.keys(GROUPS).map((id) => make("button", { type: "button", class: "btn small", "data-group": id, on: { click: () => group(GROUPS[id]) } }));
  $.brightness = slider(ctx.def.settings.brightness, shine, { "aria-labelledby": "colours-brightness" });
  el.append(make("h3", { w: "brush" }), $.colour.el, make("div", { class: "brush" }, $.colour.code, $.sample, $.off), $.colour.wrong, $.says,
    make("h3", { id: "colours-groups", w: "groups" }), make("div", { class: "groups", role: "group", "aria-labelledby": "colours-groups" }, $.groups),
    make("div", { class: "row slide" }, make("span", { id: "colours-brightness", w: "brightness" }), $.brightness.el), note("info", { w: "hint" }));
  ctx.scene.append(legend(offer[0]));

  $.why = note("info", { id: "colours-why" });
  $.drop = make("button", { type: "button", class: "btn wide quiet", "data-do": "drop", on: { click: () => ctx.back(state.held && { ...state.data, colours: state.held.colours, brightness: state.held.brightness }) } }, icon("close"), make("span"));
  $.send = make("button", { type: "button", class: "btn main", "data-do": "send", "aria-describedby": "colours-why", on: { click: () => ctx.send(true) } }, icon("send"), make("span", { w: "send" }));
  ctx.foot.append($.why, $.drop, $.send);

  const over = (key) => { if (stroke) { stroke[key] = ink; draw(); } };
  ctx.keys.use({ may, kind: () => (picking ? "pick" : "paint"), sample: take, over,
    down(key) { if (picking) take(key); else { stroke = {}; over(key); } },
    up() { const keys = stroke; stroke = null; if (keys) paint(keys); },
    cancel() { stroke = null; draw(); },
    escape() { if (picking) hold(ink); } });
}

/* How to read a key: the square is its light, the outline says it is selected, the ring outside it has the focus. */
function legend(colour) {
  const sample = (word, on, led, focus) => {
    const k = make("span", { class: "key sample" + (focus ? " focused" : ""), "aria-pressed": on, "data-painted": !!led }, make("span", { class: "legend" }, "Z"));
    if (led) k.style.setProperty("--led", led);
    return make("div", {}, k, make("span", { t: word }));
  };
  $.key = make("span", { class: "measure" });
  return make("section", { class: "card" }, make("header", { class: "row" }, make("h2", { t: "led.read" }), $.key),
    make("div", { class: "samples", "aria-hidden": "true" }, sample("led.rest", false), sample("led.isPainted", false, colour), sample("led.isOff", false, BLACK),
      sample("led.isSelected", true), sample("led.both", true, colour), sample("led.focus", true, colour, true)));
}

/* ---------------------------------------------------------------- the brush */
/* Only on the map of this very keyboard: painted on anything else, one key would become the whole map. */
const may = () => !!state && sure(state);

function hold(colour) {
  if (colour !== BLACK) bright = colour;
  ink = colour; picking = false; says = "";
  tools();
  draw();
}

/* The colour of a key, for the brush. A key that never had one leaves it as it is. */
function take(key) {
  const colour = state.data.colours[key], name = ctx.keys.name(key);
  if (colour) hold(colour); else { says = ctx.t("sample.none", { key: name }); tools(); }
  ctx.say(says || ctx.t("sample.done", { key: name, colour: colour.slice(1).toUpperCase() }));
}

/* One gesture, whatever it was made of. The keyboard may have left in the middle: then nothing is kept of it. */
function paint(keys) {
  const n = Object.keys(keys).length;
  hold(ink);
  if (may() && ctx.change({ ...state.data, colours: { ...state.data.colours, ...keys } })) ctx.say(some("painted", n));
}

function shine(brightness) {
  if (!may() || !ctx.change({ ...state.data, brightness })) $.brightness.show(state.data.brightness);
}

const group = (belongs) => paint(Object.fromEntries(ctx.keys.list().filter((k) => belongs(k, ctx.keys.name(k.idx))).map((k) => [k.idx, ink])));

/* ---------------------------------------------------------------- what is shown */
const some = (word, n) => ctx.t(word + (n === 1 ? ".one" : ".many"), { n });

/* On the keys, with the gesture that is going on; and in words, for the one that is selected. */
function draw() {
  const leds = may() ? { ...state.data.colours, ...stroke } : null, key = ctx.keys.chosen(), name = leds && key != null ? ctx.keys.name(key) : "", led = leds && leds[key];
  ctx.keys.show(leds);
  $.key.textContent = name && `${name} · ${!led ? ctx.t("led.none") : led === BLACK ? ctx.t("led.isOff") : "LED " + led.toUpperCase()}`;
}

function tools() {
  $.colour.show(ink);
  for (const b of [$.sample, $.brightness.input, ...$.groups]) lock(b, !may());
  $.sample.setAttribute("aria-pressed", picking);
  $.off.setAttribute("aria-pressed", ink === BLACK);
  $.says.lastChild.textContent = picking && !says ? ctx.t("sample.next") : says;
  $.says.hidden = !picking && !says;
}

/* How many keys are not as the keyboard holds them. */
function touched({ data: { colours: a }, held }) {
  const b = held ? held.colours : a;
  return Object.keys({ ...a, ...b }).filter((k) => a[k] !== b[k]).length;
}

/* Why the button waits, or how the last exchange went, or what it will send. */
function foot() {
  const s = state, n = touched(s), empty = !Object.keys(s.data.colours).length, t = (word) => ctx.t("foot." + word);
  const [pic, text] = s.why ? ["lock", s.why] : s.busy && s.message && s.ok !== false ? ["info", s.message] : s.ok === false || s.error ? ["warning", s.message || ctx.sentence(s.error)]
    : !may() ? ["lock", t("unread")] : empty ? ["lock", t("empty")] : s.ok && !s.pending && (!s.held || s.held.shown) && s.message === ctx.t("sent_ok") ? ["check", s.message]
      : ["info", [n && some("foot.keys", n), s.held && s.held.brightness !== s.data.brightness && t("brightness"), !s.readable && t("unreadable"),
        t(s.pending || !s.held ? "scope" : s.held.shown ? "again" : "hidden"), ctx.others() && t("over")].filter(Boolean).join(" ")];
  $.why.firstChild.replaceWith(icon(pic));
  $.why.lastChild.textContent = text;
  $.drop.hidden = !s.pending;
  $.drop.lastChild.textContent = ctx.t(s.held ? "drop" : "pending.remove");
  lock($.drop, s.busy);
  lock($.send, !s.ready || !may() || empty);
}

export function update(s) {
  state = s;
  const { list, name } = ctx.keys;
  $.colour.speak();
  tools();
  $.brightness.show(s.data.brightness);
  for (const b of $.groups) b.textContent = b.dataset.group === "moves" ? MOVES.map((id) => (list().find((k) => k.id === id) || {}).idx).map(name).join("") : ctx.t("group." + b.dataset.group);
  foot();
  draw();
}

export const last = (s) => (s.held && s.held.shown ? ctx.t("title") : "");

export function changed(s) {
  const n = touched(s);
  return s.held ? [n && some("keys", n), s.held.brightness !== s.data.brightness && ctx.t("brightness")].filter(Boolean).join(" / ") || ctx.t("mode") : "";
}
