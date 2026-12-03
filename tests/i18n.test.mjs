import test from "node:test";
import assert from "node:assert/strict";
import {readFile, readdir} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import {dirname, join} from "node:path";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const locales = ["zh", "en", "ru"];
const modules = ["web/app.js", "web/editors.mjs", "web/scenes.mjs", "web/follow.mjs", "web/i18n.mjs"];

async function catalog(name) {
  return JSON.parse(await readFile(join(root, "locales", `${name}.json`), "utf8"));
}

test("every t() key used in the web exists in all locales", async () => {
  const catalogs = Object.fromEntries(await Promise.all(locales.map(async (name) => [name, await catalog(name)])));
  const missing = [];
  for (const relative of modules) {
    const source = await readFile(join(root, relative), "utf8");
    for (const match of source.matchAll(/\bt\("([a-z][a-z0-9_.]+)"\)/g)) {
      for (const name of locales) {
        if (!(match[1] in catalogs[name])) missing.push(`${match[1]} (${name}) in ${relative}`);
      }
    }
  }
  assert.deepEqual(missing, []);
});

test("catalogs share one key set", async () => {
  const [zh, en, ru] = await Promise.all(locales.map(catalog));
  const keys = Object.keys(zh).sort();
  assert.deepEqual(Object.keys(en).sort(), keys);
  assert.deepEqual(Object.keys(ru).sort(), keys);
});

test("no Chinese is passed to notices or thrown errors", async () => {
  const chinese = /[\u4e00-\u9fff]/;
  const offenders = [];
  for (const relative of modules) {
    const source = await readFile(join(root, relative), "utf8");
    for (const match of source.matchAll(/(?:notice|throw new Error)\("((?:[^"\\]|\\.)*)"\)/g)) {
      if (chinese.test(match[1])) offenders.push(`${relative}: ${match[1]}`);
    }
  }
  assert.deepEqual(offenders, []);
});

test("Russian catalog has no Chinese in user-facing values", async () => {
  const ru = await catalog("ru");
  const chinese = /[\u4e00-\u9fff]/;
  const offenders = Object.entries(ru).filter(([key, value]) =>
    !key.includes("text_helper") && chinese.test(value));
  assert.deepEqual(offenders, []);
});

test("only zh.json carries Chinese text", async () => {
  const chinese = /[\u4e00-\u9fff]/;
  const code = [".js", ".mjs", ".cjs", ".html", ".css", ".json", ".py", ".sh", ".ts"];
  const skip = new Set(["node_modules", "dist", ".git", "desktop/node_modules"]);
  const offenders = [];
  async function walk(directory) {
    for (const entry of await readdir(join(root, directory), {withFileTypes: true})) {
      const relative = join(directory, entry.name);
      if (skip.has(entry.name) || skip.has(relative)) continue;
      if (entry.isDirectory()) { await walk(relative); continue; }
      if (!code.some((extension) => entry.name.endsWith(extension))) continue;
      if (relative === join("locales", "zh.json")) continue;
      const source = await readFile(join(root, relative), "utf8");
      const lines = source.split("\n").filter((line) => chinese.test(line));
      if (lines.length) offenders.push(`${relative}: ${lines[0].trim().slice(0, 60)}`);
    }
  }
  for (const directory of ["web", "vibetool", "scripts", "packaging", "desktop/src", "locales"]) {
    await walk(directory);
  }
  assert.deepEqual(offenders, []);
});
