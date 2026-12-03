import { ipcRenderer } from "electron"

window.addEventListener("error", (event) => {
  ipcRenderer.send("renderer-error", `${event.message} @ ${event.filename}:${event.lineno}`)
})
window.addEventListener("unhandledrejection", (event) => {
  ipcRenderer.send("renderer-error", `rejection: ${String(event.reason)}`)
})
