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

/* A line of facts: a name, and what it is. */
export const fact = (word, value) => make("div", { class: "row" }, make("span", { t: word }), value);

/* Tabs. entries: [id, word, pictogram]. One stop for the Tab key, then the arrows, Home and End. pick(id, clicked). */
export function tabs(entries, pick, { label, cls = "tabs", panel }) {
  const el = make("div", { class: cls, role: "tablist", "t-label": label }), all = new Map();
  let current = null;
  const show = (id) => {
    current = id;
    for (const [other, b] of all) { b.setAttribute("aria-selected", other === id); b.tabIndex = other === id ? 0 : -1; }
  };
  for (const [id, word, pic] of entries) {
    const b = make("button", { type: "button", role: "tab", id: panel + "-" + id, "aria-controls": panel, "data-tab": id,
      on: { click: () => pick(id, true) } }, pic && icon(pic), make("span", { t: word }), dot());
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
  return { el, show: (value) => inputs.forEach(([input, own]) => { input.checked = own === value; }) };
}

/* One value among many: the browser's own list. fill() only touches it when something in it is different. */
export function list(pick, props = {}) {
  const select = make("select", Object.assign({ on: { change: () => pick(select.value) } }, props));
  let sig = "";
  return { el: make("span", { class: "select" }, select, icon("down")), select, fill(options, value) {
    const now = JSON.stringify(options);
    if (now !== sig) { sig = now; select.replaceChildren(...options.map(([v, text]) => new Option(text, v))); }
    select.value = String(value);
  } };
}

export function tick(change, inside, { cls = "check" } = {}) {      // cls "switch": the same box, drawn as a switch
  const input = make("input", { type: "checkbox", role: cls === "switch" ? "switch" : null, on: { change: () => change(input.checked) } });
  const box = make("span", { class: "box" }, input, cls === "switch" ? make("i") : icon("check"));
  return { el: make("label", { class: cls }, ...(cls === "switch" ? [inside, box] : [box, inside])), input };
}

/* A question before something is dropped: a promise, true when the user agrees. Escape says no. */
export function ask(app, { title, text, yes }) {
  return new Promise((answer) => {
    const [head, body] = [newId("ask"), newId("ask")];
    const dialog = make("dialog", { class: "dialog", "aria-labelledby": head, "aria-describedby": body },
      make("h2", { id: head, t: title }), make("p", { id: body, t: text }),
      make("div", { class: "actions" }, button("nav.cancel", () => dialog.close("no"), { attrs: { "data-do": "no" } }),
        button(yes, () => dialog.close("yes"), { cls: "main", attrs: { "data-do": "yes" } })));
    dialog.addEventListener("close", () => { dialog.remove(); answer(dialog.returnValue === "yes"); });
    document.body.append(dialog);
    app.fill(dialog);
    dialog.showModal();
  });
}
