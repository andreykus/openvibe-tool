import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const html = readFileSync(new URL("../web/index.html", import.meta.url), "utf8");
const app = readFileSync(new URL("../web/app.js", import.meta.url), "utf8");
const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);

test("page ids are unique", () => {
  const seen = new Set();
  const duplicates = new Set();
  for (const id of ids) {
    if (seen.has(id)) duplicates.add(id);
    seen.add(id);
  }
  assert.deepEqual([...duplicates], []);
});

test("call recordings list has its own container", () => {
  assert.ok(ids.includes("calls"), "calls page exists");
  assert.ok(ids.includes("call-recordings"), "recordings list is not the page itself");
  assert.match(app, /\$\("call-recordings"\)/);
});
