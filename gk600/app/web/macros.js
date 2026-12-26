// SPDX-License-Identifier: MIT
/* macros.js - the macros of the keyboard, for everybody in the page: what is in each slot, which keys play it, how much room they take, and the
   way from a key to the place where they are made (sequences.js), and back. What they are is said in gk600/features/macros; what is in them and
   what the user changed is the panel's: nothing of it is kept here. */

import { sign } from "/app/actions.js";
import { sure } from "/app/modes.js";
import { events } from "/app/steps.js";

const ID = "macros", LAYERS = "keys";                      // the feature, and the group of the two layers of the keys
const RETRY_MS = 1500, WAIT_MS = 50;

/* How much room a table takes. The panel counts, in bytes, one question at a time. told(): it has answered; whoever still needs to know
   about another table asks then. */
class Scale {
  constructor(app, told) { Object.assign(this, { app, told, asking: false, lost: false, known: {} }); }

  /* What is known of a table, for now: { used, capacity, packets, most, over }. No number (used: null) as long as the panel has not answered;
     lost: it could not, and it is asked again. over: how many bytes too many, or 0. */
  of(macros) {
    const steps = macros.map((m) => m && m.steps), now = JSON.stringify(steps), { known } = this, { macro_capacity: capacity, macro_packets: most, packet } = this.app.catalogue;
    if (now !== known.of) this.ask(now, steps);
    const used = now === known.of ? known.used : null;
    return { used, capacity, packets: used === null ? null : Math.ceil(used / packet) + 1, most, over: Math.max(0, used - capacity), lost: used === null && this.lost };
  }

  async ask(now, steps) {
    if (this.asking) return;
    this.asking = true;
    try {
      const { bytes } = await this.app.panel.post("/api/config/bytes", { macros: steps.map((s) => s && { steps: s }) });
      Object.assign(this, { known: { of: now, used: bytes.used }, lost: false });
    } catch (e) {
      this.lost = true;
      this.told();
      await new Promise((again) => setTimeout(again, RETRY_MS));
    }
    this.asking = false;
    this.told();
  }
}

export class Macros {
  constructor(app) { Object.assign(this, { app, from: null, back: null, scale: new Scale(app, () => app.features.repaint(ID)) }); }

  get view() { return this.app.features.views.get(ID); }
  get state() { return (this.view || {}).state || null; }
  /* What is in the slots is known: read from this keyboard, or being changed. */
  get known() { const { view, state } = this; return !!state && (state.pending || !state.unread && this.app.features.here(view)); }
  get readable() { return !this.state || this.state.readable; }
  get slots() { return Array.from({ length: this.app.catalogue.macro_slots }, (_, i) => this.at(i)); }
  /* They take more room than the keyboard has: nothing that waits can go. */
  get full() { return !!this.state && this.state.error === "too_long"; }
  /* Another text as soon as something above has changed. */
  get sig() { const { state, view } = this; return [state && state.rev, view && view.busy, this.back]; }

  /* Somebody needs them: they are read from the keyboard if nobody did yet, and what is waiting stays. */
  look() { this.app.features.look(ID); }

  /* A number that a slot can have. A table that came from somewhere else may have too many: they are shown, and refused. */
  has(index) { return index >= 0 && index < Math.max(this.app.catalogue.macro_slots, this.known ? this.state.data.macros.length : 0); }

  /* A slot: its number, as it is shown, the name of its macro, or "", and how many events there are in it (size). empty: there is no macro.
     waits: the keyboard does not have it like this yet. As long as nobody knows, there is only the number. */
  at(index) {
    const { state, known } = this, number = String(index + 1).padStart(2, "0"), slot = (data) => ((data || {}).macros || [])[index];
    if (!known) return { index, number, name: "", size: 0, empty: false, waits: false };
    const steps = (m) => (m && m.steps) || [], now = slot(state.data), size = events(steps(now));
    return { index, number, name: this.named(now, index), size, empty: !steps(now).length, waits: state.pending && (!state.held || JSON.stringify(steps(now)) !== JSON.stringify(steps(slot(state.held)))) };
  }

  /* The name of a macro, or "": the panel calls "Macro 3" the one that nobody named in the slot 03. */
  named(m, index) { return m && m.name !== this.unnamed(index) ? m.name : ""; }
  unnamed(index) { return `Macro ${index + 1}`; }

  /* The firmware plays what it finds in a slot without looking whether there is a macro (Frieren V1.17: an empty one restarts the keyboard,
     or plays the others): null when the keyboard has one there, as it is shown, or when nobody knows; otherwise the slot. */
  lacks(a) {
    const slot = a && a.type === "macro" && this.known ? this.at(a.index) : null;
    return slot && (slot.empty || slot.waits) ? slot : null;
  }

