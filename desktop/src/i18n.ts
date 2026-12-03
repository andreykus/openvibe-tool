import { existsSync, readFileSync } from "node:fs"
import { join } from "node:path"
import { homedir } from "node:os"

let catalog: Record<string, string> = {}

export function catalogDir(): string {
  const candidates = [
    process.env.VIBETOOL_LOCALES || "",
    "/usr/lib/vibetool/locales",
    join(process.cwd(), "locales"),
  ].filter(Boolean)
  return candidates.find((candidate) => existsSync(join(candidate, "ru.json"))) || ""
}

export function language(): string {
  const base = process.env.XDG_CONFIG_HOME || join(process.env.HOME || homedir(), ".config")
  try {
    const value = JSON.parse(readFileSync(join(base, "vibetool", "settings.json"), "utf8"))
    if (typeof value.language === "string" && ["ru", "en", "zh"].includes(value.language)) {
      return value.language
    }
  } catch {
    // default below
  }
  return "ru"
}

export function theme(): string {
  const base = process.env.XDG_CONFIG_HOME || join(process.env.HOME || homedir(), ".config")
  try {
    const value = JSON.parse(readFileSync(join(base, "vibetool", "settings.json"), "utf8"))
    if (["dark", "light", "system"].includes(value.theme)) return value.theme
  } catch {
    // default below
  }
  return "dark"
}

export function load(): void {
  const directory = catalogDir()
  if (!directory) return
  try {
    catalog = JSON.parse(readFileSync(join(directory, `${language()}.json`), "utf8"))
  } catch {
    catalog = {}
  }
}

export function t(key: string, params: Record<string, string> = {}): string {
  const value = catalog[key] ?? key
  return value.replace(/\{([a-z][a-z0-9_]*)\}/g, (match, name: string) => params[name] ?? match)
}
