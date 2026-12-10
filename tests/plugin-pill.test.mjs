// Loads the OpenCode pill exactly as the desktop app does: a CommonJS bundle evaluated
// with a `require` shim for the modules the app provides.
import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import test from "node:test"

const code = await readFile(new URL("../contrib/opencode-vibetool-voice/gui.cjs", import.meta.url), "utf8")

function load() {
  const intervals = []
  const added = []
  const logs = []
  const inserted = []
  const definition = { default: undefined }

  const module = { exports: definition }
  const require = (name) => {
    if (name === "@opencode/plugin/gui") {
      return { Plugin: { define: (value) => value }, ComposerPill: { name: "composer-pill" }, TitlebarItem: { name: "titlebar-item" } }
    }
    if (name === "solid-js") {
      return {
        createSignal(initial) {
          let value = initial
          return [() => value, (next) => { value = next }]
        },
      }
    }
    throw new Error("unexpected module: " + name)
  }

  const previous = {
    fetch: globalThis.fetch,
    setInterval: globalThis.setInterval,
    clearInterval: globalThis.clearInterval,
    info: console.info,
    warn: console.warn,
  }
  globalThis.setInterval = (fn) => {
    intervals.push(fn)
    return intervals.length
  }
  globalThis.clearInterval = () => {}
  console.info = (...args) => logs.push(["info", args.join(" ")])
  console.warn = (...args) => logs.push(["warn", args.join(" ")])

  new Function("require", "module", "exports", code)(require, module, module.exports)
  const plugin = module.exports.default
  let currentSession = null
  const ctx = {
    t: (key) => plugin.i18n.ru[key] ?? plugin.i18n.en[key] ?? key,
    add: (registry, value) => added.push({ registry, value }),
    screen: { current: () => ({ composer: { insert: (text) => inserted.push(text) } }) },
    sessions: { current: () => currentSession },
  }
  const cleanup = plugin.setup(ctx)
  return {
    plugin,
    added,
    intervals,
    cleanup,
    logs,
    inserted,
    setSession: (value) => { currentSession = value },
    restore: () => {
      globalThis.fetch = previous.fetch
      globalThis.setInterval = previous.setInterval
      globalThis.clearInterval = previous.clearInterval
      console.info = previous.info
      console.warn = previous.warn
    },
  }
}

function serve(state, claimable) {
  return async (url, options = {}) => {
    if (url.endsWith("/api/voice/claim")) {
      return { ok: true, json: async () => ({ text: claimable ? "проверка связи" : null }) }
    }
    return { ok: true, json: async () => ({ state, text: state === "ready" ? "проверка связи" : "" }) }
  }
}

test("a ready transcript is claimed once and inserted into the composer", async () => {
  const harness = load()
  try {
    assert.equal(harness.added.length, 2)
    const pill = harness.added.find((entry) => entry.registry.name === "composer-pill").value
    assert.equal(pill.id, "vibetool-voice")
    assert.equal(pill.show().label, "VibeTool не отвечает", "offline until the first poll")

    globalThis.fetch = serve("recording", false)
    await harness.intervals[0]()
    assert.deepEqual(pill.show(), {
      label: "Запись",
      icon: "outline-audio",
      tone: "danger",
      title: "Запись",
    })
    assert.deepEqual(harness.inserted, [], "nothing is inserted while recording")

    globalThis.fetch = serve("ready", true)
    await harness.intervals[0]()
    assert.deepEqual(harness.inserted, ["проверка связи "])
    assert.equal(pill.show().label, "Текст готов")

    // Another window claimed it first: the text is gone, nothing is inserted twice.
    globalThis.fetch = serve("ready", false)
    await harness.intervals[0]()
    assert.deepEqual(harness.inserted, ["проверка связи "])
  } finally {
    harness.restore()
  }
})

