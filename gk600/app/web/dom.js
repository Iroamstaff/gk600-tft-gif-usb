// SPDX-License-Identifier: MIT
/* dom.js - the pieces the interface is made of: elements, pictograms, buttons, tabs, choices, lists, switches, and the
   question asked before something is dropped. Every text goes through textContent: nothing is ever read as HTML.

   In the properties of make(): "t" is a word of the page (shell.js writes it, in the right language), "t-label" the same
   for the name a screen reader says, "w" a word of a feature (features.js writes it), "on" the events. */

import { ICONS } from "/app/icons.js";

const SVG = "http://www.w3.org/2000/svg";
const DATA = { t: "data-t", "t-label": "data-t-label", w: "data-w" };
let count = 0;
const LOGO = "M2 0H18L20 2V5H6L5 6V14L6 15H15V12H10V8H20V18L18 20H2L0 18V2Z";
export const newId = (what) => what + "-" + ++count;

export function make(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [name, given] of Object.entries(props)) {
    const value = name.startsWith("aria-") && given != null ? String(given) : given;           // "false" says something there
    if (value == null || value === false) continue;
    if (name === "on") for (const [type, f] of Object.entries(value)) e.addEventListener(type, f);
    else e.setAttribute(DATA[name] || name, value === true ? "" : value);
  }
  e.append(...children.flat().filter((c) => c != null && c !== false));
  return e;
}

export function icon(name) {                               // a name of icons.js, or the path of a feature
  const svg = document.createElementNS(SVG, "svg"), path = document.createElementNS(SVG, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "icon"); svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", ICONS[name] || name);
  svg.append(path);
  return svg;
}

export function logo() {
  const svg = icon(LOGO);
  svg.setAttribute("viewBox", "0 0 20 20"); svg.setAttribute("class", "logo");
  return svg;
}

/* A round dot: something is waiting here. It is said too, not only shown. */
export const dot = () => make("i", { class: "dot", hidden: true }, make("span", { class: "unseen", t: "nav.waiting" }));

export function button(word, click, { cls = "", pic, attrs = {} } = {}) {
  return make("button", Object.assign({ type: "button", class: "btn " + cls, on: { click } }, attrs), pic && icon(pic), make("span", { t: word }));
}

/* A button that cannot be used now keeps its place, the focus and its reason (aria-describedby): shell.js stops the click. */
export const lock = (b, on) => b.setAttribute("aria-disabled", !!on);

/* A sentence with its pictogram: help, a warning, or the reason why a button cannot be used. */
export const note = (pic, props = {}, cls = "") => make("p", { class: "hint " + cls }, icon(pic), make("span", props));

/* What is still done in the older interface, and the way to it. */
export const later = (word) => make("div", { class: "later" }, note("info", { t: word }),
  make("a", { class: "btn wide", href: "/", "data-older": true }, icon("open"), make("span", { t: "later.open" })));

/* A way out of the panel: the address opens in another window, and only because the user clicked. */
export const away = (word, href, { cls = "btn", pic = "open", attrs = {} } = {}) => make("a", Object.assign({ class: cls, href, target: "_blank", rel: "noopener noreferrer" }, attrs), icon(pic), make("span", { t: word }));

/* A line of facts: a name (a word of the page, or a text), and what it is. */
export const fact = (word, value, text) => make("div", { class: "row" }, make("span", { t: word }, text), value);

/* Tabs. entries: [id, word, pictogram]; the word of a feature: { w: word }. One stop for the Tab key, then the arrows, Home
   and End. pick(id, clicked). */
export function tabs(entries, pick, { label, cls = "tabs", panel }) {
  const el = make("div", { class: cls, role: "tablist", "t-label": label }), all = new Map();
  let current = null;
  const show = (id) => {
    current = id;
    for (const [other, b] of all) { b.setAttribute("aria-selected", other === id); b.tabIndex = other === id ? 0 : -1; }
  };
  for (const [id, word, pic] of entries) {
    const b = make("button", { type: "button", role: "tab", id: panel + "-" + id, "aria-controls": panel, "data-tab": id,
      on: { click: () => pick(id, true) } }, pic && icon(pic), make("span", typeof word === "string" ? { t: word } : word), dot());
    all.set(id, b); el.append(b);
  }
  el.addEventListener("keydown", (e) => {
    const ids = [...all.keys()].filter((id) => !all.get(id).hidden), at = ids.indexOf(current);
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: ids.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    const id = ids[(to + ids.length) % ids.length];
    pick(id); all.get(id).focus();
  });
  return { el, show, get: (id) => all.get(id), wait: (id, on) => { all.get(id).querySelector(".dot").hidden = !on; } };
}

/* One value among a few, all of them visible. options: [value, what the button holds]. class "seg words": in full words. */
export function choice(options, pick, props = {}) {
  const name = newId("choice"), inputs = [];
  const el = make("div", Object.assign({ class: "seg", role: "radiogroup" }, props), options.map(([value, ...inside]) => {
    const input = make("input", { type: "radio", name, value: String(value), on: { change: () => pick(value) } });
    inputs.push([input, value]);
    return make("label", {}, input, make("span", {}, ...inside));
  }));
  return { el, show: (value) => inputs.forEach(([input, own]) => { input.checked = own === value; }),
    offer: (values) => inputs.forEach(([input, own]) => { input.parentElement.hidden = !values.includes(own); }) };       // the others go away
}

