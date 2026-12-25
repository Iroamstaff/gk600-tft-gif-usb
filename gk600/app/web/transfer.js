// SPDX-License-Identifier: MIT
/* transfer.js - a long write, from the click that starts it to its end: the pages of the screen's memory, step by step, as
   the panel counts them (job.steps). All the pages acknowledged is not the end: only job.state says done. It stays on the
   same job whatever happens to the cable: the keyboard has to be switched off and on in the middle. Nothing here starts
   again on its own. */

import { button, chip, fact, icon, make, note } from "/app/dom.js";

const OPCODES = { gif: "04 72", screen: "04 38" };
const EARLY = ["restart", "check"];                        // no page on its way yet: the rest can still be cancelled

/* The step it is at, or null; and what can be said of it, in one place for the page, the strip and the voice. */
const at = (job) => job.steps.find((s) => s.state === "running" || s.state === "failed" || s.state === "cancelled") || null;
export const percent = (step) => Math.floor(100 * step.done / step.total);
export const jobName = (job, t) => t(job.kind === "gif" ? "job.one" : job.gif ? "job.both" : "job.title");
export const stepName = (job, step, t) => t(step.id === "gif" && job.kind !== "gif" ? "tft.themeGif" : "job." + step.id);

export class Transfer {
  constructor(app) {
    this.app = app; this.starting = false; this.begun = null; this.said = ""; this.sign = "";
    this.eyebrow = make("p", { class: "eyebrow" }); this.title = make("h1", { tabindex: "-1" });
    this.steps = make("ol", { class: "card steps" });
    this.now = make("section", { class: "card now" });
    this.scene = make("section", { class: "scene" }, this.eyebrow, this.title, this.steps, this.now);
    this.name = make("h2"); this.lang = chip(); this.image = make("img", { alt: "" });
    this.frame = make("div", { class: "tft" }, this.image); this.about = make("div", { class: "stack" });
    const [w, h] = app.tokens.tft.tramePx;
    this.why = note("info"); this.stop = button("job.cancel", () => this.cancel(), { pic: "close", attrs: { "data-do": "cancel" } });
    this.go = button("tft.back", () => this.leave(), { pic: "back", cls: "main", attrs: { "data-do": "leave" } });
    this.step = make("div", { class: "card step" }, make("p", { class: "help", t: "job.step" }), make("strong"));
    this.side = make("aside", { class: "inspector", "t-label": "nav.inspector" }, make("div", { class: "panel" }, make("div", { class: "stack" }, make("header", { class: "row" }, this.name, this.lang), this.frame,
      this.caption = make("p", { class: "caption" }, make("span"), make("span", { class: "measure" }, `${w} × ${h} px`)), make("hr"), this.about)),
    this.foot = make("div", { class: "foot" }, this.why, this.stop, this.go, this.step));
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  get job() { return (this.app.status && this.app.status.job) || null; }
  get drafted() { return !["gif", "repair"].includes(this.job.kind); }              // it comes from the draft of the screen
  enter() { this.title.focus(); }

  /* ---------------------------------------------------------------- what the user asks */
  /* The last click. A second one finds it started. plug: the number of the keyboard that was checked: the panel refuses
     another one. No answer: it may have begun all the same, so the panel is asked, and nothing is sent twice. Returns the
     code of what went wrong, or null. */
  async start(kind, item, plug) {
    const { app } = this, before = (this.job || {}).id;
    if (this.starting) return null;
    this.starting = true;
    app.paint();
    let job = null, error = null;
    try { ({ job } = await app.panel.post("/api/job", { kind, id: item, plug })); }
    catch (e) {
      error = e.key;
      await app.now();
      if (this.job && this.job.id !== before && this.job.item === item) { job = this.job; error = null; }
    }
    this.starting = false;
    if (job) { app.status.job = this.begun = job; app.show("job"); }
    app.now();
    return error;
  }

  /* The status that was on its way at the last click does not know the write that has begun since. The next one does. */
  known(status) {
    const { begun } = this;
    this.begun = null;
    if (begun && (status.job || {}).id !== begun.id) status.job = begun;
  }

  async cancel() {
    this.asked = this.job.id;                              // said, until the panel tells how it ended
    this.app.paint();
    try { await this.app.panel.post("/api/job/cancel", {}); } catch (e) { this.asked = null; }        // too late: pages are on their way
    this.app.now();
  }

  /* Once it is over: the draft again when something of it is still waiting, or the editor. */
  leave() {
    const { app, job } = this, again = job.state !== "done";
    app.shown = null;
    if (again && this.drafted && app.screen.waits) app.show("review");
    else app.go(["editor", "screen", ...(app.def(job.kind) ? [job.kind] : [])]);
  }

  /* ---------------------------------------------------------------- what is said */
  /* Each step and the end, once, for those who listen to the page. Not each page. */
  tell() {
    const { app, job } = this, step = job && at(job), sign = job ? [job.id, job.state, job.step, step && step.wait].join() : "";
    if (sign === this.said) return;
    const first = !this.said && job && job.state !== "running";                    // an older one: the page was just opened
    this.said = sign;
    if (!job || first) return;
    const [title, text] = this.says(job, step);
    app.say([title, text].filter(Boolean).join(" "));
  }

  /* [title, sentence, pictogram] of where it is. */
  says(job, step) {
    const t = (k, p) => this.app.t(k, p);
    if (job.state === "done") return [t("job.confirmed"), t(job.kind === "gif" ? "job.doneGif" : job.gif ? "job.doneBoth" : "job.doneScreen"), "check"];
    if (job.state !== "running") {                         // what went through, what went wrong, what to look at
      const all = job.gif_sent ? [t("job.gifIn")] : [], on = step && step.total ? step.id : "";
      if (job.error && !(on && job.error === "write_failed")) all.push(this.app.sentence(job.error));
      all.push(t(on ? "job.lookAt." + on : job.gif_sent ? "job.sameMenus" : "job.nothing"));
      if (job.state === "cancelled") return [t("job.cancelled"), all.join(" "), "close"];
      return [t(!on ? "job.stopped" : step.done === step.total ? "job.unended" : "job.broken"), all.join(" "), "warning"];
    }
    if (!step) return [t("job.start"), "", "info"];
    if (step.id === "restart") return [t(step.wait === "on" ? "job.onTitle" : "job.offTitle"), t(step.wait === "on" ? "job.on" : "job.off"), "power"];
    if (step.id === "check") return [t("job.checking"), "", "usb"];
    return step.done === step.total ? [t("job.last"), t("job.finish"), ""] : [t(step.id === "gif" ? "job.writingGif" : "job.writingScreen"), t("job.keep"), ""];
  }

  /* ---------------------------------------------------------------- what is shown */
  update() {
    const { app, job } = this, t = (k, p) => app.t(k, p);
    if (!job) return;
    this.preview(job);
    const sign = JSON.stringify([job, app.lang, this.asked]);
    if (sign === this.sign) return;
    this.sign = sign;
    const step = at(job), running = job.state === "running", failed = job.state === "error", early = running && (!step || EARLY.includes(step.id));
    const [title, text, pic] = this.says(job, step);
    this.eyebrow.textContent = [t("nav.screen"), job.kind === "gif" ? t("part.gif") : job.name || t("part." + job.kind)].join(" / ");
    this.title.textContent = running ? jobName(job, t) : t({ error: step && step.total ? "job.unconfirmed" : "job.interrupted", cancelled: "job.cancelled", done: job.kind === "gif" ? "job.sentGif" : "job.sentScreen" }[job.state]);

    this.steps.replaceChildren(...job.steps.map((s, i) => make("li", { "data-step": s.id, "data-state": s.state, "aria-current": s.state === "running" ? "step" : null },
      make("span", { class: "number" }, { done: icon("check"), failed: icon("warning"), cancelled: icon("close") }[s.state] || String(i + 1).padStart(2, "0")),
      make("span", { class: "what" }, make("strong", {}, stepName(job, s, t)), make("span", { class: "measure" }, OPCODES[s.id] || t("job.sub." + s.id))),
      s.total ? make("span", { class: "measure count" }, t("job.progress", s)) : null, make("span", { class: "chip" }, t("job.state." + s.state)))));

    const counted = running && step && step.total;
    this.now.dataset.kind = failed ? "wrong" : counted ? "pages" : "says";
    if (counted) {
      if (!this.bar) this.now.replaceChildren(make("header", { class: "row" }, make("h2"), make("span", { class: "measure" })), this.bar = make("progress"), make("p", { class: "help" }));
      const [head, , foot] = this.now.children;
      head.firstChild.textContent = title; head.lastChild.textContent = t("job.progress", step); foot.textContent = text;
      Object.assign(this.bar, { max: step.total, value: step.done, ariaLabel: title });
    } else {
      this.bar = null;
      this.now.replaceChildren(make("span", { class: "tile" }, icon(pic)), make("div", {}, make("h2", {}, title), text && make("p", { class: "lead" }, text), running && step && step.id === "check" && make("progress", { "aria-label": title })));
    }

    this.name.textContent = job.name || jobName(job, t);
    this.lang.hidden = !job.lang; this.lang.says.textContent = job.lang ? t("lang." + job.lang) : "";
    this.caption.firstChild.textContent = t(job.kind === "gif" ? "tft.simulation" : "tft.homePreview");
    this.about.replaceChildren(...this.beside(job, step, early, t));
    app.fill(this.about);

    this.stop.hidden = !early; this.go.hidden = running; this.step.hidden = !running || early;
    this.stop.setAttribute("aria-disabled", this.asked === job.id);
    this.why.hidden = !this.step.hidden;
    this.why.lastChild.textContent = early ? t(this.asked === job.id ? "job.cancelling" : job.gif_sent ? "job.gifKept" : "job.nothingYet")
      : job.state === "done" ? t("job.others") : t(job.gif_sent ? "job.retryScreen" : "job.kept");
    this.step.lastChild.textContent = !step || early ? "" : step.done === step.total ? t("job.last") : `${stepName(job, step, t)} · ${percent(step)} %`;
    const again = job.state !== "done" && this.drafted;
    this.go.lastChild.textContent = t(again ? "tft.reviewAgain" : job.kind === "gif" && job.state !== "done" ? "job.backToGif" : "nav.back");
  }

  /* What there is to know meanwhile; afterwards, what went through. */
  beside(job, step, early, t) {
    if (job.state === "done") return job.steps.filter((s) => s.total).map((s) => fact(null, chip({ t: "job.accepted" }, "check"), stepName(job, s, t)));
    if (job.state === "error") return [make("h2", { t: "job.lastStep" }), make("p", { class: "measure" }, `${job.step || "-"} / ${job.error}`), button("prefs.openLog", () => journal(this.app), { pic: "list", cls: "wide", attrs: { "data-do": "log" } })];
    if (job.state === "cancelled") return [make("p", { class: "lead", t: "job.kept" })];
    if (early && job.kind !== "gif") return [make("h2", { t: "job.oneRestart" }), make("p", { class: "lead", t: "job.auto" }), note("usb", { t: "job.same" })];
    return [make("h2", { t: "job.plugged" }), make("p", { class: "lead", t: "job.plugged.text" }), note("lock", { t: "job.noCancel" })];
  }

  /* The picture of what is being written: asked for once, and kept although something else may be prepared meanwhile. */
  async preview(job) {
    if (this.pictured === job.id) return;
    this.pictured = job.id;
    let url = null;
    try { url = job.item && URL.createObjectURL(await this.app.panel.get("/api/preview/" + job.item)); } catch (e) { /* something else took its place */ }
    if (this.url) URL.revokeObjectURL(this.url);
    this.url = url;
    this.frame.hidden = this.caption.hidden = !url;
    if (url) this.image.src = url;
  }
}

/* The panel's log, as it is: to read, or to copy. Nothing of it leaves this PC. */
export async function journal(app) {
  const text = make("pre", { class: "measure log", tabindex: "0", "aria-label": app.t("prefs.log") }), says = make("p", { class: "help", role: "status", t: "prefs.logHint" });
  const read = async () => { try { text.textContent = (await app.panel.get("/api/log")).lines.join("\n"); text.scrollTop = text.scrollHeight; } catch (e) { text.textContent = app.sentence(e.key); } };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text.textContent); says.textContent = app.t("prefs.copied"); }
    catch (e) { getSelection().selectAllChildren(text); says.textContent = app.t("prefs.select"); }        // refused: Ctrl + C does it
  };
  const dialog = make("dialog", { class: "dialog wide", "aria-label": app.t("prefs.log") }, make("header", { class: "row" }, make("h2", { t: "prefs.log" }), make("div", { class: "actions" },
    button("theme.refresh", read, { pic: "refresh", cls: "small" }), button("prefs.copy", copy, { pic: "copy", cls: "small", attrs: { "data-do": "copy" } }))), text, says,
  make("div", { class: "actions" }, button("nav.close", () => dialog.close(), { attrs: { "data-do": "no" } })));
  dialog.addEventListener("close", () => dialog.remove());
  document.body.append(dialog);
  app.fill(dialog);
  dialog.showModal();
  await read();
}
