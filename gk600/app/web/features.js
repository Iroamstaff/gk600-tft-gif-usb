// SPDX-License-Identifier: MIT
/* features.js - puts the features of gk600/features/ in a page, whatever that page looks like.

   A view is a module with two functions: mount(el, ctx), called once, and update(state), called each time something
   about its feature changes. gk600/features/README.md says what ctx and state hold. A feature without a view.js gets
   the form drawn from its settings (form.js).

   The page is the host. It gives:
     get(path), post(path, body)     requests to the panel; an error has .key (its code) and .detail
     lang()                          "fr" or "en"
     text(key), error(e)             the page's own words, and its sentence for an error
     why()                           "" when the keyboard can be talked to, or the reason why it cannot
     changed(def, state, before, mine)   the server has just said where a feature stands (before: null the first time);
                                     mine: it answers something this page did
     view(def)                       optional: the view of a feature, when it is not view.js or the form of form.js
     done(def, verb, ok)             optional: an exchange with the keyboard is over
     send(path, file)                optional: a file of the user to the panel. A page without it, the older one, has tabs of its
                                     own for what is prepared from files (kind "media") and for what only has a view4.js: it
                                     does not get them

   Nothing about a feature is decided here: a change goes to the panel at once, and what the views show is what the
   panel answers. */

import { form } from "/app/form.js";

const STARTING_MS = 2500;            // a keyboard that has just been plugged in needs a moment
const TRIES = 3, AGAIN_MS = 3000;    // a read that failed: it may still be playing its boot animation

export class Features {
  constructor(host) {
    this.host = host;
    this.list = [];                  // what each feature is (feature.json and its words), in order
    this.states = {};                // id -> where it stands, for every part of the panel, without its data
    this.views = new Map();          // id -> the ones that are on the page
    this.plug = null;                // the number of the keyboard on the cable
  }

  async load() {
    this.list = (await this.host.get("/api/features")).features.filter((def) => this.host.send || (def.kind !== "media" && (def.view || !def.view4)));
    return this.list;
  }

  /* ---------------------------------------------------------------- words */
  t(def, key, params) {
    const words = def.texts[this.host.lang()] || {};
    let s = key in words ? words[key] : key in def.texts.en ? def.texts.en[key] : this.host.text(key);
    for (const [name, value] of Object.entries(params || {})) s = s.split("{" + name + "}").join(value);
    return s;
  }

  sentence(def, e) {
    const key = "e_" + (e.key || "failed");
    return key in def.texts.en ? this.t(def, key) : this.host.error(e);
  }

  applyLang() {
    for (const v of this.views.values()) { this.fill(v); this.paint(v); }
  }

  fill(v) {
    for (const place of v.places) for (const e of place.querySelectorAll("[data-w]")) e.textContent = this.t(v.def, e.dataset.w);
  }

  /* ---------------------------------------------------------------- views */
  /* more: what the page adds to ctx (elements in it are other places the view draws in). def: what has no folder yet. */
  async mount(id, el, more = {}, def = this.list.find((d) => d.id === id)) {
    const v = { id, def, el, view: null, state: null, known: null, rev: null, busy: false, message: null, ok: null,
                sig: "", queued: null, saving: null, asked: 0, tries: 0, notBefore: 0, seen: false,
                places: [el, ...Object.values(more).filter((x) => x instanceof Element)] };
    try {
      v.view = await (this.host.view ? this.host.view(def) : def.view ? import(def.view) : form());
      v.view.mount(el, Object.assign(this.ctx(v), more));
      this.views.set(id, v);
      this.fill(v);
    } catch (e) {                                          // this one only: the rest of the page goes on
      console.error("feature " + id, e);
      el.textContent = this.host.text("e_internal");
      return;
    }
    await this.refresh(id);
  }

