// SPDX-License-Identifier: MIT
/* main.js - starts the interface with what the server put in the page: the key of the session, the design tokens and
   the words. The key goes to transport.js and leaves the page. */

import { App } from "/app/shell.js";

const data = document.getElementById("start");
const app = new App(JSON.parse(data.textContent));
data.remove();
app.start();
