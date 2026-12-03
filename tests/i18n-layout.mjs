// Russian layout check: no horizontal overflow and no Chinese leftovers at the
// default widths. Runs against an isolated simulated daemon.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {mkdtemp, readFile, rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {setTimeout as delay} from "node:timers/promises";

const directory = await mkdtemp(join(tmpdir(), "vibetool-layout-"));
const children = [];
let socket;
async function until(fn, description, attempts = 150) {
  for (let i = 0; i < attempts; i++) {
    try { const value = await fn(); if (value) return value; } catch {}
    await delay(100);
  }
  throw new Error("Timed out: " + description);
}
function child(command, args, options = {}) {
  const handle = spawn(command, args, {cwd: options.cwd, env: options.env || process.env, stdio: ["ignore", "pipe", "pipe"]});
  children.push(handle);
  return handle;
}

try {
  const daemon = child(process.env.PYTHON || "/usr/bin/python3",
    ["-m", "vibetool", "--simulate", "--port", "0", "--config", join(directory, "config.json")],
    {env: {...process.env, XDG_CONFIG_HOME: directory}});
  let output = "";
  daemon.stdout.on("data", (data) => { output += data; });
  const port = await until(() => output.match(/127\.0\.0\.1:(\d+)/)?.[1], "daemon startup");
  const origin = "http://127.0.0.1:" + port;
  const repoRoot = new URL("..", import.meta.url).pathname;
  const catalog = JSON.parse(await readFile(join(repoRoot, "locales", "ru.json"), "utf8"));
  const token = (await (await fetch(origin + "/api/state")).json()).token;
  await fetch(origin + "/api/settings", {
    method: "PUT",
    headers: {"Content-Type": "application/json", "X-VibeTool-Token": token},
    body: JSON.stringify({language: "ru"}),
  });

  const browser = child(process.env.CHROME || "/usr/bin/google-chrome",
    ["--headless=new", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run",
      "--no-default-browser-check", "--remote-debugging-port=0",
      "--user-data-dir=" + join(directory, "chrome"), "about:blank"]);
  const debugPort = await until(async () =>
    (await readFile(join(directory, "chrome", "DevToolsActivePort"), "utf8")).split("\n")[0], "chrome");
  const pages = await (await fetch("http://127.0.0.1:" + debugPort + "/json")).json();
  socket = new WebSocket(pages.find((page) => page.type === "page").webSocketDebuggerUrl);
  await new Promise((done, fail) => { socket.onopen = done; socket.onerror = fail; });
  let nextId = 0;
  const pending = new Map();
  socket.onmessage = (event) => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const pair = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) pair.reject(new Error(JSON.stringify(message.error)));
      else pair.resolve(message.result);
    }
  };
  const cdp = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, {resolve, reject});
    socket.send(JSON.stringify({id, method, params}));
  });
  const evaluate = async (expression) => {
    const result = await cdp("Runtime.evaluate", {expression, returnByValue: true, awaitPromise: true});
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
    return result.result.value;
  };

  await cdp("Runtime.enable");
  await cdp("Emulation.setDeviceMetricsOverride", {width: 1280, height: 1000, deviceScaleFactor: 1, mobile: false});
  await cdp("Page.navigate", {url: origin});
  await until(() => evaluate('document.documentElement.lang==="ru"'), "Russian interface");

  for (const width of [1450, 1280, 1000, 760, 600, 430, 390, 340]) {
    await cdp("Emulation.setDeviceMetricsOverride", {width, height: 1000, deviceScaleFactor: 1, mobile: false});
    await delay(120);
    const overflow = await evaluate("document.documentElement.scrollWidth<=innerWidth");
    if (!overflow) {
      console.log("metrics:", await evaluate(`JSON.stringify({innerWidth, scrollWidth: document.documentElement.scrollWidth, bodyScroll: document.body.scrollWidth, widest: [...document.querySelectorAll("*")].map(el=>({t:el.tagName,c:el.className,w:Math.round(el.getBoundingClientRect().right)})).sort((a,b)=>b.w-a.w).slice(0,5)})`));
    }
    assert.equal(overflow, true, "horizontal overflow at " + width);
  }

  // Draft preservation: assigning a key, switching language, draft must survive.
  const cell = '[data-gesture-control="top"][data-gesture="single"] strong';
  await evaluate(`document.querySelector('[data-category="chars"]').click()`);
  await delay(100);
  await evaluate(`document.querySelector('[data-key="A"]').click()`);
  await delay(150);
  const draftBefore = await evaluate(`document.querySelector('${cell}').textContent`);
  assert.match(draftBefore, /A/, "draft assignment applied");
  assert.equal(await evaluate('document.getElementById("dirty").textContent'),
    catalog["ui.unsaved_changes"]);

  await evaluate(`(()=>{const select=document.getElementById("language");
    select.value="en";select.dispatchEvent(new Event("change"));})()`);
  await until(() => evaluate('document.documentElement.lang==="en"'), "language switch");

  const draftAfter = await evaluate(`document.querySelector('${cell}').textContent`);
  assert.equal(draftAfter, draftBefore, "draft survives the language switch");
  const english = JSON.parse(await readFile(join(repoRoot, "locales", "en.json"), "utf8"));
  assert.equal(await evaluate('document.getElementById("dirty").textContent'),
    english["ui.unsaved_changes"]);

  await evaluate(`(()=>{const select=document.getElementById("language");
    select.value="ru";select.dispatchEvent(new Event("change"));})()`);
  await until(() => evaluate('document.documentElement.lang==="ru"'), "language back to Russian");
  assert.equal(await evaluate(`document.querySelector('${cell}').textContent`), draftBefore,
    "draft survives the second switch as well");

  // Microphone indicator reacts to voice state changes (same events a key press produces).
  assert.match(await evaluate('document.getElementById("mic-indicator").className'), /mic-status idle/);
  await fetch(origin + "/api/voice/test", {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-VibeTool-Token": token},
    body: JSON.stringify({operation: "start"}),
  });
  await until(async () => !/mic-status idle/.test(
    await evaluate('document.getElementById("mic-indicator").className')), "mic reacts to recording");
  await fetch(origin + "/api/voice/test", {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-VibeTool-Token": token},
    body: JSON.stringify({operation: "cancel"}),
  });
  await until(async () => /mic-status idle/.test(
    await evaluate('document.getElementById("mic-indicator").className')), "mic returns to idle");

  // Theme switching: light palette applied and persisted through the API.
  await evaluate(`(()=>{const select=document.getElementById("theme");
    select.value="light";select.dispatchEvent(new Event("change"));})()`);
  await until(() => evaluate('document.documentElement.dataset.theme==="light"'), "light theme applied");
  const settings = await (await fetch(origin + "/api/settings")).json();
  assert.equal(settings.theme, "light");
  await cdp("Emulation.setDeviceMetricsOverride", {width: 1280, height: 1000, deviceScaleFactor: 1, mobile: false});
  assert.equal(await evaluate("document.documentElement.scrollWidth<=innerWidth"), true, "light theme overflow");

  for (const page of ["workspace", "voice", "settings"]) {
    await cdp("Emulation.setDeviceMetricsOverride", {width: 1280, height: 1000, deviceScaleFactor: 1, mobile: false});
    await evaluate(`document.querySelector('[data-page="${page}"]').click()`);
    await delay(150);
    assert.equal(await evaluate("document.documentElement.scrollWidth<=innerWidth"), true,
      "horizontal overflow on " + page);
    const leftover = await evaluate(
      `(document.body.innerText.match(/[\\u4e00-\\u9fff]+/g)||[]).join(" | ")`);
    if (leftover) console.log("leftover on " + page + ": " + leftover);
    assert.equal(leftover, "", "Chinese leftovers on " + page);
  }

  const translated = await evaluate(
    "document.querySelector('[data-page=\"workspace\"]').textContent");
  assert.match(translated, /[А-Яа-я]/);
  console.log("russian layout ok");
} finally {
  for (const handle of children) {
    try { handle.kill(); } catch {}
  }
  socket?.close();
  try { await rm(directory, {recursive: true, force: true}); } catch {}
}
