import { Menu, Tray, dialog, nativeImage, type BrowserWindow, type MenuItemConstructorOptions } from "electron"
import { t } from "./i18n"
import type { DriverClient, DriverSnapshot } from "./driver"
import type { DesktopSettings } from "./settings"

const ICONS: Record<string, string> = {
  idle: "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAANElEQVR4nGNgGLRg2rRp/5Ex2RpJMoiQZoKGUGQAsZpxGjIMDBj4WCDWELya8RlEtEa6AwBnVjSAlsrjDgAAAABJRU5ErkJggg==",
  recording: "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAANElEQVR4nGNgGLTgQZT/f2RMtkaSDCKkmaAhFBlArGachgwDAwY+Fog1BK9mfAYRrZHuAADv0RuQL5uwVAAAAABJRU5ErkJggg==",
  transcribing: "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAANElEQVR4nGNgGLTgwZas/8iYbI0kGURIM0FDKDKAWM04DRkGBgx8LBBrCF7N+AwiWiPdAQD9MU7Az/RDwwAAAABJRU5ErkJggg==",
  ready: "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAANElEQVR4nGNgGLSgf3/Wf2RMtkaSDCKkmaAhFBlArGachgwDAwY+Fog1BK9mfAYRrZHuAACRzzAgZscIxgAAAABJRU5ErkJggg==",
  error: "iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAYAAAAf8/9hAAAANElEQVR4nGNgGLTghI3Nf2RMtkaSDCKkmaAhFBlArGachgwDAwY+Fog1BK9mfAYRrZHuAAD6WvuR+ksmaQAAAABJRU5ErkJggg==",
}

function iconFor(state: string) {
  return nativeImage.createFromDataURL(`data:image/png;base64,${ICONS[state] ?? ICONS.idle}`)
}

export type TrayHooks = {
  window: () => BrowserWindow | null
  driver: DriverClient
  settings: () => DesktopSettings
  setAutostart: (value: boolean) => void
  quit: () => void
}

export type TrayHandle = { tray: Tray; update: (snapshot: DriverSnapshot | null) => void }

export function createTray(hooks: TrayHooks): TrayHandle | null {
  let tray: Tray
  try {
    tray = new Tray(iconFor("idle"))
  } catch {
    return null
  }
  let online = false
  let signature = ""
  let voice = "idle"
  let iconState = ""

  const show = () => {
    const window = hooks.window()
    if (!window) return
    if (window.isVisible()) {
      window.hide()
    } else {
      if (window.isMinimized()) window.restore()
      window.show()
      window.focus()
    }
  }

  const stopDriver = async () => {
    const answer = await dialog.showMessageBox({
      type: "question",
      buttons: [t("ui.desktop.stop_driver"), t("ui.desktop.cancel")],
      defaultId: 1,
      cancelId: 1,
      message: t("ui.desktop.confirm_stop"),
    })
    if (answer.response === 0) await hooks.driver.stop()
  }

  const build = () => {
    const nextSignature = `${online}|${voice}|${hooks.settings().autostart}`
    if (nextSignature === signature) return
    signature = nextSignature
    const template: MenuItemConstructorOptions[] = [
      { label: t("ui.desktop.open"), click: () => {
        const window = hooks.window()
        if (window) {
          if (window.isMinimized()) window.restore()
          window.show()
          window.focus()
        }
      } },
      { label: t("ui.desktop.start_driver"), enabled: !online, click: () => void hooks.driver.ensureRunning() },
      { label: t("ui.desktop.stop_driver"), enabled: online, click: () => void stopDriver() },
      { type: "separator" },
      {
        label: `${t("ui.desktop.autostart")}: ${hooks.settings().autostart ? t("ui.desktop.on") : t("ui.desktop.off")}`,
        type: "checkbox",
        checked: hooks.settings().autostart,
        click: (item) => { hooks.setAutostart(item.checked); signature = ""; build() },
      },
      { type: "separator" },
      { label: t("ui.desktop.quit"), click: () => hooks.quit() },
    ]
    tray.setContextMenu(Menu.buildFromTemplate(template))
  }

  tray.setToolTip("VibeTool")
  tray.on("click", show)
  build()

  return {
    tray,
    update(snapshot) {
      online = snapshot !== null
      voice = snapshot?.voice?.state || "idle"
      if (voice !== iconState) {
        iconState = voice
        tray.setImage(iconFor(voice))
      }
      build()
    },
  }
}