  /* ---------------------------------------------------------------- the keys that play them */
  get layers() { return this.app.features.list.filter((def) => def.group === LAYERS); }

  /* of: slot -> the keys that play it, { layer, key, name, held, now }: in the keyboard (held), once what waits is sent (now), or both.
     unsure: the layers (features) whose keys nobody could read in this keyboard: some of them may play any slot. */
  get users() {
    const of = new Map(), unsure = [], { features, names } = this.app;
    for (const def of this.layers) {
      const v = features.views.get(def.id), s = v && v.state, keys = new Map();
      if (!s || s.unread || !features.here(v)) unsure.push(def);
      for (const [when, data] of s ? [["held", s.held], ["now", s.data]] : [])
        for (const [key, a] of Object.entries((data || {}).actions || {})) if (a.type === "macro") {
          const id = `${key} ${a.index}`, one = keys.get(id) || { slot: a.index, layer: def.id, key: Number(key), name: names.combo(def, Number(key)), held: false, now: false };
          keys.set(id, Object.assign(one, { [when]: true }));
        }
      for (const one of keys.values()) of.set(one.slot, (of.get(one.slot) || []).concat(one));
    }
    return { of, unsure };
  }

  /* Both layers are read too, when somebody wonders who plays what. */
  lookAtKeys() { for (const def of this.layers) this.app.features.look(def.id); }

  /* The same, and it is waited for: before a macro is taken away. A layer that cannot be read stays among the ones nobody is sure of. */
  async keysRead() {
    const { features } = this.app;
    for (const def of this.layers) {
      const v = features.views.get(def.id);
      while (v && v.busy) await new Promise((again) => setTimeout(again, WAIT_MS));
      if (v && v.state && v.state.unread && v.state.readable && !this.app.why()) await features.read(v, true);
    }
  }

  /* ---------------------------------------------------------------- from a key, and back */
  /* Opens the place where they are made. index: the slot to open there. from: the key that this is for, { layer, key, action }. */
  edit(index, from = null) {
    const { app } = this, { keyboard } = app.status || {};
    app.go(["macros", ...(index == null ? [] : [this.at(index).number])]);                      // coming from anywhere else, the key is forgotten
    this.from = from && Object.assign({}, from, { name: app.names.combo(this.layers.find((def) => def.id === from.layer), from.key), plug: keyboard ? keyboard.plug : null, layout: app.layout });
    app.paint();
    app.places.macros.focus();
  }

  /* What that key does now. */
  get does() { const { from } = this, v = from && this.app.features.views.get(from.layer); return v && v.state ? v.state.data.actions[from.key] : null; }

  /* What happened to that key since: "" nothing; its layer is not known now ("unread"); another keyboard, another layout, another action. */
  get differs() {
    const { app, from } = this, { features } = app, v = features.views.get(from.layer), { keyboard } = app.status || {};
    if (!v || !v.state || !sure(v.state, features.here(v))) return "unread";
    if (!keyboard || keyboard.plug !== from.plug) return "plug";
    if (app.layout !== from.layout) return "layout";
    return sign(this.does) === sign(from.action) ? "" : "action";
  }

  /* Back to the key. index: the slot it plays from now on, the way it played another one before; null: nothing changes. It is one change that
     waits in its layer: nothing goes to the keyboard. */
  give(index = null) {
    const { app, from } = this, { layer, key } = from, { keys } = app.places.editor.groups;
    if (index !== null) {
      const { data } = app.features.views.get(layer).state, now = this.does, { mode = 0, count = 1 } = now && now.type === "macro" ? now : {};
      keys.change(layer, { ...data, actions: { ...data.actions, [key]: { type: "macro", index, mode, count } } });
    }
    this.back = `${layer}/${key}`;
    this.toKey(layer, key);
    app.say(index === null ? from.name : `${from.name}, ${app.names.line(this.does)}`);
  }

  /* A key of a layer, in the editor, and the focus on it. */
  toKey(layer, key) {
    const { editor } = this.app.places;
    this.app.go(["editor", "keys", layer, String(key)]);
    if (editor.keyboard.name(key)) { editor.keyboard.stop(key, true); editor.open(document.activeElement); }          // unless this layout does not have it
  }

  /* The key that is shown is the one the user has just come back to. */
  came(layer, key) {
    const [there, one] = (this.back || "").split("/");
    if (there === layer && one !== String(key)) this.back = null;
    return this.back === `${layer}/${key}`;
  }
}
