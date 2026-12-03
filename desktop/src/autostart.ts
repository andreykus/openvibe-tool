import { chmodSync, existsSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeSync, openSync, closeSync, fsyncSync } from "node:fs"
import { dirname, join } from "node:path"
import { homedir } from "node:os"

export function autostartPath(env: NodeJS.ProcessEnv = process.env): string {
  const base = env.XDG_CONFIG_HOME || join(env.HOME || homedir(), ".config")
  return join(base, "autostart", "bushoff-ulanzi.desktop")
}

/** Contract: specs/008-desktop-shell/contracts/autostart-entry.md */
export const ENTRY = `[Desktop Entry]
Type=Application
Name=VibeTool
Comment=Start the VibeTool desktop shell for the Ulanzi AU05 deck
Exec=/usr/bin/vibetool-desktop --hidden
Icon=vibetool
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
Categories=Utility;
`

export function enabled(path = autostartPath()): boolean {
  return existsSync(path)
}

function writeAtomic(path: string, content: string): void {
  mkdirSync(dirname(path), { recursive: true })
  const temporary = `${path}.tmp-${process.pid}`
  const fd = openSync(temporary, "w", 0o644)
  try {
    writeSync(fd, content)
    fsyncSync(fd)
  } finally {
    closeSync(fd)
  }
  chmodSync(temporary, 0o644)
  renameSync(temporary, path)
}

export function setEnabled(value: boolean, path = autostartPath()): void {
  if (value) {
    writeAtomic(path, ENTRY)
  } else if (existsSync(path)) {
    unlinkSync(path)
  }
}

/** Reconcile a missing or stale entry with the saved preference. */
export function reconcile(desired: boolean, path = autostartPath()): void {
  const current = enabled(path)
  if (desired && !current) writeAtomic(path, ENTRY)
  if (!desired && current) unlinkSync(path)
}

export function read(path = autostartPath()): string | null {
  try {
    return readFileSync(path, "utf8")
  } catch {
    return null
  }
}
