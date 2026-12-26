// SPDX-License-Identifier: MIT
/* screen.js - the draft of the screen: everything one write puts on it, the theme, the user's own home picture and boot
   animation, the layers of the features (the standby clock). The panel puts it together (gk600/app/draft.py), holds one at a
   time, and says what is in it and how it was wished: the page remembers nothing about it, so it can be loaded again. Nothing
   here writes to the keyboard.

   A wish: { theme, lang, gif, home, boot }. home and boot: "theme", "file" (the user's, that waits) or "kept" (what the
   keyboard has). theme: null when none is chosen: the menus the keyboard has are written again.

   Preparing takes a moment. One request at a time: what is asked meanwhile waits, and only the last wish is done. */

const FILES = ["home", "boot"];

export class Screen {
  constructor(app) { Object.assign(this, { app, next: null, last: null, running: null, dropping: false, error: null, tried: new Map() }); }

  /* The features that go in a write of the screen, and among them the ones that are a layer of it. */
  get parts() { return this.app.features.list.filter((def) => def.needs.includes("screen.write")); }
  get layers() { return this.parts.filter((def) => def.kind === "layer"); }
  state(id) { return (this.app.features.views.get(id) || {}).state || null; }

  /* What is ready: { item, name, theme, parts, included, files, options, info, layers, wish, device, sent, whole }, or null. Once
     it is on the keyboard it is still there: waits says no. whole: false when the older interface made it. */
  get ready() { return (this.state("theme") || {}).prepared || null; }
  get waits() { const { ready, app } = this; return !!ready && !ready.sent && ready.included.some((id) => app.waits(id)); }

  /* Is there something to look at, ready or not? A file may have been chosen in the other interface. A layer that was changed
     needs a theme to be drawn: the one of the draft, or the one the keyboard has. */
  get wanted() {
    const { app } = this;
    return this.waits || FILES.some((id) => app.waits(id)) || this.layers.some((def) => app.waits(def.id) && this.drawable(def.id));
  }

  drawable(id) { const { known, status } = this.state(id) || {}; return !!known && known.has && status !== "absent"; }

  /* What the next one starts from: the one on its way, or the one that waits. Nothing waits: the screen as it is. */
  get wish() {
    if (this.running) return this.last;
    if (this.waits) return this.ready.wish;
    return { theme: null, lang: ((this.state("theme") || {}).held || {}).lang || this.app.lang, gif: false, home: "kept", boot: "kept" };
  }

  /* A layer that is in what is ready: { text, detail, picture }, its settings in words and the address of its picture. */
  layer(id) {
    const own = this.app.features.views.get(id), s = own && own.state;
    if (!s || !s.theme || !s.theme.ready) return null;
    const [view] = own.def.pictures;
    return Object.assign({ text: "", detail: "", picture: view ? `/api/features/${id}/picture?view=${view}` : null }, own.view.summary && own.view.summary(s.theme.settings));
  }

  /* Its GIF went through, then something went wrong: it must not be sent again. */
  get gifSent() {
    const { job } = this.app.status || {}, { ready } = this;
    return !!(ready && ready.options.gif && job && job.item === ready.item && job.gif_sent && job.state !== "running" && job.state !== "done");
  }

  /* ---------------------------------------------------------------- what the user wants */
  /* Another theme, prepared like the last one that was chosen here. What he has of his own stays, and the GIF is never in it
     unless it is asked for. */
  choose(id) {
    const now = this.wish, like = now.theme ? now : this.last && this.last.theme ? this.last : {};
    const from = (part) => (now[part] === "file" ? "file" : like[part] === "kept" ? "kept" : "theme");
    return this.change({ theme: id, gif: false, home: from("home"), boot: from("boot") });
  }

  /* The same one, with something else in it. */
  change(more) {
    const wish = Object.assign({}, this.wish);
    if (!this.running) for (const id of FILES) if (this.app.waits(id)) wish[id] = "file";        // chosen in the other interface, maybe
    return this.prepare(Object.assign(wish, more));
  }

  /* The user has just chosen a file of his own. When the draft already had one, the panel has put this one in its place. */
  own(id) { return this.wish[id] === "file" ? this.app.now() : this.change({ [id]: "file" }); }