/* One value among many: the browser's own list. fill() only touches it when something in it is different. options: [value, text, off],
   off: it is only shown; or [name, options] for a group of them. */
export function list(pick, props = {}) {
  const select = make("select", Object.assign({ on: { change: () => pick(select.value) } }, props));
  let sig = "";
  return { el: make("span", { class: "select" }, select, icon("down")), select, fill(options, value) {
    const now = JSON.stringify(options), one = ([v, text, off]) => (Array.isArray(text) ? make("optgroup", { label: v }, text.map(one)) : Object.assign(new Option(text, v), { disabled: !!off }));
    if (now !== sig) { sig = now; select.replaceChildren(...options.map(one)); }
    select.value = String(value);
  } };
}

/* A number between two others. What it says moves with the handle, which nothing else moves meanwhile; done(value) comes once,
   when the user lets go of it. */
export function slider({ min, max }, done, props = {}) {
  const says = make("output", { class: "measure" }), tell = () => { says.textContent = input.value; }, free = () => { held = false; };
  let held = false;
  const input = make("input", Object.assign({ type: "range", min, max, step: 1, on: { input: () => { held = true; tell(); },
    change: () => { held = false; done(Number(input.value)); }, pointerup: free, pointercancel: free, blur: free } }, props));
  return { el: make("span", { class: "slider" }, input, says), input, show: (value) => { if (!held) { input.value = value; tell(); } } };
}

export function tick(change, inside, { cls = "check" } = {}) {      // cls "switch": the same box, drawn as a switch
  const input = make("input", { type: "checkbox", role: cls === "switch" ? "switch" : null, on: { change: () => change(input.checked) } });
  const box = make("span", { class: "box" }, input, cls === "switch" ? make("i") : icon("check"));
  return { el: make("label", { class: cls }, ...(cls === "switch" ? [inside, box] : [box, inside])), input };
}

/* A small label: a state, an origin. set(pictogram, text): another one. */
export const chip = (props = {}, pic) => {
  const span = make("span", props), e = make("span", { class: "chip" }, pic && icon(pic), span);
  return Object.assign(e, { says: span, set(name, text) { e.replaceChildren(icon(name), span); span.textContent = text; } });
};

/* A sentence with something else than text in its blanks: weave("Type {word}.", { word: element }). */
export const weave = (sentence, nodes) => sentence.split(/\{(\w+)\}/).map((part, i) => (i % 2 ? nodes[part] : part));

/* A picture of the panel. show(path, sign): asked for once for each sign (what it was drawn from); null: none. A promise: true
   once it can be seen. */
export class Picture {
  constructor(get, cls) { this.get = get; this.el = make("span", { class: cls }, this.img = make("img", { alt: "", hidden: true })); this.from = null; this.there = Promise.resolve(false); }
  show(path, sign) {
    if (sign !== this.from) { this.from = sign; this.there = this.load(path, sign); }
    return this.there;
  }
  async load(path, sign) {
    let url = null;
    try { url = path && URL.createObjectURL(await this.get(path)); } catch (e) { /* something else was prepared meanwhile */ }
    if (sign !== this.from) { if (url) URL.revokeObjectURL(url); return false; }
    if (this.url) URL.revokeObjectURL(this.url);
    this.url = url;
    this.img.hidden = !url;
    if (!url) return false;
    this.img.src = url;
    return this.img.decode().then(() => true, () => false);
  }
}

/* The browser's own choice of a file. accept: types or extensions. */
export function picker(accept, pick, props = {}) {
  const input = make("input", Object.assign({ type: "file", accept, hidden: true, tabindex: "-1", on: { change: () => { const [file] = input.files; input.value = ""; if (file) pick(file); } } }, props));
  return input;
}

/* A file from the panel, kept on this PC like any download. */
export function save(blob, name) {
  const a = make("a", { href: URL.createObjectURL(blob), download: name, hidden: true });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

/* A question before something is dropped or replaced: a promise, true when the user agrees. Escape says no. body: more
   sentences, already in the user's language. other: { word, run }, something to do first; the question stays. */
export function ask(app, { title, text, yes, body = [], other }) {
  return new Promise((answer) => {
    const [head, about] = [newId("ask"), newId("ask")];
    const dialog = make("dialog", { class: "dialog", "aria-labelledby": head, "aria-describedby": about },
      make("h2", { id: head, t: title }), make("div", { id: about }, text && make("p", { t: text }), body.map((s) => make("p", {}, s))),
      make("div", { class: "actions" }, button("nav.cancel", () => dialog.close("no"), { attrs: { "data-do": "no" } }),
        other && button(other.word, other.run, { cls: "quiet", attrs: { "data-do": "other" } }),
        button(yes, () => dialog.close("yes"), { cls: "main", attrs: { "data-do": "yes" } })));
    dialog.addEventListener("close", () => { dialog.remove(); answer(dialog.returnValue === "yes"); });
    document.body.append(dialog);
    app.fill(dialog);
    dialog.showModal();
  });
}
