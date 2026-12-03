import { spawn } from "node:child_process"

export const DRIVER_URL = "http://127.0.0.1:8765/"
export const DRIVER_SERVICE = "vibetool.service"

export type DriverState = "starting" | "online" | "offline"

export type DriverSnapshot = {
  profile?: string
  active_profile?: string
  device?: { connected?: boolean } | null
  voice?: { state?: string } | null
}

export type Runner = (command: string, args: string[]) => Promise<boolean>

export const run: Runner = (command, args) =>
  new Promise((resolve) => {
    try {
      const child = spawn(command, args, { stdio: "ignore", detached: false })
      child.on("error", () => resolve(false))
      child.on("exit", (code) => resolve(code === 0))
    } catch {
      resolve(false)
    }
  })

export class DriverClient {
  readonly url: string
  private fetchImpl: typeof fetch
  private runner: Runner
  private sleep: (ms: number) => Promise<void>
  private started = false

  constructor(
    url = DRIVER_URL,
    fetchImpl: typeof fetch = fetch,
    runner: Runner = run,
    sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms)),
  ) {
    this.url = url
    this.fetchImpl = fetchImpl
    this.runner = runner
    this.sleep = sleep
  }

  async state(timeoutMs = 1200): Promise<DriverSnapshot | null> {
    try {
      const response = await this.fetchImpl(this.url + "api/state", {
        signal: AbortSignal.timeout(timeoutMs),
        cache: "no-store",
      })
      if (!response.ok) return null
      return (await response.json()) as DriverSnapshot
    } catch {
      return null
    }
  }

  async reachable(): Promise<boolean> {
    return (await this.state()) !== null
  }

  /** Start the driver if needed. Never stops it. */
  async ensureRunning(): Promise<DriverState> {
    if (await this.reachable()) return "online"
    this.started = true
    if (await this.runner("systemctl", ["--user", "start", DRIVER_SERVICE])) {
      for (let attempt = 0; attempt < 20; attempt++) {
        await this.sleep(500)
        if (await this.reachable()) return "online"
      }
    }
    try {
      const child = spawn("/usr/bin/vibetool", [], { detached: true, stdio: "ignore" })
      child.unref()
    } catch {
      return "offline"
    }
    for (let attempt = 0; attempt < 20; attempt++) {
      await this.sleep(500)
      if (await this.reachable()) return "online"
    }
    return "offline"
  }

  /** Explicit tray action only; quitting the shell must never call this. */
  async stop(): Promise<boolean> {
    return this.runner("systemctl", ["--user", "stop", DRIVER_SERVICE])
  }

  didStart(): boolean {
    return this.started
  }
}
