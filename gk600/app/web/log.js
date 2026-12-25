// SPDX-License-Identifier: MIT
/* log.js - the panel's log, as it is: to read, or to copy. Nothing of it leaves this PC. It is asked for when the user comes to
   look at it, then only when he says so. It opens at its end, what has just happened, and stays there whatever the room it has; a
   user who went up to read something finds his line where it was. It is shown in the settings, and in a window of its own beside a
   write that went wrong. */

import { button, icon, make } from "/app/dom.js";

/* How many of the first lines are not in the log any more: it only keeps the last ones. */
const gone = (before, now) => { for (let n = 0; n < before.length; n++) if (before.slice(n).every((line, i) => line === now[i])) return n; return before.length; };

export class Log {
  constructor(app) {
    this.app = app; this.lines = []; this.end = true; this.height = 0;
    const text = this.text = make("pre", { class: "measure log", role: "region", tabindex: "0", "t-label": "prefs.log" });
    text.addEventListener("scroll", () => { if (text.clientHeight === this.height) this.end = text.scrollHeight - text.scrollTop - this.height < 2; });      // otherwise its size has changed: he did nothing
    new ResizeObserver(() => { this.height = text.clientHeight; if (this.end) text.scrollTop = text.scrollHeight; }).observe(text);
    this.says = make("p", { class: "help", role: "status", t: "prefs.logHint" });
    this.again = make("button", { type: "button", class: "icon-button", "t-label": "theme.refresh", "data-do": "refresh", on: { click: () => this.read() } }, icon("refresh"));
    this.copier = button("prefs.copy", () => this.copy(), { pic: "copy", cls: "small", attrs: { "data-do": "copy" } });
  }

  async read() {
    const { app, text } = this;
    let lines = null;
    try { ({ lines } = await app.panel.get("/api/log")); } catch (e) { this.says.textContent = app.sentence(e.key); return; }
    const at = [...text.children].findIndex((e) => e.offsetTop + e.offsetHeight > text.scrollTop), cut = at < 0 ? 0 : text.scrollTop - text.children[at].offsetTop;
    const first = Math.max(at - gone(this.lines, lines), 0);
    this.lines = lines;
    text.replaceChildren(...lines.map((line) => make("span", {}, line)));
    text.scrollTop = this.end || !lines.length ? text.scrollHeight : text.children[first].offsetTop + cut;
    this.says.textContent = app.t("prefs.logHint");
  }

  async copy() {
    const { app, text } = this;
    try { await navigator.clipboard.writeText(this.lines.join("\n")); this.says.textContent = app.t("prefs.copied"); }
    catch (e) { text.focus(); getSelection().selectAllChildren(text); this.says.textContent = app.t("prefs.select"); }        // refused: Ctrl + C does it
  }
}

/* In a window of its own. */
export async function journal(app) {
  const log = new Log(app);
  const dialog = make("dialog", { class: "dialog wide", "aria-label": app.t("prefs.log") },
    make("header", { class: "row" }, make("h2", { t: "prefs.log" }), make("div", { class: "actions" }, log.again, log.copier)), log.text, log.says,
    make("div", { class: "actions" }, button("nav.close", () => dialog.close(), { attrs: { "data-do": "no" } })));
  dialog.addEventListener("close", () => dialog.remove());
  document.body.append(dialog);
  app.fill(dialog);
  dialog.showModal();
  await log.read();
}