  ctx(v) {
    const api = "/api/features/" + v.id;
    return {
      def: v.def,
      t: (key, params) => this.t(v.def, key, params),
      has: (key) => key in v.def.texts.en,
      sentence: (code) => this.sentence(v.def, { key: code }),
      draft: (data) => this.draft(v, data),
      send: (again) => this.exchange(v, "send", { again: again === true }, "sending", () => "sent_ok"),
      read: (keep) => this.read(v, keep === true),
      drop: () => this.drop(v),
      act: (action) => this.exchange(v, "act", { action }, "sending", () => null),
      choose: (file) => this.choose(v, file),
      prepare: (options) => this.exchange(v, "prepare", options, "preparing", () => null),
      picture: async (name) => URL.createObjectURL(await this.host.get(`${api}/picture?view=${encodeURIComponent(name)}`)),
    };
  }

  paint(v) {
    if (!v.state) return;
    const why = this.host.why();
    const state = Object.assign({}, v.state, { ready: !why && !v.busy, why: v.busy ? "" : why, busy: v.busy,
      here: this.here(v), message: v.message ? v.message() : "", ok: v.ok, lang: this.host.lang() });
    const sig = JSON.stringify(state);
    if (sig === v.sig) return;
    v.sig = sig;
    try { v.view.update(state); } catch (e) { console.error("feature " + v.id, e); }
  }

  /* Is what the page knows of it about the keyboard on the cable? Not for a moment, after this one left or another one came. */
  here(v) { const kb = this.last && this.last.keyboard; return !!kb && !!v.state && kb.plug === v.state.plug; }

  /* Shown again although the panel said nothing new: a change of the user that came to nothing. */
  repaint(id) { const v = this.views.get(id); if (v) { v.sig = ""; this.paint(v); } }

  say(v, message, ok) { v.message = message; v.ok = ok == null ? null : ok; this.paint(v); }

  got(v, state, mine = false) {
    if (v.queued) return;                                  // the user has already changed something else
    const before = v.known;
    v.state = v.known = this.states[v.id] = state;
    v.rev = state.rev;
    if (!state.unread) { v.seen = true; v.tries = 0; }
    this.paint(v);
    this.host.changed(v.def, state, before, mine);
  }

  /* ---------------------------------------------------------------- what the page tells */
  update(status) {
    if (status !== this.last) {
      this.last = status;
      const plug = status.keyboard ? status.keyboard.plug : null;
      if (plug !== null && plug !== this.plug) {           // another keyboard, or the same one plugged in again
        for (const v of this.views.values()) { v.tries = 0; v.notBefore = this.plug === null ? 0 : performance.now() + STARTING_MS; }
        this.plug = plug;
      }
      this.states = Object.assign({}, status.features);
      for (const v of this.views.values()) if (this.states[v.id] && this.states[v.id].rev !== v.rev) this.refresh(v.id);
    }
    for (const v of this.views.values()) { this.paint(v); this.ensure(v); }
  }

  show(id) { const v = this.views.get(id); if (v) this.ensure(v); }
  /* Somebody needs it, wherever its own view is: the macros, for a key. */
  look(id) { const v = this.views.get(id); if (v) this.ensure(v, true); }

  async refresh(id) {
    const v = this.views.get(id);
    if (!v || v.loading || v.saving) return;
    const mine = ++v.asked;
    v.loading = this.host.get("/api/features/" + id).then(({ state }) => {
      if (mine === v.asked) this.got(v, state);            // something newer was asked meanwhile: this answer is too old
    }).catch(() => { /* the next status */ });
    await v.loading;
    v.loading = null;
    this.ensure(v);
  }

  /* What the panel says now, not what it was already answering when this was asked. */
  async fresh(id) {
    const v = this.views.get(id);
    while (v && (v.loading || v.saving)) await (v.saving || v.loading);
    await this.refresh(id);
  }

