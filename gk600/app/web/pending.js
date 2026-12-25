// SPDX-License-Identifier: MIT
/* pending.js - what is waiting to be sent: the counts, the strip at the bottom of the window, and the list that opens
   from it. All of it comes from the panel's status: nothing is counted here on its own, nothing is sent from here. */

import { button, icon, make, note } from "/app/dom.js";
import { missing } from "/app/risk.js";
import { stepName } from "/app/transfer.js";
import { writing } from "/app/transport.js";

/* How many changes are waiting, and in which features. A count the panel does not know yet stays apart. */
export function pendingSummary({ pending, features }) {
  const ids = [...new Set(pending)];
  const known = ids.filter((id) => Number.isInteger(features[id]?.changes) && features[id].changes >= 0);
  return { ids, total: known.reduce((n, id) => n + features[id].changes, 0), unknown: ids.filter((id) => !known.includes(id)) };
}

/* Where each part of the panel is shown: destination, tab, tab of the screen. A folder of gk600/features says it itself. */
const WHERE = { keys: ["editor", "keys"], fnkeys: ["editor", "keys"], lighting: ["editor", "light"], colours: ["editor", "light"],
  macros: ["macros"] };
export const where = (id, group) => WHERE[id] || (group === "screen" ? ["editor", "screen", id] : ["settings", "keyboard"]);

const several = (word, n) => [word + (n === 1 ? ".one" : ".many"), { n }];

/* "3 changes waiting", or "5 features waiting" as long as one of them cannot be counted; then what they are. */
export function pendingWords(sum, features, t, name) {
  if (!sum.unknown.length) return { title: t(...several("pending", sum.total)), parts: sum.ids.map((id) => `${name(id)} · ${features[id].changes}`) };
  return { title: t(...several("pending.functions", sum.ids.length)), parts: (sum.total ? [t(...several("pending.known", sum.total))] : [])
    .concat(sum.unknown.map((id) => t("pending.check", { name: name(id) }))) };
}

/* What the strip says, the most urgent thing first; null: nothing, it goes away. sent: what the keyboard has just
   accepted, a feature or a long write; moved: another keyboard came while something was waiting. t, name and error give the
   words: of the page, of a feature, of what went wrong with it. */
export function strip({ status, lost, sent, moved, shown }, t, name, error) {
  if (lost) return { kind: "lost", pic: "warning", title: t("strip.lost"), parts: [t("e_" + lost)], action: "retry" };
  if (!status) return null;
  const { job } = status;
  if (writing(status)) {
    const step = job.steps.find((s) => s.state === "running");
    const parts = step ? [stepName(job, step, t) + (step.total ? " · " + t("job.progress", step) : "")] : [t("job.start")];
    return { kind: "writing", pic: "info", title: t("state.sending"), parts: parts.concat(job.name || []), action: shown === "job" ? "" : "job" };
  }
  const { features, pending } = status, failed = pending.filter((id) => features[id].status === "failed");
  // a repair that stopped on the way: nothing waits for it, but the screen may be half written. Said until something else is written
  if (job && job.kind === "repair" && job.state === "error" && job.steps.some((s) => s.id === "screen" && s.done)) return { kind: "failed", pic: "warning", title: t("state.failed"), parts: [`${t("part.repair")} · ${t("e_" + job.error)}`], action: shown === "job" ? "log" : "job" };
  const long = job && job.state === "error" ? failed.filter((id) => job.parts.includes(id)) : [], next = shown === "job" ? "log" : long.length ? "job" : "detail";       // a long write: what to look at is there
  // what went wrong in one write is said once, however many things were in it
  if (failed.length) return { kind: "failed", dot: true, title: t("state.failed"), action: next,
    parts: (long.length > 1 ? [`${t("nav.screen")} · ${error(long[0])}`] : []).concat(failed.filter((id) => long.length < 2 || !long.includes(id)).map((id) => `${name(id)} · ${error(id)}`), long.length && job.gif_sent ? t("strip.gifKept") : []) };
  if (sent) return sent.job ? { kind: "written", pic: "check", title: t("job.confirmed"), parts: [sent.job.name || t("part." + sent.job.kind)] } : { kind: "sent", pic: "check", title: t("strip.sent"), parts: [name(sent.id)] };
  if (missing(status, false)) return { kind: "locked", pic: "lock", title: t("risk.allTitle"), parts: [t("strip.locked")], action: "risk" };
  if (!pending.length) return null;
  if (moved) return { kind: "moved", pic: "warning", title: t("strip.moved"), parts: [t("strip.movedNext")], action: "detail" };
  return Object.assign({ kind: "pending", dot: true, action: "detail" }, pendingWords(pendingSummary(status), features, t, name));
}

/* The strip itself. act(what): its button. shown: what is open in place of a destination; the list closes from here too. */
export class Strip {
  constructor(act) {
    this.mark = make("span", { class: "mark" });
    this.title = make("strong");
    this.parts = make("span", { class: "parts" });
    this.button = button("pending.open", () => act(this.action), { pic: "list", cls: "small" });
    this.el = make("footer", { class: "strip", hidden: true }, this.mark, this.title, this.parts, this.button);
  }

