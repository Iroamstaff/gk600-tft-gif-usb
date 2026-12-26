// SPDX-License-Identifier: MIT
/* The main layer: what each key does when it is pressed alone. It is drawn like the Fn layer, by remap.js. */

import { layer } from "/app/remap.js";

export const { mount, update, means, changed, spot } = layer();
