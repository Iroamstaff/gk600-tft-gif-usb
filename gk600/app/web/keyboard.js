// SPDX-License-Identifier: MIT
/* keyboard.js - the picture of the keyboard. Where a key is comes from the panel's catalogue (x, y, w, h, in keys), its
   size from the design tokens (panel.css). Three things can be seen on a key, never one for another: a square in its
   corner is the colour of its light, an orange outline and an underlined name say it is selected, a white outline outside
   it is the focus of the keyboard. */

import { icon, logo, make } from "/app/dom.js";

const SVG = "http://www.w3.org/2000/svg", FN = 96;
const SCREEN = { idx: "screen", x: 15.5, y: 0, w: 2, h: 1 };                  // not a key: it opens the editor of the screen
const COLOUR = /^#[0-9a-f]{6}$/i;
const HUES = [[15, "red"], [45, "orange"], [70, "yellow"], [165, "green"], [200, "cyan"], [255, "blue"], [290, "purple"], [340, "pink"], [360, "red"]];

/* "MSI FORGE GK600 TKL WIRELESS (USB)" -> its maker and its model. */
export function modelOf(kb) {
  if (!kb) return null;
  if (kb.family === "unknown") return [`${kb.vid}:${kb.pid}`, null];
  const [maker, ...model] = kb.name.replace(/\s*\(.*/, "").replace(/ WIRELESS$/, "").split(" ");
  return [maker, model.join(" ")];
}

/* The same in a line: the maker too when it is not the one this panel is about. */
export function nameOf(kb, app) {
  const [maker, model] = modelOf(kb) || [];
  return !kb ? app.t("nav.noUsb") : !model ? app.t("keyboard.unknown") : maker === "MSI" ? model : `${maker} ${model}`;
}

/* The name of a colour, for those who hear it: a word of the page. */
export function hue(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)), top = Math.max(r, g, b), low = Math.min(r, g, b);
  if (top - low < top * 0.15) return top > 200 ? "white" : "grey";
  const h = 60 * (top === r ? (g - b) / (top - low) : top === g ? 2 + (b - r) / (top - low) : 4 + (r - g) / (top - low));
  return HUES.find(([end]) => (h + 360) % 360 <= end)[1];
}

/* The key an arrow goes to: the nearest row (or column) that way with a key facing this one, and there the key that
   faces it best. null: nothing that way. */
export function beside(from, arrow, keys) {
  const side = /Left|Up/.test(arrow) ? -1 : 1, [at, size, across, width] = /Left|Right/.test(arrow) ? ["x", "w", "y", "h"] : ["y", "h", "x", "w"];
  let best = null, least = Infinity;
  for (const k of keys) {
    const away = side * (k[at] + k[size] / 2 - from[at] - from[size] / 2);
    const facing = Math.min(k[across] + k[width], from[across] + from[width]) - Math.max(k[across], from[across]);
    const cost = away + 0.1 * Math.abs(k[across] + k[width] / 2 - from[across] - from[width] / 2);
    if (away > 0.01 && facing > 0.01 && cost < least) { best = k; least = cost; }
  }
  return best;
}

/* The ISO Enter key is not a rectangle: its outline, `by` pixels inside its edge (outside it, when negative). */
function enter([w, h, notch, step, radius], by) {
  const r = Math.max(radius - by, 0);                      // a round corner, clockwise, left in the direction (dx, dy)
  const corner = (x, y, dx, dy) => `L${x - r * dy} ${y + r * dx}A${r} ${r} 0 0 1 ${x + r * dx} ${y + r * dy}`;
  const d = corner(by, by, 1, 0) + corner(w - by, by, 0, 1) + corner(w - by, h - by, -1, 0) + corner(notch + by, h - by, 0, -1)
    + `L${notch + by} ${step - by}` + corner(by, step - by, 0, -1);
  return "M" + d.slice(1) + "Z";
}

export class Keyboard {
  /* pick(key): a key was chosen, or "screen". */
  constructor(app, pick) {
    this.app = app; this.pick = pick;
    this.keys = []; this.all = new Map(); this.leds = null; this.selected = null;
    const [width, height] = app.tokens.tft.tramePx;
    this.image = make("img", { alt: "", hidden: true });
    this.canvas = make("canvas", { hidden: true, width, height });
    this.case = make("div", { class: "case", role: "toolbar", "t-label": "keyboard.name", on: { keydown: (e) => this.move(e) } });
    this.el = make("div", { class: "deck" }, this.case);
  }

