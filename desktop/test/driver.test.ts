import { describe, expect, it, vi } from "vitest"
import { DriverClient } from "../src/driver"

const snapshot = { profile: "opencode-desktop", device: { connected: true }, voice: { state: "idle" } }

describe("driver client", () => {
  it("uses the fixed local endpoint", async () => {
    const fetchImpl = vi.fn(async (..._args: unknown[]) => new Response(JSON.stringify(snapshot), { status: 200 }))
    const client = new DriverClient("http://127.0.0.1:8765/", fetchImpl as unknown as typeof fetch,
      async () => true, async () => {})
    expect(await client.state()).toEqual(snapshot)
    expect(fetchImpl.mock.calls[0]?.[0]).toBe("http://127.0.0.1:8765/api/state")
  })

  it("starts the service once and never stops it on ensure", async () => {
    let reachable = false
    const fetchImpl = vi.fn(async (..._args: unknown[]) => reachable
      ? new Response(JSON.stringify(snapshot), { status: 200 })
      : new Response("", { status: 503 }))
    const calls: string[][] = []
    const runner = async (command: string, args: string[]) => {
      calls.push([command, ...args])
      reachable = true
      return true
    }
    const client = new DriverClient("http://127.0.0.1:8765/", fetchImpl as unknown as typeof fetch,
      runner, async () => { await Promise.resolve() })
    expect(await client.ensureRunning()).toBe("online")
    expect(calls).toEqual([["systemctl", "--user", "start", "vibetool.service"]])
    expect(client.didStart()).toBe(true)
  })

  it("stops only when asked explicitly", async () => {
    const calls: string[][] = []
    const client = new DriverClient("http://127.0.0.1:8765/",
      vi.fn() as unknown as typeof fetch,
      async (command, args) => { calls.push([command, ...args]); return true },
      async () => {})
    await client.stop()
    expect(calls).toEqual([["systemctl", "--user", "stop", "vibetool.service"]])
  })
})
