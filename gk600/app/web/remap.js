// SPDX-License-Identifier: MIT
/* remap.js - the view of one layer of the keys: what the selected key does there, and what is given to it instead (assign.js has the form).
   The two layers are drawn the same way (keys/view4.js, fnkeys/view4.js); what they do not say the same way is in their own words.

   One whole choice is one change that waits, and one step to go back. Nothing goes to the keyboard before the button, and the button
   sends this layer: the other one is another block, and stays as it is. As long as a key plays a macro that the keyboard does not have, the
   button leads to the macros instead: they go first. */

import { DEFAULT, sign } from "/app/actions.js";
import { Assign, caps } from "/app/assign.js";
import { icon, lock, make, note, say, tool } from "/app/dom.js";
import { FN } from "/app/keyboard.js";
import { sure } from "/app/modes.js";

const FEW = 4;                                             // the names a line of the list of what is waiting can hold

export function layer() {
  let ctx, state = null, form = null;
  const $ = {};

  /* ---------------------------------------------------------------- the layer, and its keys */
  /* Only the layer of this very keyboard: changed on anything else, one key would become the whole layer. */
  const may = () => !!state && sure(state);
  const has = (k) => k != null && ctx.keys.name(Number(k)) !== "";                                 // a key of the layout that is shown
  const selected = () => (has(ctx.keys.chosen()) ? ctx.keys.chosen() : null);
  const name = (k) => (has(k) ? ctx.keys.name(Number(k)) : ctx.t("keys.number", { n: k }));
  const hold = () => (ctx.has("hold") ? [ctx.t("hold")] : []);                                     // what is held down with every key of this layer
  const combination = (k) => (Number(k) === FN ? [] : hold()).concat(name(k));
  const combo = (k) => combination(k).join(" + ");
  const some = (word, n) => ctx.t(word + (n === 1 ? ".one" : ".many"), { n });

  /* The keys that are not as the keyboard holds them. */
  function changes({ data: { actions: a }, held }) {
    const b = held ? held.actions : a;
    return Object.keys({ ...a, ...b }).filter((k) => sign(a[k]) !== sign(b[k]));
  }

  function give(action) {
    const k = selected(), actions = { ...state.data.actions };
    if (action.type === DEFAULT.type) delete actions[k]; else actions[k] = action;
    if (k != null && may() && ctx.change({ ...state.data, actions })) ctx.say(`${combo(k)}, ${ctx.words.line(action)}`); else draw();
  }

  /* ---------------------------------------------------------------- drawn once */
  function mount(el, context) {
    ctx = context;
    form = new Assign(ctx, ctx.def.id, { give, draw });
    $.title = make("h2");
    $.came = make("p", { class: "help came", t: "keys.came" });
    $.hint = note("info", { t: "keyboard.hint" });
    $.fn = make("div", { class: "alert" }, icon("lock"), make("div", {}, make("strong", { t: "keys.fn" }), make("p", { t: "keys.fnWhy" })));
    $.reset = tool("reset", "undo", "small", () => ctx.change({ ...state.data, actions: {} }));
    $.more = make("details", {}, make("summary", { t: "keys.more" }), $.reset);
    el.append(make("header", { class: "row" }, $.title, make("span", { class: "chip" }, icon("layers"), make("span", { w: "title" }))), $.came, $.hint, $.fn, form.el, $.more);

    $.line = make("p", { class: "does" });
    $.given = make("div", { class: "given" });
    ctx.scene.append($.line, $.given);

    $.why = note("info", { id: ctx.def.id + "-why" });
    $.drop = tool("drop", "close", "wide quiet", () => ctx.back(state.held && { ...state.data, actions: state.held.actions }));
    $.send = tool("send", "send", "main", () => ctx.send(true), { "aria-describedby": ctx.def.id + "-why" });
    $.first = tool("first", "back", "main", () => { const { key, slot } = early(); ctx.macros.edit(slot.index, { layer: ctx.def.id, key: Number(key), action: state.data.actions[key] }); }, { "aria-describedby": ctx.def.id + "-why" });
    ctx.foot.append($.why, $.drop, $.send, $.first);
  }

  /* ---------------------------------------------------------------- what is shown */
  function draw() {
    const k = selected(), on = may(), { actions } = state.data, open = on && k != null && k !== FN;
    $.title.textContent = k == null ? ctx.t("keyboard.choose") : combo(k);
    $.came.hidden = !ctx.macros.came(ctx.def.id, k);
    $.hint.hidden = k != null;
    $.fn.hidden = k !== FN;
    form.el.hidden = !open;
    if (open) form.update(k, actions[k], combo(k)); else form.stop();
    ctx.need(on && [...Object.values(actions), ...(open ? [form.shown] : [])].some((a) => a.type === "macro"));
    $.more.hidden = !on;
    say($.reset, ctx.t("keys.reset"));
    lock($.reset, !Object.keys(actions).length);
    line(k, on);
    given(k, on);
    foot();
    ctx.keys.show(on ? { hold: hold(), words: Object.fromEntries(Object.entries(actions).map(([n, a]) => [n, ctx.words.line(a)])) } : null);
  }

  /* Under the keyboard, in one line: Fn + F5 → Win + Maj + S. */
  function line(k, on) {
    const { text, caps: keys, number, more } = ctx.words.of(on && k != null ? state.data.actions[k] : null), help = (words) => make("span", { class: "help" }, words), parts = [];
    if (k == null) parts.push(help(ctx.t("keys.pick"))); else parts.push(caps(combination(k)));
    if (k === FN) parts.push(icon("lock"), make("strong", {}, ctx.t("keys.fn")));
    else if (k != null && on) {
      parts.push(make("span", { class: "to" }, "→"), keys ? caps(keys) : make("strong", {}, text));
      if (number) parts.push(make("span", { class: "measure" }, number));
      if (more) parts.push(help(more));
      if (changes(state).includes(String(k))) parts.push(make("span", { class: "waits" }, make("i", { class: "dot" }), ctx.t("pending.toSend")));
    }
    $.line.replaceChildren(...parts);
  }

  /* Every key of this layer that was given something, or that is about to lose it. A click goes to it. */
  function given(k, on) {
    const { actions } = state.data, waiting = on ? changes(state) : [], n = Object.keys(actions).length;
    const all = on ? [...new Set(Object.keys(actions).concat(waiting))].sort((a, b) => a - b) : [], here = all.filter(has), more = all.length - here.length;
    const keys = here.map((x) => ({ x, name: name(x), does: ctx.words.line(actions[x]), waits: waiting.includes(x), on: Number(x) === k })), says = !on ? "" : n ? some("keys.given", n) : ctx.t("keys.none");
    const sig = JSON.stringify([keys, says, more]);
    if (sig === $.sig) return;
    $.sig = sig;
    const focused = $.given.contains(document.activeElement) && document.activeElement.dataset.given;
    const key = (one) => make("button", { type: "button", class: "btn small", "data-given": one.x, "aria-pressed": one.on, on: { click: () => ctx.pick(Number(one.x)) } }, make("strong", {}, one.name), make("span", {}, one.does),
      one.waits && make("i", { class: "dot" }, make("span", { class: "unseen" }, ctx.t("pending.toSend"))));
    $.given.replaceChildren(make("p", { class: "help" }, says), ...keys.map(key), ...(more ? [make("p", { class: "help" }, some("keys.elsewhere", more))] : []));
    if (focused) $.given.querySelector(`[data-given="${focused}"]`)?.focus();
  }

  /* A key that was given a macro that the keyboard does not have, and the slot of this macro; no slot: there is none. */
  function early() {
    const { data: { actions }, held } = state, key = (held ? changes(state) : Object.keys(actions)).find((k) => ctx.macros.lacks(actions[k]));
    return { key, slot: ctx.macros.lacks(actions[key]) };
  }

  /* Why the button waits, or how the last exchange went, or what it will send, and what it leaves alone. A key is not given a macro that the
     keyboard does not have: the macros go first. A keyboard that cannot say what it has may have lost it: what it got last can be sent again. */
  function foot() {
    const s = state, { actions } = s.data, t = (word, params) => ctx.t(word, params), n = changes(s).length, { key, slot } = early();
    const last = !!s.held || !s.pending && Object.keys(actions).length > 0;                    // what is shown comes from what the panel sent last
    const goes = (s.pending || !s.readable && last) && !slot, mute = !s.readable && t(last ? "keys.unreadable" : "keys.unknown");
    const [pic, text] = s.why ? ["lock", s.why] : s.busy && s.message && s.ok !== false ? ["info", s.message] : s.ok === false || s.error ? ["warning", s.message || ctx.sentence(s.error)]
      : !may() ? ["lock", t("keys.unread")] : !s.pending && s.ok && s.message === t("sent_ok") ? ["check", s.message]
        : slot ? ["lock", t(slot.empty ? "keys.macroNone" : "keys.macroFirst", { key: combo(key), n: slot.number })]
          : goes ? ["info", [n && some("keys.changed", n), mute, t("scope")].filter(Boolean).join(" ")] : ["lock", mute || t("keys.nothing")];
    $.why.firstChild.replaceWith(icon(pic));
    say($.why, text);
    $.drop.hidden = !s.pending;
    say($.drop, t(s.held ? "keys.drop" : "pending.remove"));
    say($.send, t("send"));
    lock($.drop, s.busy);
    lock($.send, !s.ready || !may() || !goes);
    $.first.hidden = !slot || !may();
    $.send.hidden = !$.first.hidden;
    say($.first, t("keys.toMacros"));
  }

  return {
    mount,
    update(s) { state = s; draw(); },
    means: (data) => Object.entries(data.actions).map(([k, a]) => `${k} ${sign(a)}`),
    changed(s) { const all = changes(s).map(combo), n = all.length > FEW ? FEW - 1 : FEW; return all.slice(0, n).concat(all.length > n ? `+${all.length - n}` : []).join(" / "); },
    spot: (s) => changes(s).find(has),
  };
}
