// SPDX-License-Identifier: MIT
/* screen.js - the draft of the screen: the theme that is ready to be written, with the layers of the features in it (the
   standby clock), all of it in one write. The panel holds one at a time, and says which one it is and how it was prepared:
   the page remembers nothing about it, so it can be loaded again. Nothing here writes to the keyboard.

   Preparing takes a moment. One request at a time: what is asked meanwhile waits, and only the last wish is done. */

const FILES = ["home", "boot"];                            // chosen in the older interface: a theme does not take them with it yet

export class Screen {
  constructor(app) { Object.assign(this, { app, wish: null, last: null, running: null, error: null, mine: null, tried: new Map() }); }

  get layers() { return this.app.features.list.filter((def) => def.kind === "layer"); }
  state(id) { return (this.app.features.views.get(id) || {}).state || null; }

  /* What is ready: { item, theme, name, options, info, layers }, or null. Written since, it is still there: waits says no. */
  get ready() { return (this.state("theme") || {}).prepared || null; }
  get waits() { return !!this.ready && this.app.waits("theme"); }

  /* A layer that is in what is ready: { text, detail, picture }, its settings in words and the address of its picture. */
  layer(id) {
    const own = this.app.features.views.get(id), s = own && own.state;
    if (!s || !s.theme || !s.theme.ready) return null;
    const [view] = own.def.pictures;
    return Object.assign({ text: "", detail: "", picture: view ? `/api/features/${id}/picture?view=${view}` : null }, own.view.summary && own.view.summary(s.theme.settings));
  }

  /* The user's own files that are waiting too, and would not go with the theme: [{ id, name }]. */
  get others() { return FILES.filter((id) => this.app.waits(id)).map((id) => ({ id, name: ((this.state(id) || {}).data || {}).name || this.app.nameOf(id) })); }

  /* Its GIF went through, then something went wrong: it must not be sent again. */
  get gifSent() {
    const { job } = this.app.status || {}, { ready } = this;
    return !!(ready && ready.options.gif && job && job.item === ready.item && job.gif_sent && job.state !== "running" && job.state !== "done");
  }

  /* ---------------------------------------------------------------- what the user wants */
  /* Another theme, prepared like the one that was chosen here before it. The GIF is never in it unless it is asked for. */
  choose(id) {
    const { options } = this.app.def("theme"), { ready } = this, before = ready && ready.item === this.mine ? ready.options : {}, on = (this.state("theme") || {}).held;
    const first = { lang: (on || {}).lang || this.app.lang, boot: options.boot.default, keep_home: options.keep_home.default };
    return this.prepare(Object.assign({ id }, first, before, { gif: options.gif.default }));
  }

  /* The same theme, another way: lang, boot, gif, keep_home. What is on its way counts. */
  change(more) {
    const { ready } = this, base = this.running ? this.last : ready && Object.assign({ id: ready.theme }, ready.options);
    return base ? this.prepare(Object.assign({}, base, more)) : Promise.resolve();
  }

  /* Is a layer not the way it was prepared any more? */
  get stale() { return this.layers.some((def) => { const s = this.state(def.id); return !!s && this.old(s); }); }

  /* It went wrong: once more. */
  again() { return this.last ? this.prepare(this.last) : this.change({}); }

  /* ---------------------------------------------------------------- when a layer changes */
  /* The theme that is waiting goes with the settings of its layers: once they are others, it is prepared again. Once only
     for the same ones, whatever comes out of it. The older interface may be open too: what it prepared, it prepares again
     itself, unless the change was made here. Not during a long write: the keyboard leaves and comes back in the middle. */
  changed(def, now, before, mine) {
    if (def.kind !== "layer" || this.app.busy) return;
    if (before && before.theme && !now.theme) this.error = null;             // it was dropped, and what went wrong with it too
    const sig = JSON.stringify([now.plug, now.status === "absent", now.data]);
    if (!this.old(now) || !now.pending && !this.app.waits("theme") || sig === this.tried.get(def.id)) return;
    if (!mine && now.theme.item !== this.mine || !this.running && !this.ready) return;
    this.tried.set(def.id, sig);
    this.change({});
  }

  /* Was it prepared with other settings of this layer, or without them? Not to be said without a keyboard, nor before it
     has answered. */
  old({ theme, status, data, plug }) {
    if (!theme || plug == null || status === "reading") return false;
    const now = status === "absent" ? null : data, then = theme.settings;
    return !now || !then ? now !== then : Object.keys(now).some((k) => now[k] !== then[k]);
  }

  /* ---------------------------------------------------------------- preparing */
  prepare(wish) {
    this.wish = this.last = wish;
    if (!this.running) this.running = this.run().finally(() => { this.running = null; this.app.paint(); });
    this.app.paint();
    return this.running;
  }

  /* Before the theme is dropped: what is being prepared ends first, or it would come back a moment later. */
  async stop() { this.wish = null; await this.running; }

  /* Until what is ready is what the user wants: nothing on its way any more. */
  async settled() { do { await this.app.features.saved(); await this.running; } while (this.running); }

  async run() {
    while (this.wish) {
      const wish = this.wish;
      this.wish = this.error = null;
      try {
        await this.app.features.saved();                   // it is prepared with the settings the panel has
        if (this.wish) continue;                           // something else was chosen meanwhile
        this.mine = (await this.app.panel.post("/api/theme", wish)).id;
      } catch (e) { this.error = e.key; }
      if (this.error) this.app.features.repaint("theme");        // its options are the ones it had
      await Promise.all(["theme", ...this.layers.map((def) => def.id)].map((id) => this.app.features.fresh(id)));      // a change may come meanwhile too
    }
    this.app.now();
  }
}