  /* The same, with a file of the gallery: the panel has just put it where his own would be. The GIF goes alone, it is in no draft. */
  async loaded(id) {
    await this.fresh(id);
    if (FILES.includes(id)) this.own(id);
  }

  /* What the panel says of a part of the screen, now. */
  fresh(id) { return this.app.features.fresh(id); }

  /* Is what is ready not what a write should hold any more: a file that waits and is not in it, a layer that was set another way, or
     another keyboard, when it holds what the last one had? */
  get stale() {
    const { app, ready } = this;
    return !ready || FILES.some((id) => app.waits(id) && !ready.files[id]) || !!ready.device && ready.device !== this.state("theme").device
      || this.layers.some((def) => { const s = this.state(def.id); return !!s && this.old(s); });
  }

  /* It went wrong: once more. */
  again() { return this.last ? this.prepare(this.last) : this.change({}); }

  /* ---------------------------------------------------------------- when a layer changes */
  /* What waits goes with the settings of its layers: once they are others, it is prepared again. Once only for the same ones,
     whatever comes out of it. The older interface may be open too: what it prepared, it prepares again itself, unless the change
     was made here. Not during a long write: the keyboard leaves and comes back in the middle. */
  changed(def, now, before, mine) {
    if (def.kind !== "layer" || this.app.busy || this.dropping) return;
    if (before && before.theme && !now.theme) this.error = null;             // it was dropped, and what went wrong with it too
    const sig = JSON.stringify([now.plug, now.status === "absent", now.data]), { ready } = this;
    if (!this.old(now) || !now.pending && !this.waits || sig === this.tried.get(def.id)) return;
    if (!mine && !(ready && ready.whole) || !this.running && !ready && !this.drawable(def.id)) return;
    this.tried.set(def.id, sig);
    this.change({});
  }

  /* Was it prepared with other settings of this layer, or without them? Not to be said without a keyboard, nor before it
     has answered. Without a theme of its own, the draft leaves alone a layer nobody changed, or that this keyboard cannot
     have. */
  old({ theme, status, data, plug, pending, known }) {
    if (plug == null || status === "reading") return false;
    const now = status === "absent" ? null : data, then = theme ? theme.settings : null;
    if (!(this.ready && this.ready.theme) && !(now && then)) return !!now && pending && !!known && known.has;
    return !now || !then ? now !== then : Object.keys(now).some((k) => now[k] !== then[k]);
  }

  /* ---------------------------------------------------------------- preparing */
  prepare(wish) {
    this.next = this.last = wish;
    if (!this.running) this.running = this.run().finally(() => { this.running = null; this.app.paint(); });
    this.app.paint();
    return this.running;
  }

  /* Before something is dropped: what is being prepared ends first, or it would come back a moment later. */
  async stop() { this.next = null; await this.running; }

  /* Nothing of it waits any more, all of it at once: the theme, the user's files, the layers that were changed. His files stay ready. */
  async drop() {
    const { app } = this;
    await app.features.saved();
    await this.stop();
    this.dropping = true;                                  // its parts answer one after the other: a clock without its theme does not bring it back
    try { await app.panel.post("/api/screen/drop"); this.error = null; this.tried.clear(); } catch (e) { app.say(app.sentence(e.key)); }
    await Promise.all(this.parts.map((def) => app.features.fresh(def.id)));
    this.dropping = false;
    await app.now();
  }

  /* Until what is ready is what the user wants: nothing on its way any more. */
  async settled() { do { await this.app.features.saved(); await this.running; } while (this.running); }

  async run() {
    while (this.next) {
      const wish = this.next;
      this.next = this.error = null;
      try {
        await this.app.features.saved();                   // it is prepared with the settings the panel has
        if (this.next) continue;                           // something else was chosen meanwhile
        await this.app.panel.post("/api/screen", wish);
      } catch (e) { this.error = e.key; }
      if (this.error) for (const { id } of this.parts) this.app.features.repaint(id);        // their choices are the ones they had
      await Promise.all(this.parts.map((def) => this.app.features.fresh(def.id)));      // a change may come meanwhile too
      // the answer of a layer may have come before the one that says what is ready: looked at again now that both are there
      for (const def of this.layers) if (this.state(def.id)) this.changed(def, this.state(def.id), null, false);
    }
    this.app.now();
  }
}
