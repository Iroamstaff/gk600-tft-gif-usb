// SPDX-License-Identifier: MIT
/* player.js - an animation the panel made, one picture at a time: it can be stopped, and one of its moments looked at.
   The pictures and their times are the ones of the file, taken apart by the browser: nothing is guessed from the clock.
   Player plays it, Film is its card under the keyboard: the same for the GIF and for the boot animation. */

import { icon, make, note } from "/app/dom.js";

const ASIDE_MS = 400;
const MARKS = 8;                                           // pictures of the strip under the player

export class Player {
  /* size: of a picture. draw(bitmap): shows it. tell(): it moved, it stopped, there is another file. seen(): whether
     somebody can see it: it waits where it is otherwise. */
  constructor(size, draw, tell, seen) { Object.assign(this, { size, draw, tell, seen, frames: [], times: [], total: 0, at: 0, playing: false, timer: 0, turn: 0 }); }

  /* Another file, or none (null). false: this browser cannot take it apart. */
  async load(blob) {
    const turn = ++this.turn, [resizeWidth, resizeHeight] = this.size, frames = [], times = [];
    let total = 0, ok = true;
    this.pause();
    if (blob) {
      try {
        const decoder = new ImageDecoder({ data: await blob.arrayBuffer(), type: blob.type });
        await Promise.all([decoder.completed, decoder.tracks.ready]);
        for (let i = 0; i < decoder.tracks.selectedTrack.frameCount && turn === this.turn; i++) {
          const { image } = await decoder.decode({ frameIndex: i });
          frames.push(await createImageBitmap(image, { resizeWidth, resizeHeight, resizeQuality: "pixelated" }));
          times.push(total);
          total += (image.duration || 0) / 1000;
          image.close();
        }
        decoder.close();
      } catch (e) { ok = false; }
    }
    if (turn !== this.turn || !ok) { frames.forEach((f) => f.close()); if (turn !== this.turn) return true; frames.length = 0; }
    this.frames.forEach((f) => f.close());
    Object.assign(this, { frames, times, total, at: 0 });
    this.show(0);
    return ok;
  }

  /* The picture on the screen `ms` after the start. */
  indexAt(ms) { let i = this.times.length - 1; while (i > 0 && this.times[i] > ms) i--; return Math.max(i, 0); }

  show(i) {
    this.at = i;
    if (this.frames[i]) this.draw(this.frames[i]);
    this.tell();
  }

  seek(ms) { this.pause(); this.show(this.indexAt(ms)); }

  play() {
    if (this.playing || this.frames.length < 2) return;
    this.playing = true;
    let due = performance.now() + this.length(this.at);
    const next = () => {
      if (document.hidden || !this.seen()) { this.timer = setTimeout(next, ASIDE_MS); return; }
      this.show((this.at + 1) % this.frames.length);
      due = Math.max(due + this.length(this.at), performance.now());         // a window that was hidden does not catch up
      if (this.playing) this.timer = setTimeout(next, due - performance.now());
    };
    this.timer = setTimeout(next, due - performance.now());
    this.tell();
  }

  length(i) { return (i + 1 < this.times.length ? this.times[i + 1] : this.total) - this.times[i]; }

  pause() { clearTimeout(this.timer); if (this.playing) { this.playing = false; this.tell(); } }
}

/* ctx: what the view got: it is drawn with ctx.draw(), in the preview and on the small screen. The panel takes a moment to
   make an animation: it is only asked for once the tab it belongs to is open. */
export class Film {
  constructor(ctx) {
    this.ctx = ctx; this.sign = null; this.next = [null, null]; this.playable = true;
    this.player = new Player(ctx.size, (bitmap) => ctx.draw(bitmap), () => this.moved(), () => !!ctx.scene.offsetParent);
    const press = (pic, click) => make("button", { type: "button", class: "icon-button", on: { click } }, icon(pic));
    this.play = press("play", () => (this.player.playing ? this.player.pause() : this.player.play()));
    this.title = make("strong"); this.count = make("span", { class: "help" }); this.clock = make("span", { class: "measure" });
    this.first = press("refresh", () => this.player.seek(0));
    this.marks = make("div", { class: "marks" });
    this.note = note("info", {}, "less");
    this.el = make("section", { class: "card player", hidden: true }, make("header", {}, this.play, this.title, this.count, this.clock, this.first), this.marks, this.note);
    new ResizeObserver(() => this.load()).observe(ctx.scene);       // its tab was opened
  }

  /* The animation at this address; null: none any more. sign: what it was made from. The same one goes on playing. */
  show(path, sign = path) { this.next = [path, sign]; return this.load(); }

  async load() {
    const [path, sign] = this.next;
    if (sign === this.sign || path && !this.ctx.scene.offsetParent) return;
    this.sign = sign;
    this.el.setAttribute("aria-busy", !!path);
    let blob = null;
    try { blob = path && await this.ctx.panel.get(path); } catch (e) { /* another one took its place: the next state says so */ }
    if (sign !== this.sign) return;
    const playable = await this.player.load(blob);
    if (sign !== this.sign) return;
    this.playable = playable;
    this.el.removeAttribute("aria-busy");
    this.ctx.show(blob && !playable ? URL.createObjectURL(blob) : null);          // it then plays on its own, and cannot be stopped
    if (!blob) this.ctx.draw(null);
    else if (playable) this.ctx.draw(this.player.frames[this.player.at]);
    this.strip();
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) this.player.play();
  }

  /* Its name, what is said beside it, and a remark under it ("": none). */
  says(title, count, remark) {
    this.title.textContent = title; this.count.textContent = count;
    this.note.hidden = !remark; this.note.lastChild.textContent = remark;
    this.moved();
  }

  /* A few moments of it, at regular intervals. */
  strip() {
    const { frames, total } = this.player, n = frames.length > 1 ? Math.min(MARKS, frames.length) : 0, [width, height] = this.ctx.size;
    this.marks.replaceChildren(...Array.from({ length: n }, (_, i) => {
      const ms = total * i / n, canvas = make("canvas", { width, height });
      canvas.getContext("2d").drawImage(frames[this.player.indexAt(ms)], 0, 0);
      return make("button", { type: "button", "data-ms": Math.round(ms), on: { click: () => this.player.seek(ms) } }, canvas, make("span", { class: "measure" }, this.seconds(ms)));
    }));
    this.moved();
  }

  seconds(ms) { return this.ctx.count((ms / 1000).toFixed(1)); }

  moved() {
    const { ctx, player } = this, { frames, times, total, at, playing } = player, n = this.marks.children.length;
    this.el.hidden = !this.sign;
    this.clock.textContent = this.playable ? ctx.t("player.clock", { at: this.seconds(times[at] || 0), of: this.seconds(total) }) : "";
    this.play.hidden = this.first.hidden = this.marks.hidden = frames.length < 2;
    if (this.play.dataset.on !== String(playing)) { this.play.dataset.on = playing; this.play.firstChild.replaceWith(icon(playing ? "pause" : "play")); }
    this.play.setAttribute("aria-label", ctx.t(playing ? "player.pause" : "player.play"));
    this.first.setAttribute("aria-label", ctx.t("player.first"));
    const here = n ? Math.min(n - 1, Math.floor((times[at] || 0) * n / (total || 1))) : -1;
    [...this.marks.children].forEach((b, i) => { b.setAttribute("aria-pressed", i === here); });
  }
}
