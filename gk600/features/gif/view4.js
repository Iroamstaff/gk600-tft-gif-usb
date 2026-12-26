// SPDX-License-Identifier: MIT
/* The GIF, in the interface of step 4. Beside the keyboard: the file, how it fits the screen, what the panel made of it,
   and the button that sends it: it goes alone, without a restart. Under the keyboard: the GIF as the screen will play it,
   one picture at a time (player.js). The panel keeps the file: the page only shows what is ready. */

import { icon, lock, make, note } from "/app/dom.js";
import { way } from "/app/gallery.js";
import { UserFile } from "/app/media.js";
import { Film } from "/app/player.js";

let ctx, state = null, sending = false, wrong = null, item = null;
const $ = {};

const measure = () => make("span", { class: "measure" });
const line = (word, value) => make("div", { class: "row" }, make("span", { w: word }), value);

export function mount(el, context) {
  ctx = context;
  $.film = new Film(ctx);
  $.file = new UserFile(ctx, () => {}, drop);
  $.count = measure(); $.pages = measure();
  $.about = make("div", { class: "stack" }, $.file.frame, $.file.fill.el, make("div", { class: "facts slim" }, line("slots", $.count), line("transfer", $.pages)));
  el.append(make("header", { class: "row slim" }, make("h3", { w: "media.file" }), way(ctx)), $.file.row, $.file.bad, $.about);

  $.why = note("info", { id: "gif-why" });
  $.send = make("button", { type: "button", class: "btn main", "data-do": "send", "aria-describedby": "gif-why", on: { click: go } }, icon("send"), make("span"));       // foot() writes its word
  ctx.foot.append($.why, $.send);
  ctx.scene.append($.file.zone, $.film.el);
}

async function drop() {
  if (await ctx.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) ctx.drop();
}

/* The last click: what is shown goes to the keyboard that is shown. Or the warning first, on a keyboard nobody tried. */
async function go() {
  if (ctx.locked()) return void await ctx.warn();
  if (sending) return;
  sending = true;
  foot();
  wrong = await ctx.send();
  sending = false;
  foot();
}

/* ---------------------------------------------------------------- what the panel says */
function foot() {
  const { prepared, why, busy } = state, lift = ctx.locked(), ready = !!prepared && state.pending && !busy;
  const [text, pic, word] = lift ? [ctx.t("risk.why.all"), "lock", "risk.warning"] : wrong ? [ctx.t("e_" + wrong), "warning"] : busy ? [ctx.t("preparing"), "info"] : !prepared || !state.pending ? [ctx.t("none"), "lock"] : why ? [why, "lock"] : [ctx.t("alone"), "info"];
  $.why.firstChild.replaceWith(icon(pic));
  $.why.lastChild.textContent = text;
  $.send.firstChild.replaceWith(icon(word ? "lock" : "send"));
  $.send.lastChild.textContent = ctx.t(word || "tft.sendGif");
  lock($.send, !lift && (!ready || !!why || sending));
}

export function open() { /* nothing of it takes the place of the keyboard */ }

export function update(s) {
  state = s;
  const { prepared } = s, info = prepared && prepared.info, now = prepared ? prepared.item : null;
  if (now !== item) { item = now; wrong = null; }
  $.film.show(now && "/api/preview/" + now);
  $.file.update(s);
  $.about.hidden = !prepared;
  $.file.zone.hidden = !!prepared;
  if (info) {
    $.count.textContent = `${info.slots} / ${info.max}`;
    $.pages.textContent = `${ctx.t("tft.pages", { n: info.pages })} / ${ctx.minutes(info.minutes)}`;
    // what the keyboard cannot hold: fewer pictures, or a shorter time
    const less = info.frames < info.frames_in, cut = info.file_s - info.loop_s > 1, time = { n: ctx.count(info.loop_s), of: ctx.count(info.file_s) };
    $.film.says(prepared.name, ctx.t("encoded", { n: info.slots }), less || cut ? [less && ctx.t("player.kept", { n: info.frames, of: info.frames_in }), ctx.t(cut ? "player.cut" : "player.sameTime", time)].filter(Boolean).join(" ") : "");
  }
  foot();
}
