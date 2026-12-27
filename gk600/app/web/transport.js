// SPDX-License-Identifier: MIT
/* transport.js - the only way from the page to the panel. It alone holds the key of the session: it goes in a header,
   never in an address, and only to the panel itself. */

const REST_MS = 1500, WRITING_MS = 600;                    // how often the panel is asked where it stands
const SILENCE_MS = 2000;                                     // no answer for that long: there is nobody

const failure = (key, detail = "") => Object.assign(new Error(key), { key, detail });

export function transport(token) {
  /* An answer of the panel, as an object or as a file. Otherwise an error with .key (its code) and .detail. */
  async function ask(path, options = {}) {
    let answer;
    try { answer = await fetch(path, Object.assign({}, options, { headers: Object.assign({ "X-Token": token }, options.headers) })); }
    catch (e) { throw failure("offline"); }
    if ((answer.headers.get("Content-Type") || "").startsWith("application/json")) {
      const body = await answer.json();
      if (!answer.ok || body.ok === false) throw failure(body.error || "failed", body.detail);
      return body;
    }
    if (!answer.ok) throw failure("failed");
    return answer.blob();
  }
  return {
    get: (path) => ask(path),
    post: (path, body) => ask(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) }),
    send: (path, file) => ask(path, { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-File-Name": encodeURIComponent(file.name) }, body: file }),
    bye: () => navigator.sendBeacon("/api/bye", token),    // the page is closing: the panel may stop
    // true once nothing answers any more, not even to refuse
    gone: () => fetch("/api/ping", { cache: "no-store", signal: AbortSignal.timeout(SILENCE_MS) }).then(() => false, () => true),
  };
}

export const writing = (status) => !!(status && status.job && status.job.state === "running");

/* Asks again and again where the panel stands: tell(status, lost). One question at a time, the next one after the
   answer. No answer: the last status stays, lost is the code of what went wrong, and it goes on asking. Returns now():
   ask at once, after a command; and now.stop(): never again. */
export function follow(panel, tell) {
  let status = null, timer = null, asking = null, again = false, over = false;
  function now() {
    if (over) return Promise.resolve();
    if (asking) { again = true; return asking; }
    clearTimeout(timer);
    asking = panel.get("/api/status").then((s) => { status = s; return null; }, (e) => e.key || "failed").then((lost) => {
      asking = null;
      if (over) return;
      try { tell(status, lost); } catch (e) { console.error("status", e); }
      timer = setTimeout(now, again ? 0 : writing(status) ? WRITING_MS : REST_MS);
      again = false;
    });
    return asking;
  }
  now.stop = () => { over = true; clearTimeout(timer); };
  return now;
}
