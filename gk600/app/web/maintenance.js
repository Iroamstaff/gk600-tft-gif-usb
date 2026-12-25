// SPDX-License-Identifier: MIT
/* maintenance.js - the second tab of the settings (board 23). On the left, the way to the repair of the screen, and the panel's
   log. On the right, the keyboard on the cable: what it is, whether the backup is whole, whether its screen may be written, and
   the locks, put back in one click. At the bottom, a report for whoever wants to say what happened: nothing is published from here,
   the form opens on GitHub when the user clicks. What will be in it can be read first, and the log is never in it. */

import { away, button, chip, fact, icon, lock, make, note } from "/app/dom.js";
import { nameOf } from "/app/keyboard.js";
import { Log } from "/app/log.js";
import { NONE, REFERENCE } from "/app/repair.js";

/* May its screen be written: as it is (this firmware was tried), not before a word is typed, or since it was. */
const WRITE = { open: "check", locked: "lock", lifted: "warning" };

export class Maintenance {
  constructor(app) {
    this.app = app;
    this.log = new Log(app);
    this.look = button("repair.look", () => app.show("repair"), { pic: "next", cls: "small", attrs: { "data-do": "look", "aria-describedby": "repair-needs" } });
    this.state = make("p", { class: "help" }); this.what = make("p", { class: "lead" });
    this.why = note("info", { id: "repair-needs" });
    this.own = note("warning", { t: "repair.own" });
    this.scene = make("div", { class: "stack fills" },
      make("section", { class: "card" }, make("header", { class: "row" }, make("span", { class: "tile" }, icon("refresh")), make("div", { class: "what" }, make("h2", { t: "repair.title" }), this.state), this.look), this.what, this.own, this.why),
      make("section", { class: "card" }, make("header", { class: "row" }, make("h2", { t: "prefs.log" }), make("div", { class: "actions" }, this.log.again, this.log.copier)), this.log.text, this.log.says));

    this.model = make("h2"); this.ids = make("p", { class: "measure" });
    this.cable = chip(); this.reference = chip(); this.write = chip();
    this.trouble = make("div", { class: "alert", "data-role": "trouble" }, icon("warning"), make("div", {}, this.wrong = make("p")));
    this.active = make("p");
    this.allowed = make("div", { class: "stack" }, make("div", { class: "alert", "data-role": "allowed" }, icon("warning"), make("div", {}, make("strong", { t: "maint.active" }), this.active)),
      button("risk.clear", () => this.relock(), { pic: "lock", cls: "wide", attrs: { "data-do": "relock" } }));
    this.side = make("div", { class: "stack" }, make("p", { class: "eyebrow", t: "prefs.device" }), this.model, this.ids, make("hr"),
      make("div", {}, fact("maint.cable", this.cable), fact("prefs.reference", this.reference), this.writes = fact("maint.write", this.write)), this.trouble, this.allowed);

    this.inside = make("pre", { class: "measure log", tabindex: "0", role: "region", "t-label": "report.inside" });
    this.about = make("p", { class: "lead", id: "report-about" });
    this.report = away("report.go", "", { cls: "btn wide", attrs: { "data-do": "report", "aria-describedby": "report-about" } });
    this.foot = make("div", { class: "foot calm" }, make("h2", { t: "report.title" }), this.about, this.details = make("details", {}, make("summary", { t: "report.inside" }), this.inside), this.report);
  }

  enter() { this.log.read(); }

  async relock() { await this.app.relock(); this.log.read(); this.look.focus(); }            // the button that was used is gone

  update() {
    const { app } = this, { status } = app, t = (k, p) => app.t(k, p);
    if (!status) return;
    const kb = status.keyboard, whole = status.reference === "full", clock = app.has("clock");
    this.state.textContent = t({ full: "repair.full", menus: "repair.partial" }[status.reference] || "repair.none");
    this.what.textContent = t(clock ? "repair.whatClock" : "repair.what");
    this.own.hidden = !(kb && kb.needs.screen === "replace");
    lock(this.look, !whole || app.busy);
    this.why.firstChild.replaceWith(icon(whole && !app.busy ? "info" : "lock"));
    this.why.lastChild.textContent = t(!whole ? "repair.needsAll" : app.busy ? "e_busy" : "repair.keeps");

    const several = status.keyboard_error === "several";
    this.model.textContent = several ? t("nav.several") : nameOf(kb, app);
    this.ids.textContent = kb ? `${kb.vid}:${kb.pid} / ${kb.firmware}` : "";
    this.cable.set("usb", t(kb || several ? "maint.usb" : "maint.noUsb"));
    const [mark, state] = REFERENCE[status.reference] || NONE, lift = app.lifts(true);
    this.reference.set(mark, t(state));
    const write = lift ? "locked" : kb && kb.risk ? "lifted" : "open";
    this.writes.hidden = !kb;
    this.write.set(WRITE[write], t("maint.write." + write));
    this.trouble.hidden = !(status.conflicts.length || status.keyboard_error || !kb);
    this.wrong.textContent = this.trouble.hidden ? "" : app.why();
    this.allowed.hidden = !(kb && kb.risk) || app.busy;
    this.active.textContent = kb && kb.risk ? t("maint.active." + (lift ? "all" : kb.risk)) : "";

    /* The last write if there was one, otherwise the keyboard. Nothing on the cable: an empty form is better than none. */
    const { job } = status, address = (job && job.report_url) || (kb && kb.report_url);
    if (this.told === [address, app.lang].join()) return;
    this.told = [address, app.lang].join();
    const asked = address ? new URL(address).searchParams : null;
    this.report.href = address || app.repo + "/issues/new";
    this.about.textContent = t(address ? "report.text" : "report.empty");
    this.details.hidden = !asked;
    this.inside.textContent = asked ? [asked.get("title"), asked.get("body")].join("\n\n") : "";
  }
}