  show(what, shown, app) {
    const now = JSON.stringify([what, shown, app.lang]);
    if (now === this.sig) return;
    this.sig = now;
    this.el.hidden = !what;
    if (!what) return;
    this.action = shown === "detail" && what.action === "detail" ? "close" : what.action;
    this.el.dataset.kind = what.kind;
    this.mark.replaceChildren(what.dot ? make("i", { class: "dot" }) : icon(what.pic));
    this.title.textContent = what.title;
    this.parts.replaceChildren(...what.parts.map((p) => make("span", {}, p)));
    this.button.hidden = !this.action;
    if (!this.action) return;
    const [word, pic] = { detail: ["pending.open", "list"], close: ["nav.close", "close"], retry: ["nav.retry", "refresh"], job: ["job.view", "list"], log: ["prefs.log", "list"], risk: ["risk.warning", "lock"] }[this.action];
    this.button.replaceChildren(icon(pic), make("span", { t: word }));
    app.fill(this.button);
  }
}

/* For what is still in the older interface: a button for each part that is waiting, to drop it from here. */
export class Drops {
  constructor(app, ids) {
    this.app = app;
    this.buttons = ids.map((id) => [id, button("pending.remove", () => this.drop(id), { pic: "close", cls: "wide quiet", attrs: { "data-drop": id } })]);
    this.el = make("div", { class: "drops" }, this.buttons.map(([, b]) => b));
  }

  update() {
    const { app } = this;
    this.el.hidden = !this.buttons.some(([id]) => app.waits(id));
    for (const [id, b] of this.buttons) { b.hidden = !app.waits(id); b.lastChild.textContent = `${app.t("pending.remove")} · ${app.nameOf(id)}`; }
  }

  async drop(id) {
    const { app } = this;
    if (!await app.ask({ title: "pending.remove", text: "pending.removeText", yes: "pending.remove" })) return;
    try { await app.panel.post(`/api/features/${id}/draft`, { data: null }); } catch (e) { app.say(app.sentence(e.key)); }
    app.now();
  }
}

const PICS = { screen: "screen", gif: "image", keys: "keyboard", fnkeys: "keyboard", lighting: "sun", colours: "sun", macros: "macros", settings: "sliders" };

/* The list: one line for each thing that is sent on its own. A line opens the view where it is checked, or dropped. */
export class Detail {
  constructor(app) {
    this.app = app;
    this.back = make("button", { type: "button", class: "back", on: { click: () => app.hide() } }, icon("back"), make("span", { t: "pending.close" }));
    this.title = make("h1", { tabindex: "-1", t: "pending.title" });
    this.lines = make("div", { class: "card lines" });
    this.scene = make("section", { class: "scene" }, this.back, this.title, make("p", { class: "lead", t: "pending.review" }), this.lines);
    this.head = make("h2");
    this.text = make("p", { class: "lead" });
    this.alerts = make("div", { class: "alerts" });
    this.side = make("aside", { class: "inspector", "t-label": "pending.state" }, make("div", { class: "panel" },
      make("p", { class: "eyebrow", t: "pending.state" }), this.head, this.text, this.alerts),
      make("div", { class: "foot" }, note("info", { t: "pending.dropHint" })));
    this.el = make("div", { class: "place" }, this.scene, this.side);
  }

  enter() { this.title.focus(); }

  /* The layers of the screen, the theme and its files go together in one write; anything else goes alone. */
  groups(ids) {
    const out = new Map();
    for (const id of ids) {
      const [place, tab] = this.app.where(id), key = place === "editor" && tab === "screen" && id !== "gif" ? "screen" : id;
      out.set(key, (out.get(key) || []).concat(id));
    }
    return [...out];
  }

  update() {
    const { app } = this, t = (key, p) => app.t(key, p), name = (id) => app.nameOf(id), { status } = app;
    if (!status) return;
    const sum = pendingSummary(status), words = pendingWords(sum, status.features, t, name);
    const of = (id) => status.features[id];
    const says = (id) => (of(id).status === "absent" ? t("state.absent") : of(id).error ? app.errorOf(id) : of(id).changes == null ? t("pending.unread") : app.changedIn(id));
    const lines = this.groups(sum.ids).map(([key, ids]) => {
      const unknown = ids.some((id) => sum.unknown.includes(id)), wrong = ids.find((id) => of(id).error || of(id).status === "absent");
      return { key, to: app.where(ids[0]), wrong: !!wrong, name: key === "screen" ? t("nav.screen") : name(key),
        text: wrong ? says(wrong) : key === "screen" ? ids.map((id) => `${name(id)} · ${of(id).changes ?? t("pending.unknown")}`).join(" / ") : says(key),
        count: unknown ? t("pending.unknown") : ids.reduce((n, id) => n + of(id).changes, 0) };
    });
    const sig = JSON.stringify([lines, words, app.lang]);
    if (sig === this.sig) return;
    this.sig = sig;
    const focused = this.lines.contains(document.activeElement) && document.activeElement.dataset.line;
    this.lines.hidden = !lines.length;
    this.lines.replaceChildren(...lines.map((l) => make("button", { type: "button", class: "line", "data-line": l.key, on: { click: () => (l.key === "screen" && app.screen.wanted ? app.show("review") : app.go(l.to)) } },
      icon(PICS[l.key] || app.iconOf(l.key)), make("span", { class: "what" }, make("strong", {}, l.name, l.wrong && icon("warning")), make("span", {}, l.text)),
      make("span", { class: "measure" }, String(l.count)), icon("next"))));
    if (focused) this.lines.querySelector(`[data-line="${focused}"]`)?.focus();
    this.head.textContent = sum.ids.length ? words.title : t("pending.none");
    this.text.textContent = sum.unknown.length ? words.parts.join(". ") + "." : t(sum.ids.length ? "pending.each" : "pending.noneNext");
    this.alerts.replaceChildren(...sum.ids.filter((id) => of(id).error).map((id) => make("div", { class: "alert" }, icon("warning"),
      make("div", {}, make("strong", {}, name(id)), make("p", {}, app.errorOf(id))))));
  }
}
