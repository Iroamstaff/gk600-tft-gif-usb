// SPDX-License-Identifier: MIT
/* One effect for the whole keyboard. Each choice is one change that waits, and one step to go back; a slider only tells once it is
   released. An effect can be got ready before the keyboard is read: it is whole by itself. The panel does not know how an effect
   looks: it shows its colour, and on the keys only what is sure. */

import { BLACK, Colour } from "/app/colour.js";
import { choice, icon, list, lock, make, note, slider, tick } from "/app/dom.js";
import { sure } from "/app/lights.js";

const CUSTOM = "custom", OFF = 0, STATIC = 1;               // CUSTOM: each key has its own colour, which is the other mode

let ctx, state = null, trying = null;                      // trying: the colour of a window that is still open
const $ = {};

export function mount(el, context) {
  ctx = context;
  const { settings } = ctx.def, id = (name) => "lighting-" + name;
  const change = (more) => { trying = null; if (!ctx.change({ ...state.data, ...more })) update(state); };
  $.effect = list((v) => change({ effect: v === CUSTOM ? v : Number(v) }), { "aria-labelledby": id("effect") });
  $.colour = new Colour(ctx.t, settings.color.offer, { move: (hex) => { trying = hex === state.data.color ? null : hex; draw(); }, done: (color) => change({ color }) });
  $.many = tick((multicolour) => change({ multicolour }), make("span", { w: "multicolour" }), { cls: "switch" });
  $.brightness = slider(settings.brightness, (brightness) => change({ brightness }), { "aria-labelledby": id("brightness") });
  $.speed = slider(settings.speed, (speed) => change({ speed }), { "aria-labelledby": id("speed") });
  $.direction = choice(settings.direction.values.map((v) => [v, String(v + 1)]), (direction) => change({ direction }), { "aria-labelledby": id("direction") });
  const row = (name, control) => make("div", { class: "row slide" }, make("span", { id: id(name), w: name }), control);
  $.one = make("div", { class: "stack" }, $.colour.el, make("div", { class: "brush" }, $.colour.code), $.colour.wrong);
  $.own = make("div", { class: "stack" }, make("div", { class: "row slim" }, make("h3", { w: "color" }), $.many.el), $.one,
    make("div", { class: "rows" }, row("brightness", $.brightness.el), row("speed", $.speed.el), row("direction", $.direction.el)));
  el.append(row("effect", $.effect.el), $.own);

  $.name = make("h2");
  $.strip = make("div", { class: "glow" });
  $.render = note("info", { w: "render" });
  $.card = make("section", { class: "card" }, $.name, $.strip, $.render);
  ctx.scene.append($.card);

  $.why = note("info", { id: id("why") });
  $.drop = make("button", { type: "button", class: "btn wide quiet", "data-do": "drop", on: { click: () => ctx.back(state.held && { ...state.data, ...state.held }) } }, icon("close"), make("span"));
  $.send = make("button", { type: "button", class: "btn main", "data-do": "send", "aria-describedby": id("why"), on: { click: () => ctx.send(true) } }, icon("send"), make("span", { w: "send" }));
  ctx.foot.append($.why, $.drop, $.send);
}

const may = () => !!state && sure(state);
const named = (effect) => ctx.t("effect." + effect);

/* ---------------------------------------------------------------- what is shown */
function draw() {
  const { effect, multicolour, brightness, color } = state.data, colour = effect === OFF ? BLACK : trying || color, plain = effect === OFF || effect === STATIC && !multicolour;
  $.strip.style.setProperty("--colour", colour);
  $.strip.style.setProperty("--level", effect === OFF ? 1 : brightness / ctx.def.settings.brightness.max);
  $.strip.toggleAttribute("data-many", effect !== OFF && multicolour);
  ctx.keys.show(may() && plain ? Object.fromEntries(ctx.keys.list().map((k) => [k.idx, colour])) : null);
}

function foot() {
  const s = state, custom = s.data.effect === CUSTOM && !s.pending, t = (word) => ctx.t("foot." + word);
  const [pic, text] = s.why ? ["lock", s.why] : s.busy && s.message && s.ok !== false ? ["info", s.message] : s.ok === false || s.error ? ["warning", s.message || ctx.sentence(s.error)]
    : !may() ? ["lock", t("unread")] : custom ? ["lock", t("custom")] : s.ok && !s.pending && s.message === ctx.t("sent_ok") ? ["check", s.message]
      : ["info", [!s.readable && t("unreadable"), t(s.pending ? "scope" : s.held ? "again" : "first"), ctx.others() && t("others")].filter(Boolean).join(" ")];
  $.why.firstChild.replaceWith(icon(pic));
  $.why.lastChild.textContent = text;
  $.drop.hidden = !s.pending;
  $.drop.lastChild.textContent = ctx.t(s.held ? "drop" : "pending.remove");
  lock($.drop, s.busy);
  lock($.send, !s.ready || !may() || custom);
}

export function update(s) {
  if (state && s.data.color !== state.data.color) trying = null;
  state = s;
  const { effect, color, multicolour, brightness, speed, direction } = s.data, { values } = ctx.def.settings.effect;
  $.effect.fill(values.filter((v) => v !== CUSTOM || effect === CUSTOM).map((v) => [v, named(v)]), effect);
  $.colour.speak();
  if (!trying) $.colour.show(color);
  $.many.input.checked = multicolour;
  $.brightness.show(brightness); $.speed.show(speed); $.direction.show(direction);
  $.own.hidden = $.render.hidden = effect === OFF || effect === CUSTOM;       // they have nothing else to choose
  $.one.hidden = multicolour;
  $.card.hidden = effect === CUSTOM;
  $.name.textContent = named(effect);
  foot();
  draw();
}

export const last = (s) => (s.held && s.held.effect !== CUSTOM ? named(s.held.effect) : "");
export const means = (data) => (data.effect === OFF ? { effect: OFF } : data.effect === CUSTOM ? { effect: CUSTOM, brightness: data.brightness } : data);

export function changed({ data, held }) {
  const now = means(data);
  return held ? Object.keys(now).filter((k) => k in held && now[k] !== held[k]).map((k) => (k === "effect" ? named(now[k]) : ctx.t(k))).join(" / ") : named(data.effect);
}
