import { describe, expect, it } from "vitest"
import { mkdtempSync, readFileSync, statSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { DEFAULTS, SettingsStore, clampWindow, validateSettings } from "../src/settings"

describe("desktop settings", () => {
  it("accepts the defaults", () => {
    expect(validateSettings(DEFAULTS)).toEqual(DEFAULTS)
  })

  it("rejects unknown keys, wrong version, loose booleans and sizes", () => {
    expect(() => validateSettings({ ...DEFAULTS, extra: true })).toThrow()
    expect(() => validateSettings({ ...DEFAULTS, version: 2 })).toThrow()
    expect(() => validateSettings({ ...DEFAULTS, autostart: 1 })).toThrow()
    const small = { ...DEFAULTS, window: { ...DEFAULTS.window, width: 200 } }
    expect(() => validateSettings(small)).toThrow()
  })

  it("clamps an off-screen window into the visible display", () => {
    const state = { ...DEFAULTS.window, x: 9000, y: 9000 }
    const clamped = clampWindow(state, [{ x: 0, y: 0, width: 1920, height: 1080 }])
    expect(clamped.x).toBe(40)
    expect(clamped.y).toBe(40)
  })

  it("keeps a visible window untouched", () => {
    const state = { ...DEFAULTS.window, x: 100, y: 80 }
    expect(clampWindow(state, [{ x: 0, y: 0, width: 1920, height: 1080 }])).toBe(state)
  })

  it("writes an atomic 0600 file", () => {
    const directory = mkdtempSync(join(tmpdir(), "vibetool-desktop-"))
    const path = join(directory, "desktop.json")
    const store = new SettingsStore(path)
    store.save({ ...DEFAULTS, autostart: true })
    expect(JSON.parse(readFileSync(path, "utf8")).autostart).toBe(true)
    expect(statSync(path).mode & 0o777).toBe(0o600)
  })
})
