// SPDX-License-Identifier: MIT
/* The standby clock in the interface of step 4. Two things, never mixed up: under the keyboard, the clock it holds now,
   with buttons that act on it at once and write nothing for good; in the inspector, the one that will be written next, its
   pictures and its settings. It is drawn by a theme: the one that was chosen, or the one the keyboard already has. It goes with
   the rest of the screen: nothing is sent from here. */

import { choice, icon, list, lock, make, note, tick } from "/app/dom.js";

const NIGHTS = [[21, 7], [22, 7], [23, 7], [0, 7], [0, 0]];      // dark from, to; the same hour twice: never
const BUTTONS = { day: "sun", night: "moon", hide: "undo", sync: "refresh" };

let ctx, state = null, wrong = null, look = "day", shown = null;
const $ = {};

const act = (word, pic, cls, run, data = {}) => make("button", Object.assign({ type: "button", class: "btn " + cls, on: { click: run } }, data), icon(pic), make("span", { w: word }));
const time = (s) => (s === 0 ? ctx.t("never") : s < 60 ? ctx.t("s", { n: s }) : ctx.t("min", { n: Math.round(s / 6) / 10 }));

/* All the settings go together. Two that cannot be, off before the clock shows: kept here with the reason, not sent. */
function change(more) {
  const data = Object.assign({}, state.data, wrong, more);
  wrong = data.off_s && data.off_s <= data.idle_s ? data : null;
  if (wrong) settings(); else ctx.draft(data);
}

function row(word, control) {
  control.setAttribute("aria-labelledby", "clock-" + word);
  return make("div", { class: "row" }, make("span", { id: "clock-" + word, w: word + ".short" }), control.closest(".select"));
}

export function mount(el, context) {
  ctx = context;
  $.now = make("span");
  $.chip = make("span", { class: "chip" }, icon("clock"), make("span", { class: "unseen", w: "last" }), $.now);
  $.head = make("h2"); $.text = make("p", { class: "lead" }); $.hint = make("p", { class: "help" });
  $.bad = make("p", { class: "hint", id: "clock-why", role: "alert" }, icon("warning"), make("span"));
  $.buttons = ctx.def.actions.map((a) => act("act." + a, BUTTONS[a], "small", () => ctx.act(a), { "data-ck": a, "aria-describedby": "clock-why" }));
  $.card = make("section", { class: "card clock", hidden: true }, make("header", { class: "row" }, $.head, $.chip), $.text, make("div", { class: "actions" }, $.buttons), $.bad, $.hint);
  ctx.scene.append($.card);

  $.look = choice(["day", "night"].map((v) => [v, icon(BUTTONS[v]), make("span", { class: "unseen", w: "look." + v })]), (v) => { look = v; picture(); });
  $.on = tick((on) => change({ on }), make("strong"), { cls: "switch" });
  $.idle = list((v) => change({ idle_s: Number(v) }));
  $.off = list((v) => change({ off_s: Number(v) }), { "aria-describedby": "clock-delay" });
  $.night = list((v) => { const [a, b] = v.split("-").map(Number); change({ night_on: a, night_off: b }); });
  $.delay = make("p", { class: "hint", id: "clock-delay", role: "alert" }, icon("warning"), make("span", { w: "badDelay" }));
  $.fields = make("div", { class: "rows" }, row("idle_s", $.idle.select), row("off_s", $.off.select), $.delay, row("night", $.night.select));
  $.gone = note("warning", { w: "removal" });
  $.with = make("div", { class: "rows" }, $.on.el, $.fields);
  $.without = make("div", { class: "stack" }, make("p", { class: "lead", w: "pickText" }), act("pick", "next", "wide", () => ctx.pick()));
  $.drop = act("pending.remove", "close", "wide quiet", drop, { "data-do": "drop" });
  el.append(make("div", { class: "rows" }, make("header", { class: "row tall" }, make("h2", { w: "title" }), $.look.el), $.with), $.without, $.gone, $.drop);
}

/* What the draft of the screen says of the clock that goes with it: its own settings, the ones it was prepared with. */
export const summary = (d) => ({ text: ctx.t(d.off_s ? "summary" : "summaryOn", { idle: time(d.idle_s), off: time(d.off_s) }),
  detail: d.night_on === d.night_off ? "" : ctx.t("hours", { a: d.night_on, b: d.night_off }) });

async function drop() {
  if (await ctx.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) { wrong = null; ctx.drop(); }
}

/* The picture of the preview: drawn by the panel from the very bytes that are ready to be written. */
async function picture() {
  const { theme } = state, wanted = theme && theme.ready ? theme.item + look : null;
  $.look.show(look);
  if (wanted === shown) return;
  shown = wanted;
  try {
    const url = wanted && await ctx.picture(look);
    if (wanted === shown) ctx.show(url); else if (url) URL.revokeObjectURL(url);
  } catch (e) { shown = undefined; }                       // another theme was prepared meanwhile: the next state says so
}

function settings() {
  const d = wrong || state.data, offers = ctx.def.settings;
  const choices = (l, values, value, label) => l.fill([...new Set(values.concat(value))].map((v) => [v, label(v)]), value);
  $.on.input.checked = d.on;
  $.fields.hidden = !d.on;
  choices($.idle, offers.idle_s.offer, d.idle_s, time);
  choices($.off, offers.off_s.offer, d.off_s, time);
  choices($.night, NIGHTS.map((n) => n.join("-")), d.night_on + "-" + d.night_off, (v) => {
    const [a, b] = v.split("-");
    return a === b ? ctx.t("never") : ctx.t("hours", { a, b });
  });
  $.delay.hidden = !wrong;
}

export function update(s) {
  const kept = state && state.data;
  if (wrong && JSON.stringify(kept) !== JSON.stringify(s.data)) wrong = null;      // changed elsewhere: that is what counts
  state = s;
  const live = s.here ? s.live : null, art = s.theme || s.known, has = !!art && art.has, own = !!(live && live.resource);
  $.card.hidden = !live;
  if (live) {
    $.head.textContent = ctx.t(own ? "installed" : "missing");
    $.text.textContent = ctx.t(own ? "installedText" : "missingText");
    $.now.textContent = live.time ? live.time.slice(0, 5) : ctx.t("unsetShort");
    $.hint.textContent = own ? ctx.t("wireless", { n: live.lead_s }) : "";
    $.buttons.forEach((b) => lock(b, !s.ready || (b.dataset.ck !== "sync" && !own)));
  }
  const bad = s.why || (s.ok === false ? s.message : "");
  $.bad.hidden = !bad;
  $.bad.lastChild.textContent = bad;
  $.with.hidden = $.look.el.hidden = !has;
  $.without.hidden = has;
  $.on.el.querySelector("strong").textContent = ctx.t("include", { name: has ? art.name : "" });
  $.gone.hidden = !(own && s.draft && s.draft.from === "backup" && !s.draft.sent);     // writing this draft takes away the clock that is there
  $.drop.hidden = !s.pending;
  settings();
  picture();
}