test("an unknown state reads as idle and a failed poll keeps the pill visible", async () => {
  const harness = load()
  try {
    const pill = harness.added[0].value
    globalThis.fetch = serve("something", false)
    await harness.intervals[0]()
    assert.equal(pill.show().label, "Микрофон свободен")
    assert.equal(pill.show().tone, undefined)

    globalThis.fetch = async () => { throw new Error("offline") }
    await harness.intervals[0]()
    assert.equal(pill.show().label, "VibeTool не отвечает")
    assert.equal(pill.show().tone, "danger")
    assert.ok(harness.logs.some(([level]) => level === "warn"), "the failure is logged for the renderer log")
  } finally {
    harness.restore()
  }
})

test("a draft shows the microphone in the titlebar", () => {
  const harness = load()
  try {
    const item = harness.added.find((entry) => entry.registry.name === "titlebar-item").value
    assert.equal(item().id, "vibetool-voice-draft")
    assert.equal(item().label, "VibeTool не отвечает")
    assert.equal(item().icon, "outline-audio")
    harness.setSession({})
    assert.equal(item(), undefined, "the composer pill takes over once a session mounts")
  } finally {
    harness.restore()
  }
})

test("cleanup stops polling", async () => {
  const harness = load()
  try {
    let cleared = 0
    globalThis.clearInterval = () => { cleared += 1 }
    globalThis.fetch = serve("recording", false)
    await harness.intervals[0]()
    harness.cleanup()
    assert.equal(cleared, 1)

    globalThis.fetch = serve("ready", true)
    await harness.intervals[0]()
    assert.equal(harness.added[0].value.show().label, "Запись", "a stopped plugin never updates")
    assert.deepEqual(harness.inserted, [])
  } finally {
    harness.restore()
  }
})

test("a background desktop window does not steal a ready transcript", async () => {
  let focused = false
  const listeners = {}
  const previous = { window: globalThis.window, document: globalThis.document }
  globalThis.window = {
    addEventListener: (name, fn) => { listeners[name] = fn },
    removeEventListener: (name) => { delete listeners[name] },
  }
  globalThis.document = { hasFocus: () => focused }
  let remaining = 1
  globalThis.fetch = async (url) => {
    if (url.endsWith("/api/voice/claim")) {
      return { ok: true, json: async () => ({ text: remaining-- > 0 ? "текст" : null }) }
    }
    if (url.endsWith("/api/focus")) return { ok: true }
    return { ok: true, json: async () => ({ state: "ready", text: "текст" }) }
  }
  const harness = load()
  try {
    await harness.intervals[0]()
    assert.deepEqual(harness.inserted, [], "an unfocused window leaves the text for the focused one")
    focused = true
    listeners.focus()
    await harness.intervals[0]()
    assert.deepEqual(harness.inserted, ["текст "], "the focused window claims it exactly once")
  } finally {
    harness.restore()
    globalThis.window = previous.window
    globalThis.document = previous.document
  }
})

test("the window reports focus and re-polls when it comes back", async () => {
  const listeners = {}
  const reports = []
  let focused = true
  const previous = { window: globalThis.window, document: globalThis.document }
  globalThis.window = {
    addEventListener: (name, fn) => { listeners[name] = fn },
    removeEventListener: (name) => { delete listeners[name] },
  }
  globalThis.document = { hasFocus: () => focused }
  globalThis.fetch = async (url, options = {}) => {
    if (url.endsWith("/api/focus")) {
      reports.push(JSON.parse(options.body))
      return { ok: true }
    }
    if (url.endsWith("/api/voice/claim")) return { ok: true, json: async () => ({ text: null }) }
    return { ok: true, json: async () => ({ state: "idle", text: "" }) }
  }
  const harness = load()
  try {
    await Promise.resolve()
    assert.deepEqual(reports.at(-1), { app: "opencode-desktop", focused: true })

    focused = false
    listeners.blur()
    assert.deepEqual(reports.at(-1), { app: "opencode-desktop", focused: false })

    focused = true
    listeners.focus()
    assert.deepEqual(reports.at(-1), { app: "opencode-desktop", focused: true })

    harness.cleanup()
    assert.deepEqual(reports.at(-1), { app: "opencode-desktop", focused: false })
  } finally {
    harness.restore()
    globalThis.window = previous.window
    globalThis.document = previous.document
  }
})
