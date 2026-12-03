import { app, BrowserWindow, shell } from "electron"
import { join } from "node:path"
import { DRIVER_URL } from "./driver"
import { classifyNavigation } from "./navigation"
import { t } from "./i18n"
import type { DesktopSettings, WindowState } from "./settings"

export type WindowHooks = {
  isQuitting: () => boolean
  save: (state: WindowState) => void
  trayAvailable: () => boolean
}

function errorPage(): string {
  const message = t("ui.desktop.offline")
  const retry = t("ui.desktop.retry")
  return `data:text/html;charset=utf-8,${encodeURIComponent(
    `<html><body style="font:14px sans-serif;background:#191e1f;color:#e8e3dc;padding:32px">` +
      `<h2>VibeTool</h2><p>${message}</p>` +
      `<p><a style="color:#e0b46a" href="${DRIVER_URL}">${retry}</a></p></body></html>`,
  )}`
}

export function createWindow(settings: DesktopSettings, hidden: boolean, hooks: WindowHooks): BrowserWindow {
  const state = settings.window
  const window = new BrowserWindow({
    x: state.x ?? undefined,
    y: state.y ?? undefined,
    width: state.width,
    height: state.height,
    show: false,
    autoHideMenuBar: true,
    title: "VibeTool",
    backgroundColor: "#191e1f",
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: join(__dirname, "preload.cjs"),
      webSecurity: true,
    },
  })

  window.webContents.on("console-message", (event) => {
    const details = event as unknown as { level?: string; message?: string }
    if (details.level === "error" || details.level === "warning") {
      console.error("[renderer]", details.message)
    }
  })

  window.webContents.setWindowOpenHandler(({ url }) => {
    if (classifyNavigation(url) === "external") void shell.openExternal(url)
    return { action: "deny" }
  })

  const guard = (event: Electron.Event, url: string) => {
    const kind = classifyNavigation(url)
    if (kind === "allow") return
    event.preventDefault()
    if (kind === "external") void shell.openExternal(url)
  }
  window.webContents.on("will-navigate", guard)
  window.webContents.on("will-redirect", guard)

  window.webContents.on("did-fail-load", (_event, code, _description, url, isMainFrame) => {
    if (isMainFrame && code !== -3 && url.startsWith(DRIVER_URL)) void window.loadURL(errorPage())
  })

  window.once("ready-to-show", () => {
    if (state.maximized) window.maximize()
    if (!hidden) showWindow(window)
  })

  window.on("close", (event) => {
    if (hooks.isQuitting()) return
    if (hooks.trayAvailable()) {
      event.preventDefault()
      window.hide()
      return
    }
    hooks.save(capture(window))
  })

  void window.loadURL(DRIVER_URL)
  return window
}

export function capture(window: BrowserWindow): WindowState {
  const bounds = window.isMaximized() ? window.getNormalBounds() : window.getBounds()
  return {
    x: bounds.x,
    y: bounds.y,
    width: Math.max(800, bounds.width),
    height: Math.max(600, bounds.height),
    maximized: window.isMaximized(),
  }
}

export function showWindow(window: BrowserWindow): void {
  if (window.isMinimized()) window.restore()
  // Do not use always-on-top here: it can cover the target application and
  // make the compositor keep the settings window above OpenCode.
  window.show()
  window.moveTop()
  window.focus()
  app.focus({ steal: true })
}
