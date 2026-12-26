// SPDX-License-Identifier: MIT
/* actions.js - what a key does, in words. What an action holds is said in gk600/hw/actions.py; its names come from the panel's catalogue: what
   is printed on the keys follows the layout that is shown, the rest follows the language. */

export const DEFAULT = { type: "default" };
export const CTRL = 0xe0;                                  // Ctrl, Shift, Alt and Win as keys: the usages from here on, in the order of their bits
export const TIMES = 1;                                    // the one way of playing a macro that has a count
const FIRST = [3, 7, 0, 4, 2, 6, 1, 5];                    // the order people say them in: Win, Ctrl, Alt, Shift, each one with the right one after it
const FAMILIES = ["letters", "digits", "symbols", "editing", "functions", "numpad"];
const within = (n, low, high) => n >= low && n <= high;

/* Where a key goes in the list of all of them: by what is printed on it, then by its usage. */
function family(usage, name) {
  if (/^[A-Z]$/.test(name)) return "letters";
  if (within(usage, 0x1e, 0x27)) return "digits";
  if (within(usage, 0x3a, 0x45) || within(usage, 0x68, 0x73)) return "functions";
  if (within(usage, 0x53, 0x63)) return "numpad";
  return within(usage, 0x28, 0x2c) || within(usage, 0x39, 0x52) || usage === 0x65 ? "editing" : "symbols";
}

/* Two of them are compared with this, whoever wrote them. "": what the key did at the factory. */
export function sign(a) {
  const { type, ...rest } = a || DEFAULT;
  return type === DEFAULT.type ? "" : [type, ...Object.keys(rest).sort().map((name) => rest[name])].join(" ");
}

/* A shortcut as people make it: what is held (mods), and what is pressed then (code; 0: nothing). For the keyboard, one of Ctrl, Shift, Alt, Win
   alone is a key like any other: join() and split() go from one to the other. */
export const split = ({ mods = 0, code = 0 } = {}) => (!mods && code >= CTRL ? { mods: 1 << (code - CTRL), code: 0 } : { mods, code });
export const join = ({ mods, code }) => (code || mods & (mods - 1) ? { type: "key", mods, code } : { type: "key", mods: 0, code: CTRL + Math.log2(mods) });

export class Words {
  constructor(app, macros) { Object.assign(this, { app, macros }); }

  get lists() { return this.app.catalogue; }
  printed({ us, fr }) { return this.app.layout === "fr" ? fr : us; }
  said({ us, fr }) { return (this.app.lang === "fr" ? fr : us).replace(/'/g, "’"); }
  number(n) { return n.toLocaleString(this.app.lang); }    // 3 008, 3,008

  usage(code) { const u = this.lists.usages.find((x) => x.code === code); return u ? this.printed(u) : "0x" + code.toString(16); }
  held(mods) { return FIRST.map((i) => this.lists.mods[i]).filter(({ bit }) => mods & bit).map((m) => this.printed(m)); }
  caps({ mods, code }) { return this.held(mods).concat(code ? this.usage(code) : []); }

  /* A key of the keyboard, by its number, in one of its two layers (a feature), with what is held down there: "Fn + F5". */
  combo(layer, idx) {
    const { lists, app } = this, k = lists.layouts[app.layout === "fr" ? "iso" : "ansi"].find((x) => x.idx === idx);
    return (layer.texts.en.hold ? [app.features.t(layer, "hold")] : []).concat(k ? k[app.layout] : app.t("keys.number", { n: idx })).join(" + ");
  }

  /* Every key that can be pressed, for a list of them: [[a family, [[usage, name]...]]...]. Ctrl, Shift, Alt and Win are not in it; also: one that is. */
  families(also) {
    const all = Object.fromEntries(FAMILIES.map((f) => [f, []]));
    for (const u of this.lists.usages) if (u.code < CTRL || u.code === also) all[family(u.code, this.printed(u))].push([u.code, this.printed(u)]);
    all.letters.sort(([, x], [, y]) => (x < y ? -1 : 1));
    return FAMILIES.map((f) => [this.app.t("usage." + f), all[f]]);
  }

  /* What a shortcut is known for, or "". */
  known({ mods, code }) { const s = this.lists.shortcuts.find((x) => x.mods === mods && x.code === code); return s ? this.said(s).replace(/ \(.*\)$/, "") : ""; }

  mode({ mode, count }) { return mode === TIMES ? this.app.t(count === 1 ? "macro.times.one" : "macro.times.many", { n: count }) : this.said(this.lists.macro_modes.find((m) => m.mode === mode)); }

  /* caps: the keys of a shortcut, one by one; or text: a name. number: the slot of a macro. more: what else there is to say. */
  of(a) {
    const { lists } = this, t = (word) => this.app.t(word), name = (list, field, value) => this.said(list.find((x) => x[field] === value));
    switch ((a || DEFAULT).type) {
      case "key": return { caps: this.caps(a), more: this.known(a) };
      case "media": return { text: name(lists.media, "code", a.code), more: t("action.media") };
      case "mouse": return { text: name(lists.mouse, "id", a.button), more: t("action.mouse") };
      case "wheel": return { text: name(lists.wheel, "id", a.dir), more: t("action.mouse") };
      case "macro": { const m = this.macros.at(a.index); return { text: m.name || t("action.macro"), number: m.number, more: this.mode(a) }; }
      case "disabled": return { text: t("action.disabled"), more: "" };
      case "raw": return { text: t("action.raw"), more: a.bytes.replace(/..(?=.)/g, "$& ").toUpperCase() };
      default: return { text: t("action.default"), more: "" };
    }
  }

  /* The same in one line. */
  line(a) {
    const { caps, text, number } = this.of(a), macro = this.app.t("action.macro");
    return caps ? caps.join(" + ") : number ? `${macro} ${number}` + (text === macro ? "" : ` · ${text}`) : text;
  }
}
