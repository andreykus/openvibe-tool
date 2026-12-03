import { describe, expect, it } from "vitest"
import { classifyNavigation } from "../src/navigation"

describe("navigation policy", () => {
  it("keeps the local UI inside the window", () => {
    expect(classifyNavigation("http://127.0.0.1:8765/")).toBe("allow")
    expect(classifyNavigation("http://127.0.0.1:8765/#voice")).toBe("allow")
  })

  it("opens web links externally and blocks other schemes", () => {
    expect(classifyNavigation("https://opencode.ai/docs")).toBe("external")
    expect(classifyNavigation("file:///etc/passwd")).toBe("block")
    expect(classifyNavigation("javascript:alert(1)")).toBe("block")
  })
})
