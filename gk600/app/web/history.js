// SPDX-License-Identifier: MIT
/* history.js - the way back from what the user did, one gesture at a time. It only knows this page, and says nothing to the
   keyboard: going back is one more change that is not sent yet. */

const LIMIT = 200;

export class History {
  /* means(data): what counts when two of them are compared. */
  constructor(means = (data) => data) { this.means = means; this.clear(); }

  clear() { this.done = []; this.undone = []; }
  same(a, b) { return JSON.stringify(this.means(a)) === JSON.stringify(this.means(b)); }

  /* One gesture. false: it came to nothing. */
  add(before, after) {
    if (this.same(before, after)) return false;
    this.done.push({ before, after });
    if (this.done.length > LIMIT) this.done.shift();
    this.undone = [];
    return true;
  }

  /* What to show instead, or null. */
  back() { const step = this.done.pop(); if (step) this.undone.push(step); return step ? step.before : null; }
  again() { const step = this.undone.pop(); if (step) this.done.push(step); return step ? step.after : null; }

  /* What is shown now. When it is not what the last gesture left, something else came since (another keyboard, a profile): going
     back from there would mix the two. */
  check(data) {
    const last = this.done[this.done.length - 1], next = this.undone[this.undone.length - 1];
    if ((last && !this.same(last.after, data)) || (next && !this.same(next.before, data))) this.clear();
  }
}
