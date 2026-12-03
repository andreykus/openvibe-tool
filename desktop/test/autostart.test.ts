import { describe, expect, it } from "vitest"
import { mkdtempSync, readFileSync, existsSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { ENTRY, enabled, reconcile, setEnabled } from "../src/autostart"

describe("autostart entry", () => {
  it("writes the contracted entry and removes it again", () => {
    const path = join(mkdtempSync(join(tmpdir(), "vibetool-autostart-")), "bushoff-ulanzi.desktop")
    setEnabled(true, path)
    expect(enabled(path)).toBe(true)
    expect(readFileSync(path, "utf8")).toBe(ENTRY)
    expect(readFileSync(path, "utf8")).toContain("Exec=/usr/bin/vibetool-desktop --hidden")
    expect(readFileSync(path, "utf8")).toContain("NoDisplay=true")
    setEnabled(false, path)
    expect(existsSync(path)).toBe(false)
  })

  it("reconciles the saved preference", () => {
    const path = join(mkdtempSync(join(tmpdir(), "vibetool-autostart-")), "entry.desktop")
    reconcile(true, path)
    expect(enabled(path)).toBe(true)
    reconcile(true, path)
    expect(enabled(path)).toBe(true)
    reconcile(false, path)
    expect(enabled(path)).toBe(false)
  })
})
