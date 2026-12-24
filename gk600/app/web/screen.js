// SPDX-License-Identifier: MIT
/* screen.js - the theme that is ready to be written, with the layers of the features in it (the standby clock). The
   panel holds one at a time, and says with each layer which one it is and how it was prepared (state.theme): the page
   remembers nothing about it, so it can be loaded again. Nothing here writes to the keyboard.

   Preparing takes a moment. One request at a time: what is asked meanwhile waits, and only the last wish is done. */

const HOW = ["lang", "boot", "gif", "keep_home"];

export class Screen {
  constructor(app) { Object.assign(this, { app, wish: null, running: null, error: null, mine: null, tried: new Map() }); }

  get layers() { return this.app.features.list.filter((def) => def.kind === "layer"); }

  /* { item, theme, name, lang, boot, gif, keep_home }, or null when none is ready. */
  get theme() {
    for (const { id } of this.layers) {
      const v = this.app.features.views.get(id);
      if (v && v.state && v.state.theme) return v.state.theme;
    }
    return null;
  }

  /* Another theme, prepared like the one before it. The first time: its own boot animation, and the GIF left alone. */
  choose(id) {
    const { status, lang } = this.app;
    return this.prepare(this.how(this.theme || { lang: (status.theme || {}).lang || lang, boot: true, gif: false, keep_home: false }, id));
  }

  how(theme, id) { return Object.assign(Object.fromEntries(HOW.map((k) => [k, theme[k]])), { id }); }

  /* The theme that is waiting goes with the settings of its layers: once they are others, it is prepared again. Once only
     for the same ones, whatever comes out of it. The older interface may be open too: what it prepared, it prepares again
     itself, unless the change was made here. */
  changed(def, now, before, mine) {
    if (def.kind !== "layer") return;
    if (before && before.theme && !now.theme) this.error = null;             // it was dropped, and what went wrong with it too
    const sig = JSON.stringify([now.plug, now.status === "absent", now.data]);
    if (!this.old(now) || !now.pending && !this.app.waits("theme") || sig === this.tried.get(def.id)) return;
    if (!mine && now.theme.item !== this.mine) return;
    this.tried.set(def.id, sig);
    this.prepare(this.how(now.theme, now.theme.theme));
  }

  /* Was it prepared with other settings of this layer, or without them? Not to be said before the keyboard has answered. */
  old({ theme, status, data }) {
    if (!theme || !this.app.status || !this.app.status.keyboard || status === "reading") return false;
    const now = status === "absent" ? null : data, then = theme.settings;
    return !now || !then ? now !== then : Object.keys(now).some((k) => now[k] !== then[k]);
  }

  prepare(wish) {
    this.wish = wish;
    if (!this.running) this.running = this.run().finally(() => { this.running = null; this.app.paint(); });
    this.app.paint();
    return this.running;
  }

  /* Before the theme is dropped: what is being prepared ends first, or it would come back a moment later. */
  async stop() { this.wish = null; await this.running; }

  async run() {
    while (this.wish) {
      const wish = this.wish;
      this.wish = this.error = null;
      try {
        await this.app.features.saved();                   // it is prepared with the settings the panel has
        if (this.wish) continue;                           // something else was chosen meanwhile
        this.mine = (await this.app.panel.post("/api/theme", wish)).id;
      } catch (e) { this.error = e.key; }
      await Promise.all(this.layers.map((def) => this.app.features.refresh(def.id)));      // a change may come meanwhile too
    }
    this.app.now();
  }
}
