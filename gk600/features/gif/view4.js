// SPDX-License-Identifier: MIT
/* The GIF, in the interface of step 4. Beside the keyboard: the file, how it fits the screen, what the panel made of it,
   and the button that sends it: it goes alone, without a restart. Under the keyboard: the GIF as the screen will play it,
   one picture at a time (player.js). The panel keeps the file: the page only shows what is ready. */

import { choice, icon, lock, make, note, picker } from "/app/dom.js";
import { Player } from "/app/player.js";

const MARKS = 8;                                           // pictures of the strip under the player
let ctx, state = null, item = null, player, playable = true, sending = false, wrong = null;
const $ = {};

const measure = () => make("span", { class: "measure" });
const seconds = (ms) => ctx.count((ms / 1000).toFixed(1));

export function mount(el, context) {
  ctx = context;
  player = new Player(ctx.size, (bitmap) => ctx.draw(bitmap), () => moved(), () => !!ctx.scene.offsetParent);
  $.file = picker(ctx.def.accepts.join(","), choose, { "data-do": "file" });
  $.name = make("span", { class: "measure name" });
  $.pick = make("button", { type: "button", class: "btn small", "data-do": "choose", on: { click: () => $.file.click() } }, icon("folder"), make("span"));
  $.fill = choice([[false, make("span", { w: "fit" })], [true, make("span", { w: "fill" })]], (fill) => ctx.prepare({ fill }), { class: "seg words", "aria-labelledby": "gif-frame" });
  $.count = measure(); $.pages = measure();
  $.about = make("div", { class: "stack" }, make("h3", { id: "gif-frame", w: "frame" }), $.fill.el, make("div", { class: "facts slim" }, line("slots", $.count), line("transfer", $.pages)));
  $.bad = make("p", { class: "hint", role: "alert" }, icon("warning"), make("span"));
  $.drop = make("button", { type: "button", class: "icon-button", "data-do": "drop", on: { click: drop } }, icon("close"));
  el.append(make("h3", { w: "file" }), make("div", { class: "row" }, make("span", { class: "with-icon" }, icon("image"), $.name), $.pick, $.drop, $.file), $.bad, $.about);

  $.why = note("info", { id: "gif-why" });
  $.send = make("button", { type: "button", class: "btn main", "data-do": "send", "aria-describedby": "gif-why", on: { click: go } }, icon("send"), make("span"));       // foot() writes its word
  ctx.foot.append($.why, $.send);

  $.play = make("button", { type: "button", class: "icon-button", on: { click: () => (player.playing ? player.pause() : player.play()) } }, icon("play"));
  $.title = make("strong"); $.frames = make("span", { class: "help" }); $.clock = measure();
  $.first = make("button", { type: "button", class: "icon-button", on: { click: () => player.seek(0) } }, icon("refresh"));
  $.marks = make("div", { class: "marks" });
  $.less = note("info");
  $.player = make("section", { class: "card player" }, make("header", {}, $.play, $.title, $.frames, $.clock, $.first), $.marks, $.less);
  $.zone = make("button", { type: "button", class: "card zone", on: { click: () => $.file.click(), dragover: over, dragleave: () => over(), drop: dropped } }, icon("image"), make("strong", { w: "drop" }), make("span", { class: "help", w: "formats" }));
  ctx.scene.append($.zone, $.player);
}

const line = (word, value) => make("div", { class: "row" }, make("span", { w: word }), value);

function choose(file) { wrong = null; ctx.choose(file); }
function over(e) { if (e) e.preventDefault(); $.zone.toggleAttribute("data-over", !!e); }
function dropped(e) { e.preventDefault(); over(); choose(e.dataTransfer.files[0]); }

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

/* ---------------------------------------------------------------- the player */
async function load(now) {
  item = now;
  let blob = null;
  try { blob = now && await ctx.panel.get("/api/preview/" + now); } catch (e) { /* another file took its place: the next state says so */ }
  if (now !== item) return;
  playable = await player.load(blob);
  if (now !== item) return;
  ctx.show(blob && !playable ? URL.createObjectURL(blob) : null);          // it then plays on its own, and cannot be stopped
  if (!blob) ctx.draw(null);
  else if (playable) ctx.draw(player.frames[player.at]);
  marks();
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) player.play();
}

function marks() {
  const { frames, total } = player, n = frames.length > 1 ? Math.min(MARKS, frames.length) : 0, [width, height] = ctx.size;
  $.marks.replaceChildren(...Array.from({ length: n }, (_, i) => {
    const ms = total * i / n, canvas = make("canvas", { width, height });
    canvas.getContext("2d").drawImage(frames[player.indexAt(ms)], 0, 0);
    return make("button", { type: "button", "data-ms": Math.round(ms), on: { click: () => player.seek(ms) } }, canvas, make("span", { class: "measure" }, seconds(ms)));
  }));
  moved();
}

function moved() {
  const { frames, times, total, at, playing } = player, n = $.marks.children.length;
  if (!state) return;
  $.player.hidden = !item;
  $.clock.textContent = playable ? ctx.t("clock", { at: seconds(times[at] || 0), of: seconds(total) }) : "";
  $.play.hidden = $.first.hidden = $.marks.hidden = frames.length < 2;
  if ($.play.dataset.on !== String(playing)) { $.play.dataset.on = playing; $.play.firstChild.replaceWith(icon(playing ? "pause" : "play")); }
  $.play.setAttribute("aria-label", ctx.t(playing ? "pause" : "play"));
  $.first.setAttribute("aria-label", ctx.t("first"));
  const here = n ? Math.min(n - 1, Math.floor((times[at] || 0) * n / (total || 1))) : -1;
  [...$.marks.children].forEach((b, i) => { b.setAttribute("aria-pressed", i === here); });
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
  if (now !== item) { wrong = null; load(now); }
  $.name.textContent = prepared ? prepared.name : ctx.t("nothing");
  $.pick.lastChild.textContent = ctx.t(prepared ? "change" : "choose");
  $.pick.setAttribute("aria-disabled", s.busy);
  $.about.hidden = !prepared;
  $.zone.hidden = !!prepared;
  $.drop.hidden = !s.pending;
  for (const name of ["aria-label", "title"]) $.drop.setAttribute(name, ctx.t("pending.remove"));
  const bad = s.ok === false ? s.message : "";
  $.bad.hidden = !bad;
  $.bad.lastChild.textContent = bad;
  if (info) {
    $.fill.show(prepared.options.fill);
    $.count.textContent = `${info.slots} / ${info.max}`;
    $.pages.textContent = `${ctx.t("tft.pages", { n: info.pages })} / ${ctx.minutes(info.minutes)}`;
    // what the keyboard cannot hold: fewer pictures, or a shorter time
    const less = info.frames < info.frames_in, cut = info.file_s - info.loop_s > 1, time = { n: ctx.count(info.loop_s), of: ctx.count(info.file_s) };
    $.less.hidden = !less && !cut;
    $.less.lastChild.textContent = [less && ctx.t("kept", { n: info.frames, of: info.frames_in }), ctx.t(cut ? "cut" : "sameTime", time)].filter(Boolean).join(" ");
    $.title.textContent = prepared.name;
    $.frames.textContent = ctx.t("encoded", { n: info.slots });
  }
  foot();
  moved();
}