  /* layout: "fr" (ISO) or "us" (ANSI). The numbers of the keys are the same: nothing that was chosen is lost. */
  draw(catalogue, layout) {
    const old = this.focused, had = this.case.contains(document.activeElement);
    this.layout = layout;
    this.keys = catalogue.layouts[layout === "fr" ? "iso" : "ansi"].concat(SCREEN);
    this.all.clear();
    this.case.replaceChildren(...this.keys.map((k) => this.key(k)), logo(), make("span", { class: "lights", "aria-hidden": "true" }, make("i"), make("i"), make("i")));
    this.case.style.setProperty("--cols", Math.max(...this.keys.map((k) => k.x + k.w)));
    this.case.style.setProperty("--rows", Math.max(...this.keys.map((k) => k.y + k.h)));
    this.stop(this.all.has(old) ? old : this.keys[0].idx, had);
    this.sig = "";
    this.show(this);
  }

  key(k) {
    const inside = k === SCREEN ? [this.image, this.canvas] : [k.idx === FN && icon("lock"), make("span", { class: "legend" }, k.short[this.layout])];
    const b = make("button", { type: "button", tabindex: "-1", "data-idx": k.idx, "data-key": k.id, title: k === SCREEN || k.short[this.layout] === k[this.layout] ? null : k[this.layout],
      class: "key" + (k === SCREEN ? " display" : k.shape === "iso-enter" ? " iso" : /^[A-Z]$/.test(k[this.layout]) ? " letter" : k.id === "space" ? " space" : ""),
      on: { click: () => { this.stop(k.idx); this.pick(k.idx); }, focus: () => this.stop(k.idx) } }, ...inside);
    for (const n of ["x", "y", "w", "h"]) b.style.setProperty("--" + n, k[n]);
    if (k.shape === "iso-enter") b.prepend(this.outline(k));
    this.all.set(k.idx, b);
    return b;
  }

  outline(k) {
    const { ciblePx, espacementPx, rayonPx } = this.app.tokens, pitch = ciblePx.commande, gap = espacementPx[0];
    const size = [k.w * pitch - gap, k.h * pitch - gap, 0.25 * pitch, pitch - gap, rayonPx.touche], svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", `0 0 ${size[0]} ${size[1]}`); svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("aria-hidden", "true");
    for (const [name, by] of [["face", 0.5], ["edge", 1], ["ring", -3]]) {
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("class", name); path.setAttribute("d", enter(size, by));
      svg.append(path);
    }
    return svg;
  }

  /* One key at a time can be reached with the Tab key; the arrows go from there. */
  stop(idx, focus) {
    this.focused = idx;
    for (const [other, b] of this.all) b.tabIndex = other === idx ? 0 : -1;
    if (focus) this.all.get(idx).focus();
  }

  move(e) {
    const from = this.keys.find((k) => k.idx === this.focused);
    const to = e.key === "Home" ? this.keys[0] : e.key === "End" ? this.keys[this.keys.length - 1] : /^Arrow/.test(e.key) ? beside(from, e.key, this.keys) : null;
    if (!to && !/^Arrow/.test(e.key)) return;
    e.preventDefault();
    if (to) this.stop(to.idx, true);
  }

  /* leds: {key number: "#rrggbb"}, or null when the lights are not what is being looked at. selected: a key number, or
     "screen". */
  show({ leds, selected }) {
    const sig = JSON.stringify([leds, selected, this.layout, this.app.lang]);
    if (sig === this.sig) return;
    this.sig = sig; this.leds = leds; this.selected = selected;
    for (const k of this.keys) {
      const b = this.all.get(k.idx), colour = leds && COLOUR.test(leds[k.idx] || "") ? leds[k.idx] : null;
      b.setAttribute("aria-pressed", k.idx === selected);
      b.toggleAttribute("data-painted", !!colour);
      if (colour) b.style.setProperty("--led", colour); else b.style.removeProperty("--led");
      b.setAttribute("aria-label", this.says(k, colour));
    }
  }

  says(k, colour) {
    if (k === SCREEN) return this.app.t("nav.screen");
    const key = k[this.layout];
    if (!this.leds) return key;
    if (!colour) return this.app.t("led.unset", { key });
    if (/^#0{6}$/.test(colour)) return this.app.t("led.off", { key });
    return this.app.t("led.painted", { key, colour: `${this.app.t("hue." + hue(colour))}, ${colour.slice(1).toUpperCase()}` });
  }

  name(idx) { const k = this.keys.find((x) => x.idx === idx); return k && k !== SCREEN ? k[this.layout] : ""; }

  /* The small screen shows the picture of the large preview, reduced: where it is, not how it looks. moving: the one that
     is being drawn on its canvas. */
  picture(url, moving) {
    this.canvas.hidden = !moving;
    this.image.hidden = !!moving || !url;
    if (url && this.image.src !== url) this.image.src = url;
  }
}
