import { closeSync, existsSync, fsyncSync, mkdirSync, openSync, readFileSync, renameSync, statSync, unlinkSync, writeSync } from "node:fs"
import { dirname, join } from "node:path"
import { homedir } from "node:os"

export type WindowState = {
  x: number | null
  y: number | null
  width: number
  height: number
  maximized: boolean
}

export type DesktopSettings = {
  version: 1
  window: WindowState
  autostart: boolean
}

export type Display = { x: number; y: number; width: number; height: number }

export const DEFAULTS: DesktopSettings = {
  version: 1,
  window: { x: null, y: null, width: 1100, height: 820, maximized: false },
  autostart: false,
}

export function settingsPath(env: NodeJS.ProcessEnv = process.env): string {
  const base = env.XDG_CONFIG_HOME || join(env.HOME || homedir(), ".config")
  return join(base, "vibetool", "desktop.json")
}

function integer(value: unknown, name: string, low: number, high: number): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value < low || value > high) {
    throw new Error(`Invalid ${name}`)
  }
  return value
}

function coordinate(value: unknown, name: string): number | null {
  if (value === null) return null
  if (typeof value !== "number" || !Number.isInteger(value)) throw new Error(`Invalid ${name}`)
  return value
}

export function validateSettings(value: unknown): DesktopSettings {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Settings must be an object")
  const root = value as Record<string, unknown>
  const allowed = ["version", "window", "autostart"]
  if (Object.keys(root).some((key) => !allowed.includes(key))) throw new Error("Unknown settings field")
  if (root.version !== 1) throw new Error("Unsupported settings version")
  if (typeof root.autostart !== "boolean") throw new Error("Invalid autostart")
  const window = root.window
  if (!window || typeof window !== "object" || Array.isArray(window)) throw new Error("Invalid window")
  const state = window as Record<string, unknown>
  const windowKeys = ["x", "y", "width", "height", "maximized"]
  if (Object.keys(state).some((key) => !windowKeys.includes(key))) throw new Error("Unknown window field")
  if (typeof state.maximized !== "boolean") throw new Error("Invalid maximized")
  return {
    version: 1,
    autostart: root.autostart,
    window: {
      x: coordinate(state.x, "x"),
      y: coordinate(state.y, "y"),
      width: integer(state.width, "width", 800, 10000),
      height: integer(state.height, "height", 600, 10000),
      maximized: state.maximized,
    },
  }
}

function overlap(a: { x: number; y: number; width: number; height: number }, b: Display): number {
  const width = Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x)
  const height = Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y)
  return width > 0 && height > 0 ? Math.min(width, height) : 0
}

/** Keep at least 80 px of the window on some display; never resurrect an off-screen rectangle. */
export function clampWindow(state: WindowState, displays: Display[]): WindowState {
  if (state.x === null || state.y === null || displays.length === 0) return state
  const rect = { x: state.x, y: state.y, width: state.width, height: state.height }
  if (displays.some((display) => overlap(rect, display) >= 80)) return state
  const display = displays[0] as Display
  return { ...state, x: display.x + 40, y: display.y + 40 }
}

export class SettingsStore {
  readonly path: string
  error: string | null = null
  value: DesktopSettings = structuredClone(DEFAULTS)

  constructor(path = settingsPath()) {
    this.path = path
    if (!existsSync(path)) return
    try {
      this.value = validateSettings(JSON.parse(readFileSync(path, "utf8")))
    } catch (error) {
      this.error = error instanceof Error ? error.message : String(error)
    }
  }

  save(value: DesktopSettings): DesktopSettings {
    const validated = validateSettings(value)
    mkdirSync(dirname(this.path), { recursive: true, mode: 0o700 })
    const temporary = `${this.path}.tmp-${process.pid}`
    const fd = openSync(temporary, "w", 0o600)
    try {
      writeSync(fd, `${JSON.stringify(validated, null, 2)}\n`)
      fsyncSync(fd)
    } finally {
      closeSync(fd)
    }
    try {
      renameSync(temporary, this.path)
    } catch (error) {
      if (existsSync(temporary)) unlinkSync(temporary)
      throw error
    }
    this.value = validated
    this.error = null
    return validated
  }

  exists(): boolean {
    return existsSync(this.path)
  }

  mode(): number | null {
    try {
      return statSync(this.path).mode & 0o777
    } catch {
      return null
    }
  }
}
