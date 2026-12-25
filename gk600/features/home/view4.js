// SPDX-License-Identifier: MIT
/* The home picture, in the interface of step 4: whose picture it will be, the user's file and how it fits its place, and the
   parts of the screen the keyboard draws over it. Those can be shown on the preview: the marks are drawn by the page, over
   the picture the panel made. They are never in it, and never sent.

   The picture goes with everything else that changes on the screen: the draft shows it whole, and sends it. */

import { make, note, tick } from "/app/dom.js";
import { Source, UserFile } from "/app/media.js";

const ZONES = [["battery", "batteriePx"], ["margin", "exclusionBatterieProposeePx"], ["strip", "bandeEtatPx"]];       // in GK600_Tokens.json

let ctx, on = false;
const $ = {};

export function mount(el, context) {
  ctx = context;
  $.file = new UserFile(ctx, () => ctx.screen.own("home"), drop);
  $.from = new Source(ctx, $.file);
  $.says = make("p", { class: "help" });
  $.size = make("span", { class: "measure" });
  $.about = make("div", { class: "rows" }, make("div", { class: "row" }, $.file.frame, $.file.fill.el), make("div", { class: "row slim" }, make("span", { w: "drawn" }), $.size));
  $.zones = tick((now) => { on = now; zones(); }, make("span", { w: "zones" }), { cls: "switch" });
  $.zones.input.dataset.do = "zones";
  $.legend = make("section", { class: "card zones" }, ZONES.map(([name, key]) => make("div", {}, mark(name), make("span", { w: "zones." + name }), make("span", { class: "measure", "data-zone": key }))), note("info", { w: "zones.never" }));
  ctx.overlay.append(...ZONES.map(([name, key]) => place(mark(name), ctx.tft[key])));
  el.append($.from.el, $.says, $.file.row, $.file.bad, $.about, $.zones.el);
  ctx.scene.append($.legend, $.file.zone);
}

const mark = (name) => make("i", { class: "zone-" + name });

/* A mark, at its place on the screen: in parts of it, whatever the size of the preview. */
function place(el, [x, y, w, h]) {
  const [width, height] = ctx.size;
  el.style.setProperty("--x", x / width); el.style.setProperty("--y", y / height);
  el.style.setProperty("--w", w / width); el.style.setProperty("--h", h / height);
  return el;
}

function zones() {
  $.zones.input.checked = on;
  $.legend.hidden = ctx.overlay.hidden = !on;
  $.file.zone.classList.toggle("slim", on || !$.about.hidden);
  for (const [, key] of ZONES) { const [x, y, w, h] = ctx.tft[key]; $.legend.querySelector(`[data-zone=${key}]`).textContent = ctx.t("zones.at", { x, y, w, h }); }
}

async function drop() {
  if (!await ctx.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) return;
  await ctx.screen.stop();
  ctx.drop();
}

export function open() { /* nothing of it takes the place of the keyboard */ }

export function update(s) {
  const { prepared, source, draft, held, known } = s, file = source === "file" && !!prepared, info = prepared && prepared.info;
  $.from.update(s);
  $.file.update(s);
  $.file.row.hidden = $.about.hidden = !file;
  $.says.hidden = file;
  const there = held || known;                               // his own picture, the theme's, or the one it came with: that one has no name
  $.says.textContent = source === "theme" ? ctx.t("ofTheme", { name: draft ? draft.name : "" }) : !there ? ctx.t("unknown") : there.name ? ctx.t("there", { name: there.name }) : ctx.t("original");
  if (info) $.size.textContent = [info.size && ctx.t("px", { w: info.size[0], h: info.size[1] }), ctx.t(info.cut ? "pxCut" : "px", { w: info.drawn[0], h: info.drawn[1] })].filter(Boolean).join(" → ");
  zones();
}
