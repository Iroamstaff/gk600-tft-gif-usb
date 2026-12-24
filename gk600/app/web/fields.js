// SPDX-License-Identifier: MIT
/* fields.js - the form of a feature that has no view of its own, for the interface of step 4. Everything in it comes from
   its feature.json: the settings, and the sections that put them together.

     bool      a box to tick; the ones that follow each other share a line
     choice    a few buttons, or a list from four values on
     number    the values of "offer" in a list, or one button for each when there are few, or a slider
   Words: "<name>" (or "<name>.short"), "<name>.<value>" (what a value is called, or a remark on it), "<name>.note",
   "lead" (a sentence at the top, when there are no sections), and "scope": what the button sends. Each field has
   data-field="<name>", the buttons data-do="send", "read" (keeps what was changed and not sent) and "drop" (forgets it).
   They go in ctx.foot when the page has a place for them. A layer of the screen is written with a theme: its form has no
   send and no read. */

import { choice, icon, list, lock, make, note, tick } from "/app/dom.js";

const FEW = 9;                                             // more numbers than that: a slider

export function fields() {
  let ctx, state = null, all = [];
  const $ = {};
  const change = (name, value) => ctx.draft(Object.assign({}, state.data, { [name]: value }));
  const label = (name) => (ctx.has(name + ".short") ? name + ".short" : name);
  const said = (name, value) => (ctx.has(name + "." + value) ? ctx.t(name + "." + value) : String(value));

  function row(name, control) {                            // the name on the left, the control on the right
    const id = "f-" + ctx.def.id + "-" + name;
    control.setAttribute("aria-labelledby", id);
    return make("div", { class: "row" }, make("span", { id, w: label(name) }), control.closest(".select") || control);
  }

  const kinds = {
    bool(name) {
      const t = tick((on) => change(name, on), make("span", { w: label(name) }));
      return { box: t.el, show: (v) => { t.input.checked = v; } };
    },
    choice(name, d) {
      if (d.values.length > 3) return listed(name, d.values);
      const word = (v) => (ctx.has(name + "." + v) ? make("span", { w: name + "." + v }) : String(v));
      const c = choice(d.values.map((v) => [v, word(v)]), (v) => change(name, v), { class: "seg words" });
      return { box: row(name, c.el), show: c.show };
    },
    number(name, d) {
      if (d.offer) return listed(name, d.offer);
      const hint = make("p", { class: "help" }), box = make("div", {});
      let c;
      if (d.max - d.min < FEW) c = choice(Array.from({ length: d.max - d.min + 1 }, (_, i) => [d.min + i, String(d.min + i)]), (v) => change(name, v));
      else {
        const input = make("input", { type: "range", min: d.min, max: d.max, on: { input: () => change(name, Number(input.value)) } });
        c = { el: input, show: (v) => { input.value = v; } };
      }
      box.append(row(name, c.el), hint);
      if (ctx.has(name + ".note")) box.append(note("info", { w: name + ".note" }));
      return { box, show: (v) => { c.show(v); hint.textContent = ctx.has(name + "." + v) ? ctx.t(name + "." + v) : ""; } };
    },
  };

  /* What was changed goes, and the keyboard is read again when it is there. */
  const again = () => ctx.def.kind === "block" && !state.why;
  const dropping = () => (again() ? { title: "pending.discard", text: "pending.discardText", yes: "pending.discard" } : { title: "pending.remove", text: "pending.removeText", yes: "pending.remove" });
  async function drop() { if (await ctx.ask(dropping())) { if (again()) ctx.read(); else ctx.drop(); } }

  function listed(name, values) {                          // the keyboard's own value too, when another program set it
    const l = list((v) => change(name, values.concat(state.data[name]).find((x) => String(x) === v)));
    return { box: row(name, l.select), show: (v) => l.fill([...new Set(values.concat(v))].map((x) => [x, said(name, x)]), v) };
  }

  return {
    mount(el, c) {
      ctx = c;
      const sections = ctx.def.sections.length ? ctx.def.sections : [{ icon: ctx.def.icon, settings: Object.keys(ctx.def.settings) }];
      for (const s of sections) {
        const card = make("section", { class: "card" }, make("h2", {}, s.icon && icon(s.icon), make("span", { w: s.id ? "section." + s.id : "title" })),
          !s.id && ctx.has("lead") && make("p", { class: "lead", w: "lead" }));
        let ticks = null;
        for (const name of s.settings) {
          const d = ctx.def.settings[name], f = kinds[d.type](name, d);
          f.box.dataset.field = name; f.name = name; all.push(f);
          if (d.type !== "bool") { card.append(f.box); ticks = null; continue; }
          if (!ticks) card.append(ticks = make("div", { class: "ticks" }));
          ticks.append(f.box);
        }
        el.append(card);
      }
      const act = (what, word, pic, cls, run) => ($[what] = make("button", { type: "button", class: "btn " + cls, "data-do": what, on: { click: run } }, icon(pic), make("span", { w: word })));
      $.says = make("p", { class: "hint", "data-role": "says", id: "says-" + ctx.def.id, "aria-live": "polite" });
      const block = ctx.def.kind === "block", read = block && act("read", "read_kb", "refresh", "wide", () => ctx.read(true));
      const forget = act("drop", "pending.discard", "close", "wide quiet", drop), send = block && act("send", ctx.has("send") ? "send" : "send_kb", "send", "main", () => ctx.send());
      if (ctx.foot) ctx.foot.append(...[read, forget, $.says, send].filter(Boolean));
      else el.lastElementChild.append($.says, make("div", { class: "actions" }, read, forget, send));
      for (const b of [$.read, $.send]) if (b) b.setAttribute("aria-describedby", $.says.id);
    },
    update(s) {
      state = s;
      for (const f of all) f.show(s.data[f.name]);
      for (const b of [$.read, $.send]) if (b) lock(b, !s.ready);
      lock($.drop, s.busy);
      $.drop.hidden = !s.pending;
      $.drop.lastChild.dataset.w = dropping().yes;
      $.drop.lastChild.textContent = ctx.t(dropping().yes);
      // why the buttons wait, or how the last exchange went, or what the button sends
      const pic = s.why ? "lock" : s.message && s.ok != null ? (s.ok ? "check" : "warning") : "info";
      const unread = s.held == null && s.readable && !s.busy && ctx.def.kind === "block" ? ctx.t("unread") : "";
      const text = [s.why || s.message, unread].filter(Boolean).join(" ") || (ctx.has("scope") ? ctx.t("scope") : "");
      $.says.hidden = !text;
      $.says.replaceChildren(icon(pic), make("span", {}, text));
    },
  };
}
