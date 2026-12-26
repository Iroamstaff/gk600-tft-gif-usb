// SPDX-License-Identifier: MIT
/* colour.js - a colour to choose: one that is ready, any other one in the browser's own window, or its code. Until the choice is
   made (the window is open, the code is half typed) it is only shown. */

import { icon, make, newId, note } from "/app/dom.js";
import { hue } from "/app/keyboard.js";

const CODE = /^#?([0-9a-f]{6}|[0-9a-f]{3})$/i, FULL = 6;

/* ff8547, #FF8547 or f84: always given back as #ff8547. null: not a colour. */
export function read(text) {
  const [, digits] = CODE.exec(text.trim()) || [];
  return digits ? "#" + (digits.length < FULL ? digits.replace(/./g, "$&$&") : digits).toLowerCase() : null;
}

export const BLACK = read("000");                          // a light that is turned off

/* What is drawn over it must be dark. */
const light = (hex) => [0.299, 0.587, 0.114].reduce((sum, part, i) => sum + part * parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16), 0) > 140;

export class Colour {
  /* t: words. offer: the ones that are ready. move(hex): the user is still choosing; done(hex): chosen. apart: a colour that has a
     button of its own somewhere else. el holds the colours, code the field, wrong what to say when the code is not one. */
  constructor(t, offer, { move, done, apart }) {
    Object.assign(this, { t, move, done, apart, hex: null });
    const name = newId("colour"), swatch = (input, ...more) => make("label", { class: "swatch" }, input, make("span", {}, icon("check"), ...more));
    this.ready = offer.map((hex) => {
      const input = make("input", { type: "radio", name, value: hex, on: { click: () => this.choose(hex) } }), el = swatch(input);       // the one in hand too: it is chosen again
      this.tint(el, hex);
      return { hex, input, el };
    });
    this.free = make("input", { type: "color", "t-label": "colour.other", on: { input: () => this.follow(this.free.value), change: () => this.choose(this.free.value) } });
    this.other = swatch(this.free, icon("plus"));
    this.el = make("div", { class: "swatches" }, make("div", { role: "radiogroup", "t-label": "colour.ready" }, this.ready.map(({ el }) => el)), this.other);
    this.wrong = note("warning", { t: "colour.wrong" });
    this.wrong.id = newId("code");
    this.code = make("input", { type: "text", class: "code", maxlength: "7", spellcheck: "false", autocomplete: "off", "t-label": "colour.code", "aria-describedby": this.wrong.id,
      on: { input: () => this.typed(), change: () => this.entered() } });
    this.bad(false);
  }

  tint(el, hex) {
    el.style.setProperty("--colour", hex);
    el.toggleAttribute("data-light", light(hex));
  }

  bad(on) { this.wrong.hidden = !on; this.code.setAttribute("aria-invalid", on); }

  typed() {
    const text = this.code.value.trim(), hex = read(text);
    if (!hex || text.length < FULL) return;                // three digits are enough, once the user is done with the field
    this.bad(false);
    this.follow(hex);
  }

  entered() {
    const hex = read(this.code.value);
    this.bad(!hex);
    if (!hex) return;
    this.code.value = hex.toUpperCase();
    this.choose(hex);
  }

  follow(hex) { this.show(hex); this.move(hex); }
  choose(hex) { this.show(hex); this.done(hex); }

  show(hex) {
    const { code } = this, another = hex !== this.hex;
    if (another) {
      this.hex = hex;
      const ready = this.ready.some((one) => one.hex === hex), other = !ready && hex !== this.apart;
      for (const one of this.ready) one.input.checked = one.hex === hex;
      this.other.toggleAttribute("data-on", other);
      if (other) this.tint(this.other, hex); else this.other.style.removeProperty("--colour");
      this.free.value = hex;
      this.bad(false);
    }
    // what the user is typing is left alone, and what is wrong until it is put right
    if (another ? read(code.value) !== hex : code !== document.activeElement && this.wrong.hidden) code.value = hex.toUpperCase();
  }

  /* The colours have names, for those who hear them. */
  speak() {
    for (const { hex, input } of this.ready) input.setAttribute("aria-label", `${this.t("hue." + hue(hex))}, ${hex.slice(1).toUpperCase()}`);
  }
}
