import { app, ipcMain, Menu, nativeTheme, screen, session, type BrowserWindow } from "electron"
import { writeFileSync } from "node:fs"
import { parseArgs, USAGE } from "./cli"
import { SettingsStore, clampWindow, type WindowState } from "./settings"
import { DriverClient } from "./driver"
import { createWindow, capture, showWindow } from "./window"
import { createTray, type TrayHandle } from "./tray"
import * as autostart from "./autostart"
import * as i18n from "./i18n"

app.disableHardwareAcceleration()
ipcMain.on("renderer-error", (_event, message) => console.error("[renderer-error]", message))

const argv = process.argv.slice(1).filter((argument) =>
  argument.startsWith("--") &&
  !argument.startsWith("--remote-") &&
  !argument.startsWith("--ozone") &&
  argument !== "--no-sandbox")
const parsed = parseArgs(argv)
if (!parsed.ok) {
  console.error(parsed.error)
  console.error(USAGE)
  process.exit(2)
}

const options = parsed.ok ? parsed.options : { hidden: false, open: false, version: false, help: false }
if (options.help) {
  console.log(USAGE)
  process.exit(0)
}
if (options.version) {
  console.log(app.getVersion())
  process.exit(0)
}

const lock = app.requestSingleInstanceLock()
if (!lock) {
  process.exit(0)
}

i18n.load()
Menu.setApplicationMenu(null)
nativeTheme.themeSource = i18n.theme() as "dark" | "light" | "system"
const store = new SettingsStore()
let driver: DriverClient
let window: BrowserWindow | null = null
let tray: TrayHandle | null = null
let quitting = false
let timer: NodeJS.Timeout | null = null

function saveGeometry(state: WindowState): void {
  try {
    store.save({ ...store.value, window: state })
  } catch {
    // Geometry is best effort; a read-only home must not kill the app.
  }
}

function setAutostart(value: boolean): void {
  try {
    autostart.setEnabled(value)
    store.save({ ...store.value, autostart: value })
  } catch {
    // Keep running; the tray checkbox reflects the failure on the next open.
  }
}

function quit(): void {
  quitting = true
  if (timer) clearInterval(timer)
  app.quit()
}

async function poll(): Promise<void> {
  if (!tray || !driver) return
  tray.update(await driver.state())
}

app.on("second-instance", (_event, argv) => {
  const incoming = parseArgs(argv.slice(process.defaultApp ? 2 : 1))
  if (window && (!incoming.ok || !incoming.options.hidden)) showWindow(window)
})

app.on("before-quit", () => {
  quitting = true
  if (timer) clearInterval(timer)
  if (window) saveGeometry(capture(window))
})

app.on("window-all-closed", () => {
  if (!tray) app.quit()
})

void app.whenReady().then(async () => {
  await session.defaultSession.clearCache()
  driver = new DriverClient()
  const status = await driver.ensureRunning()

  const displays = screen.getAllDisplays().map((display) => display.workArea)
  store.value.window = clampWindow(store.value.window, displays)

  if (options.hidden) {
    const probe = createTray({
      window: () => window,
      driver,
      settings: () => store.value,
      setAutostart,
      quit,
    })
    if (!probe) {
      app.exit(status === "online" ? 0 : 3)
      return
    }
    tray = probe
  }

  window = createWindow(store.value, options.hidden, {
    isQuitting: () => quitting,
    save: saveGeometry,
    trayAvailable: () => tray !== null,
  })

  if (!tray) {
    tray = createTray({
      window: () => window,
      driver,
      settings: () => store.value,
      setAutostart,
      quit,
    })
  }

  if (store.value.autostart) {
    try {
      autostart.reconcile(true)
    } catch {
      // The tray toggle remains the source of truth for the user.
    }
  }

  if (options.open) showWindow(window)

  await poll()
  timer = setInterval(() => void poll(), 1000)
  if (status === "offline" && !options.hidden) {
    console.warn("vibetool driver is offline; the window shows the retry page")
  }
})
