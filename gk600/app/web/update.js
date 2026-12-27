// SPDX-License-Identifier: MIT
/* update.js - a newer version of the panel, in three steps that the user does himself: his browser downloads the ZIP of the release, the Explorer
   opens the folder it goes in, and the panel stops. Then the same window says how to finish: it stays, although nothing answers it any more.
   The panel never downloads, writes or starts a file of its own, and what the user has (panneau/state) is not in the ZIP. */

import { away, button, icon, lock, make, newId, note, say } from "/app/dom.js";
import { pendingSummary } from "/app/pending.js";

const ZIP = "/releases/latest/download/GK600-Panel.zip";   // the address of the README: the last release, whatever its number
const TRIES = 40, EVERY_MS = 250;                            // how long the panel has to stop

export class Update {
  /* closed(): the window is gone, and the panel still there. */
  constructor(app, closed) {
    const { update, windows } = app.status, head = newId("update"), why = newId("update");
    Object.assign(this, { app, tag: update.tag, folder: update.folder, at: 0, busy: false, over: false, wrong: "" });
    this.steps = [
      away("update.download", app.repo + ZIP, { pic: "receive", attrs: { "data-do": "download", on: { click: () => this.done(1) } } }),
      windows ? button("update.folder", () => this.open(), { pic: "folder", attrs: { "data-do": "folder" } }) : null,
      button("update.close", () => this.stop(), { pic: "power", attrs: { "data-do": "stop", "aria-describedby": why } }),
    ];
    this.why = note("lock", { id: why, "aria-live": "polite" });
    this.title = make("h2", { id: head, tabindex: "-1" }, app.t("update.to", { tag: update.tag }));
    this.closer = make("button", { type: "button", class: "icon-button", "t-label": "nav.close", on: { click: () => this.el.close() } }, icon("close"));
    this.body = make("div", { class: "stack" },
      make("div", { class: "alert", "data-role": "kept" }, icon("save"), make("div", {}, make("strong", { t: "update.keepsTitle" }), make("p", { t: "update.keeps" }))),
      make("ol", { class: "guide" },
        make("li", {}, make("p", { t: "update.step1" }), this.steps[0]),
        make("li", {}, make("p", { t: "update.step2" }), this.place(), this.steps[1]),
        make("li", {}, make("p", { t: "update.step3" }), this.steps[2], this.why)));
    this.foot = make("div", { class: "actions" }, button("nav.cancel", () => this.el.close(), { attrs: { "data-do": "no" } }));
    this.el = make("dialog", { class: "dialog asks", "data-role": "updating", "aria-labelledby": head, on: { cancel: (e) => this.stay(e), keydown: (e) => { if (e.key === "Escape") this.stay(e); } } },
      make("header", { class: "head" }, make("span", { class: "tile" }, icon("receive")), make("div", {}, make("p", { class: "eyebrow", t: "update.window" }), this.title), this.closer),
      this.body, this.foot);
    this.el.addEventListener("close", () => {
      if (this.busy || this.over) { this.el.showModal(); return; }         // there is nothing left behind it
      this.el.remove();
      closed();
    });
    document.body.append(this.el);
    app.fill(this.el);
    this.update();
    this.el.showModal();
    this.steps[0].focus();
  }

  /* Where the files go. It can be selected, to be pasted in the window that extracts them. */
  place() { return make("p", { class: "measure", "data-role": "folder" }, this.folder); }

  stay(e) { if (this.busy || this.over) e.preventDefault(); }

  /* That step was done, or at least begun: the next one stands out. Any of them can be done again. */
  done(n) { this.at = Math.max(this.at, this.steps[n] ? n : n + 1); this.wrong = ""; this.update(); }

  /* Called at each status of the panel. */
  update() {
    if (this.over) return;
    const { app, busy } = this, writes = app.busy || app.shelf.writing, text = writes ? app.t("e_busy") : this.wrong, sign = [this.at, busy, writes, text].join();
    if (sign === this.sign) return;
    this.sign = sign;
    this.steps.forEach((b, i) => { if (b) b.classList.toggle("main", i === this.at); });
    lock(this.steps[2], busy || writes);
    say(this.steps[2], app.t(busy ? "update.closing" : "update.close"));
    lock(this.foot.firstChild, busy);
    lock(this.closer, busy);
    this.why.hidden = !text;
    this.why.firstChild.replaceWith(icon(writes ? "lock" : "warning"));
    say(this.why, text);
  }

  async open() {
    try { await this.app.panel.post("/api/update/folder"); this.done(2); } catch (e) { this.wrong = this.app.sentence(e.key); this.update(); }
  }

  /* What waits only exists as long as the panel runs: the user is asked first. A long write is never cut: the panel refuses. */
  async stop() {
    const { app } = this, { ids } = pendingSummary(app.status);
    if (this.busy) return;
    if (ids.length && !(await app.ask({ title: "update.loseTitle", text: "update.lose", yes: "update.anyway", body: [ids.map((id) => app.nameOf(id)).join(" / ")] }))) return;
    this.busy = true; this.wrong = ""; this.update();
    try { await app.panel.post("/api/close"); } catch (e) { this.busy = false; this.wrong = app.sentence(e.key); this.update(); return; }
    app.ended();
    let gone = false;
    for (let n = 0; n < TRIES && !(gone = await app.panel.gone()); n += 1) await new Promise((go) => setTimeout(go, EVERY_MS));
    this.finish(gone);
  }

  /* What is left to do without the panel. */
  finish(gone) {
    this.busy = false; this.over = true;
    this.closer.remove(); this.foot.remove();
    this.title.textContent = this.app.t("update.closed");
    this.body.replaceChildren(...[
      !gone && make("div", { class: "alert", role: "alert" }, icon("warning"), make("div", {}, make("p", { t: "update.still" }))),
      make("p", { t: "update.left" }),
      make("ol", { class: "guide" }, make("li", {}, make("p", { t: "update.do1" })), make("li", {}, make("p", { t: "update.do2" }), this.place()), make("li", {}, make("p", { t: "update.do3" })), make("li", {}, make("p", { t: "update.do4" }))),
      note("info", { t: "update.protected" }), note("lock", { t: "update.unblock" }),
      make("p", { "data-role": "check" }, this.app.t("update.bye", { version: this.tag.replace(/^v/, "") }))].filter(Boolean));
    this.app.fill(this.el);
    this.title.focus();
  }
}
