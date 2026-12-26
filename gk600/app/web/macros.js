// SPDX-License-Identifier: MIT
/* macros.js - the macros of the keyboard, for whoever gives one to a key: what is in each slot, and the way to the place where they are made.

   They have no folder of their own yet. The panel already says where they stand (GET /api/features/macros): PART, mount() and update() make a
   view of that for this page, and go away the day they have one. Their editor is still in the older interface: edit() is the one place to
   change once it is here. */

import { make } from "/app/dom.js";

const PART = { id: "macros", kind: "block", group: "macros", view4: "/app/macros.js", texts: { fr: {}, en: {} } };
const PAUSE = "delay", SHORTEST = 10, UNNAMED = /^Macro \d+$/;                              // the name the panel gives to a macro nobody named

export function mount() { }
export function update() { }

/* What is pressed and released, pauses aside. */
const gestures = (m) => ((m && m.steps) || []).filter((s) => s.t !== PAUSE);
const same = (a, b) => JSON.stringify(gestures(a)) === JSON.stringify(gestures(b));

/* The steps as the keyboard gives them back: a pause after each one, and never two in a row. */
function played(m) {
  const out = [];
  for (const s of (m && m.steps) || []) {
    const pause = out.length && out[out.length - 1][0] === PAUSE;
    if (s.t !== PAUSE) { if (out.length && !pause) out.push([PAUSE, SHORTEST]); out.push([s.t, s.code ?? s.button ?? s.bytes]); }
    else if (pause) out[out.length - 1][1] += Math.max(SHORTEST, s.ms);
    else out.push([PAUSE, Math.max(SHORTEST, s.ms)]);
  }
  if (out.length && out[out.length - 1][0] !== PAUSE) out.push([PAUSE, SHORTEST]);
  return JSON.stringify(out);
}

export class Macros {
  constructor(app) { Object.assign(this, { app, sent: [], asked: null, named: null }); }

  async mount() { if (!this.view) await this.app.features.mount(PART.id, make("div"), {}, PART); }

  get view() { return this.app.features.views.get(PART.id); }
  get state() { return (this.view || {}).state || null; }
  /* What is in the slots is known: read from this keyboard, or being changed. */
  get known() { const { view, state } = this; return !!state && (state.pending || !state.unread && this.app.features.here(view)); }
  get readable() { return !this.state || this.state.readable; }
  get slots() { return Array.from({ length: this.app.catalogue.macro_slots }, (_, i) => this.at(i)); }
  /* Another text as soon as something above has changed. */
  get sig() { const { state, view } = this; return [state && state.rev, view && view.busy, this.named]; }

  /* Somebody is looking at one: they are read from the keyboard if nobody did yet, and what is waiting stays. The keyboard does not keep
     their names: the panel is asked for the ones it sent last. */
  look() {
    const { state, app } = this, rev = state && state.rev;
    if (!state) return;
    app.features.look(PART.id);
    if (!this.known || rev === this.asked) return;
    this.asked = rev;
    app.panel.get("/api/config/cached").then(({ config }) => { this.sent = (config.macros || {}).macros || []; this.named = rev; app.paint(); }, () => { /* without their names */ });
  }

  /* A slot: its number, as it is shown, the name of its macro, or "", and how many events there are in it (size). empty: there is no macro.
     waits: the keyboard does not have it like this yet. As long as nobody knows, there is only the number. */
  at(index) {
    const { state, known } = this, number = String(index + 1).padStart(2, "0"), slot = (data) => ((data || {}).macros || [])[index];
    if (!known) return { index, number, name: "", size: 0, empty: false, waits: false };
    const now = slot(state.data), sent = this.sent[index], names = [now, same(sent, now) && sent].map((m) => (m && m.name) || "");
    return { index, number, name: names.find((n) => n && !UNNAMED.test(n)) || "", size: gestures(now).length, empty: !((now && now.steps) || []).length,
      waits: state.pending && (!state.held || played(now) !== played(slot(state.held))) };
  }

  /* The firmware plays what it finds in a slot without looking whether there is a macro (Frieren V1.17: an empty one restarts the keyboard,
     or plays the others): null when the keyboard has one there, as it is shown, or when nobody knows; otherwise the slot. */
  lacks(a) {
    const slot = a && a.type === "macro" && this.known ? this.at(a.index) : null;
    return slot && (slot.empty || slot.waits) ? slot : null;
  }

  /* Where they are made. index: the slot to open there, once their editor is here. The layer and the key stay chosen in the editor:
     go(["editor", "keys"]) comes back to them. */
  edit(index) { this.app.go(["macros", ...(index == null ? [] : [this.at(index).number])]); }
}
