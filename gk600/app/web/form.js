// SPDX-License-Identifier: MIT
/* form.js - the view of a feature that has none of its own: a form drawn from the "settings" of its feature.json.

     bool      a box to tick                  words: "<name>"
     choice    one button for each value      words: "<name>", "<name>.<value>"
     number    a slider, or a list when "offer" gives the values to propose
                                              words: "<name>", "<name>.<value>" and "<name>.note" if there are any
   "lead" (a sentence above), "card" (the title of the box) and "send" are words the form uses when they exist.
   Each field has data-field="<name>", the buttons data-do="send" and data-do="read". */

function make(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

export function form() {
  let ctx, state = null, fields = [], $ = {};

  const change = (name, value) => ctx.draft(Object.assign({}, state.data, { [name]: value }));

  function head(box, name) {
    const h = make("div", "field-head"), label = make("span"), value = make("b");
    label.dataset.w = name;
    h.append(label, value);
    box.append(h);
    return value;
  }

  const kinds = {
    bool(name) {
      const box = make("label", "check"), input = make("input"), label = make("span");
      input.type = "checkbox"; label.dataset.w = name;
      input.addEventListener("change", () => change(name, input.checked));
      box.append(input, label);
      return { box, show: (v) => { input.checked = v; } };
    },
    choice(name, d) {
      const box = make("div", "field"), seg = make("div", "seg");
      head(box, name);
      const buttons = d.values.map((value) => {
        const b = make("button"); b.type = "button"; b.dataset.w = name + "." + value;
        b.addEventListener("click", () => change(name, value));
        seg.append(b);
        return [b, value];
      });
      box.append(seg);
      return { box, show: (v) => buttons.forEach(([b, value]) => b.classList.toggle("on", value === v)) };
    },
    number(name, d) {
      const box = make("div", "field"), now = head(box, name), note = make("div", "note");
      const words = (v) => [name + "." + v, name + ".note"].filter(ctx.has).map((k) => ctx.t(k)).join(" ");
      const input = make(d.offer ? "select" : "input");
      if (!d.offer) Object.assign(input, { type: "range", min: d.min, max: d.max, step: 1 });
      input.addEventListener(d.offer ? "change" : "input", () => change(name, Number(input.value)));
      box.append(input, note);
      return { box, show: (v) => {
        if (d.offer) input.replaceChildren(...Array.from(new Set(d.offer.concat(v))).map((o) => new Option(ctx.has(name + "." + o) ? ctx.t(name + "." + o) : o, o)));
        else now.textContent = v;
        input.value = v;
        note.textContent = words(v);
      } };
    },
  };

  return {
    mount(el, c) {
      ctx = c;
      const grid = make("div", "grid2"), card = make("div", "card");
      if (ctx.has("lead")) { const p = make("p", "lead"); p.dataset.w = "lead"; el.append(p); }
      const title = make("h2"); title.dataset.w = ctx.has("card") ? "card" : "title"; card.append(title);
      fields = Object.entries(ctx.def.settings).map(([name, d]) => {
        const f = kinds[d.type](name, d);
        f.box.dataset.field = name; f.name = name;
        card.append(f.box);
        return f;
      });
      for (const [name, cls] of [["waiting", "dirty"], ["actions", "actions"], ["why", "why"], ["message", "note"]]) {
        $[name] = make("div", cls); $[name].dataset.role = name; card.append($[name]);
      }
      for (const [what, cls, word] of [["send", "btn", ctx.has("send") ? "send" : "send_kb"], ["read", "btn ghost", "read_kb"]]) {
        const b = $[what] = make("button", cls); b.type = "button"; b.dataset.do = what; b.dataset.w = word;
        b.addEventListener("click", () => ctx[what]());
        $.actions.append(b);
      }
      grid.append(card); el.append(grid);
    },
    update(s) {
      state = s;
      for (const f of fields) f.show(s.data[f.name]);
      $.waiting.textContent = s.pending ? ctx.t("dirty") : "";
      $.send.disabled = $.read.disabled = !s.ready;
      $.why.textContent = s.why;
      $.message.textContent = s.message;
      $.message.className = "note" + (s.message && s.ok != null ? (s.ok ? " msg-ok" : " msg-bad") : "");
    },
  };
}
