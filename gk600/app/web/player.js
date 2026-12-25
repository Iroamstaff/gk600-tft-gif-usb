// SPDX-License-Identifier: MIT
/* player.js - an animation the panel made, one picture at a time: it can be stopped, and one of its moments looked at.
   The pictures and their times are the ones of the file, taken apart by the browser: nothing is guessed from the clock. */

const ASIDE_MS = 400;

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
