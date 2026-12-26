// SPDX-License-Identifier: MIT
/* The boot animation, in the interface of step 4: whose it will be, the user's file and how it fits the screen, and how much
   of the 72 places of the keyboard it takes. Under the keyboard, the animation as the screen will play it, the theme's as
   well as the user's: the panel makes it from the very bytes that are ready to be written.

   It goes with everything else that changes on the screen: the draft shows it whole, and sends it. */

import { make } from "/app/dom.js";
import { way } from "/app/gallery.js";
import { Source, UserFile } from "/app/media.js";
import { Film } from "/app/player.js";

let ctx;
const $ = {};

const line = (word, value) => make("div", { class: "row" }, make("span", { w: word }), value);

export function mount(el, context) {
  ctx = context;
  $.film = new Film(ctx);
  $.file = new UserFile(ctx, () => ctx.screen.own("boot"), drop);
  $.from = new Source(ctx, $.file);
  $.says = make("p", { class: "help" });
  $.about = make("div", { class: "row slim" }, $.says, way(ctx));
  $.file.out.before($.way = way(ctx, true));                // no room for its word there
  $.fit = make("div", { class: "row" }, $.file.frame, $.file.fill.el);
  $.count = make("span", { class: "measure" }); $.time = make("span", { class: "measure" });
  $.bar = make("progress");
  $.facts = make("div", { class: "facts slim" }, line("slots", $.count), $.bar, line("time", $.time));
  el.append($.from.el, $.about, $.file.row, $.file.bad, $.fit, $.facts);
  ctx.scene.append($.file.zone, $.film.el);
}

async function drop() {
  if (!await ctx.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) return;
  await ctx.screen.stop();
  ctx.drop();
}

export function open() { /* nothing of it takes the place of the keyboard */ }

export function update(s) {
  const { prepared, source, draft, held } = s, file = source === "file" && !!prepared, info = draft && draft.from && draft.info;
  $.from.update(s);
  $.file.update(s);
  $.file.row.hidden = $.fit.hidden = !file;
  $.about.hidden = file;
  $.way.title = ctx.t("gallery.title");
  $.says.textContent = source === "theme" ? ctx.t("ofTheme", { name: draft ? draft.name : "" }) : [held && ctx.t("there", { name: held.name }), ctx.t("stays")].filter(Boolean).join(" ");
  $.facts.hidden = !info;
  $.file.zone.hidden = !!info;
  $.film.show(info ? "/api/features/boot/picture?view=play" : null, info ? draft.sign : null);
  if (info) {
    const { slots, max, frames, frames_in: all, cut } = info;
    $.count.textContent = `${slots} / ${max}`;
    Object.assign($.bar, { max, value: slots, ariaLabel: ctx.t("slots") });
    $.time.textContent = ctx.t("seconds", { n: ctx.count(info.seconds) });
    $.film.says(draft.name, ctx.t("frames", { n: frames }), [frames < all && ctx.t("player.kept", { n: frames, of: all }), cut ? ctx.t("player.cut", { n: ctx.count(info.seconds), of: ctx.count(info.file_s) }) : frames < all && ctx.t("player.sameTime"),
      slots > frames && ctx.t("several")].filter(Boolean).join(" "));
  }
}
