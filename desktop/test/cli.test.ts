import { describe, expect, it } from "vitest"
import { parseArgs } from "../src/cli"

describe("command line", () => {
  it("parses the supported flags", () => {
    const result = parseArgs(["--hidden", "--open"])
    expect(result).toEqual({ ok: true, options: { hidden: true, open: true, version: false, help: false } })
  })

  it("rejects unknown flags", () => {
    const result = parseArgs(["--nope"])
    expect(result.ok).toBe(false)
    if (!result.ok) expect(result.error).toContain("--nope")
  })
})