  /* A block of the keyboard's memory is read when somebody looks at it, not before; and again after a write that went wrong:
     nobody knows what is there then. What was changed and not sent yet stays, and is compared with what was read. */
  ensure(v, seen = !!v.el.offsetParent) {
    const s = v.state, now = performance.now();
    if (!s || v.def.kind !== "block" || !s.unread || !s.readable || v.busy || this.host.why() || document.hidden
        || !seen || v.tries >= TRIES || now < v.notBefore) return;
    v.tries += 1; v.notBefore = now + AGAIN_MS;
    this.read(v, true, v.ok === false && s.pending);
  }

  /* Asked by the page: read again what was already shown once, if the keyboard left in between. */
  async need(id) {
    const v = this.views.get(id);
    if (v && v.seen && v.state.unread && !v.state.pending && !this.host.why()) await this.read(v, true);
  }

  /* Asked by the page: a profile was opened, its settings are now changes not sent yet. */
  propose(id, data) {
    const v = this.views.get(id);
    if (v) this.draft(v, Object.assign({}, v.state.data, Object.fromEntries(Object.entries(data).filter(([k]) => k in v.def.settings))));
  }

  /* ---------------------------------------------------------------- what a view asks */
  drop(v) { return this.exchange(v, "draft", { data: null }, null, () => null); }
  read(v, keep, quiet) { return this.exchange(v, "read", { keep }, "reading", (s) => (s.readable ? "read_ok" : "read_unsupported"), quiet); }

  draft(v, data) {
    v.state = Object.assign({}, v.state, { data, pending: true });         // shown at once; the panel says the rest
    this.say(v, null);
    v.queued = { data };
    if (!v.saving) v.saving = this.save(v);
    return v.saving;
  }

  async save(v) {                                          // one request at a time, always the latest change
    while (v.queued) {
      const body = v.queued;
      let state = null;
      v.asked += 1;
      try { state = (await this.host.post(`/api/features/${v.id}/draft`, body)).state; }
      catch (e) { this.say(v, () => this.sentence(v.def, e), false); }
      if (v.queued === body) { v.queued = null; if (state) this.got(v, state, true); }
    }
    v.saving = null;
  }

  /* A file of the user: the panel reads it and gets it ready, the way the last one was. When it cannot be read, what was
     ready stays. */
  async choose(v, file) {
    if (v.busy || !file) return false;
    const options = Object.entries((v.state.prepared || {}).options || {}).map(([k, on]) => `&${k}=${Number(on)}`).join("");
    let error = null;
    v.busy = true;
    this.say(v, () => this.t(v.def, "preparing"));
    try { await this.host.send(`/api/file?kind=${v.id}${options}`, file); } catch (e) { error = e; }
    v.busy = false;
    this.say(v, error && (() => this.sentence(v.def, error)), error ? false : null);
    await this.fresh(v.id);
    if (this.host.done) this.host.done(v.def, "choose", !error);
    return !error;
  }

  /* Until the panel has every change the user made. */
  async saved() { for (const v of this.views.values()) while (v.saving) await v.saving; }

  /* quiet: what was being said stays, the reason why the last write failed for instance, as long as something still waits. */
  async exchange(v, verb, body, doing, done, quiet = false) {
    if (v.busy) return false;
    v.busy = true;
    if (quiet) this.paint(v); else this.say(v, doing && (() => this.t(v.def, doing)));
    try {
      if (v.saving) await v.saving;
      v.asked += 1;
      const state = (await this.host.post(`/api/features/${v.id}/${verb}`, body)).state, key = done(state);
      v.asked += 1;                                        // whatever was asked meanwhile is older, even if it is answered later
      v.busy = false;
      if (!quiet || !state.pending) { v.message = key ? () => this.t(v.def, key) : null; v.ok = key ? key !== "read_unsupported" || null : null; }
      this.got(v, state, true);
      if (this.host.done) this.host.done(v.def, verb, true);
      return true;
    } catch (e) {
      v.busy = false;
      this.say(v, () => this.sentence(v.def, e), false);
      this.refresh(v.id);
      if (this.host.done) this.host.done(v.def, verb, false);
      return false;
    }
  }
}
