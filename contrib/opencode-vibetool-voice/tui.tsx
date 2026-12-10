// The OpenCode terminal half of VibeTool: a microphone indicator in the prompt footer
// and a transcript that lands in the prompt without being sent. The deck key records;
// this only mirrors what the daemon reports.
//
// OpenCode exposes no method to write the composer, but it does expose the built-in
// `prompt.paste` command. Writing the transcript to the system clipboard and dispatching
// that command inserts it into the focused prompt, exactly like a manual paste.
//
// Hand-written TSX: OpenCode transpiles the `./tui` part itself, so there is no build
// step and no dependency of ours.

import { Plugin, usePlugin } from "@opencode/plugin/tui"
import { createSignal } from "solid-js"
import { spawn } from "node:child_process"

const DEFAULT_ENDPOINT = "http://127.0.0.1:8765"
const DEFAULT_POLL_MS = 800
const PASTE_DELAY_MS = 220
const CLIPBOARD_TIMEOUT_MS = 2500

type VoiceState = "idle" | "recording" | "transcribing" | "ready" | "error" | "offline"

const STATES = new Set<VoiceState>(["idle", "recording", "transcribing", "ready", "error"])

const LABELS: Record<VoiceState, { ru: string; en: string }> = {
  idle: { ru: "Микрофон свободен", en: "Microphone idle" },
  recording: { ru: "Запись", en: "Recording" },
  transcribing: { ru: "Распознавание", en: "Transcribing" },
  ready: { ru: "Текст готов", en: "Text ready" },
  error: { ru: "Ошибка микрофона", en: "Microphone error" },
  offline: { ru: "VibeTool не отвечает", en: "VibeTool offline" },
}

type Options = {
  endpoint?: string
  pollMs?: number
  clipboard?: "auto" | "wl-copy" | "xclip" | "osc52"
}

const locale = (process.env.LC_ALL || process.env.LC_MESSAGES || process.env.LANG || "").toLowerCase()
const [russian, setRussian] = createSignal(locale === "" || locale.startsWith("ru"))

const string = (key: "noSession" | "noClipboard" | "empty" | "inserted" | "title" | "description") => {
  const ru = {
    noSession: "Откройте сессию: текст лежит в буфере",
    noClipboard: "Не удалось положить текст в буфер",
    empty: "Готового текста пока нет",
    inserted: "Текст вставлен в поле ввода",
    title: "VibeTool: вставить текст из микрофона",
    description: "Вставляет последний распознанный текст в поле ввода",
  }
  const en = {
    noSession: "Open a session: the text is in the clipboard",
    noClipboard: "Could not copy the text",
    empty: "No transcript yet",
    inserted: "Text inserted into the prompt",
    title: "VibeTool: insert the microphone text",
    description: "Inserts the last transcript into the prompt",
  }
  return (russian() ? ru : en)[key]
}

function normalize(state: unknown): VoiceState {
  return typeof state === "string" && STATES.has(state as VoiceState) ? (state as VoiceState) : "idle"
}

function run(command: string, args: readonly string[], value: string) {
  return new Promise<boolean>((resolve) => {
    let settled = false
    const finish = (ok: boolean) => {
      if (settled) return
      settled = true
      resolve(ok)
    }
    let child
    try {
      child = spawn(command, [...args], { stdio: ["pipe", "ignore", "ignore"] })
    } catch {
      finish(false)
      return
    }
    const timer = setTimeout(() => {
      try {
        child.kill()
      } catch {
        // The owner process may already have exited; nothing to clean up.
      }
      finish(false)
    }, CLIPBOARD_TIMEOUT_MS)
    child.on("error", () => {
      clearTimeout(timer)
      finish(false)
    })
    child.on("exit", (code) => {
      clearTimeout(timer)
      finish(code === 0)
    })
    child.stdin.on("error", () => {})
    child.stdin.end(value)
  })
}

function Pill(props: { state: () => VoiceState }) {
  const context = usePlugin()
  const color = () => {
    switch (props.state()) {
      case "recording":
      case "error":
      case "offline":
        return context.theme.text.action.destructive.base
      case "ready":
        return context.theme.text.action.primary.base
      case "transcribing":
        return context.theme.text.muted
      default:
        return context.theme.text.faint
    }
  }
  return <text fg={color()}>{label(props.state())}</text>
}

function label(state: VoiceState) {
  return russian() ? LABELS[state].ru : LABELS[state].en
}

export default Plugin.define({
  id: "vibetool-voice.tui",
  setup(context) {
    const options = (context.options || {}) as Options
    const endpoint = String(options.endpoint || DEFAULT_ENDPOINT).replace(/\/+$/, "")
    const pollMs = Math.max(250, Number(options.pollMs) || DEFAULT_POLL_MS)
    const clipboard = options.clipboard || "auto"

    const [state, setState] = createSignal<VoiceState>("offline")
    let lastText = ""
    let alive = true

    // The daemon owns the product language; follow it instead of guessing from the shell.
    void (async () => {
      try {
        const response = await fetch(`${endpoint}/api/settings`, { cache: "no-store" })
        if (!response.ok) return
        const data = await response.json()
        if (alive && typeof data.language === "string") setRussian(data.language === "ru")
      } catch {
        // Keep the shell locale when the daemon is away.
      }
    })()

    const copy = async (value: string) => {
      if (clipboard === "osc52") return context.renderer.copyToClipboardOSC52(value)
      if (clipboard === "wl-copy") return run("wl-copy", [], value)
      if (clipboard === "xclip") return run("xclip", ["-selection", "clipboard"], value)
      if (process.env.WAYLAND_DISPLAY && (await run("wl-copy", [], value))) return true
      if (process.env.DISPLAY && (await run("xclip", ["-selection", "clipboard"], value))) return true
      return context.renderer.copyToClipboardOSC52(value)
    }

    const insert = async (value: string) => {
      const route = context.ui.router.current().type
      if (route !== "session" && route !== "home") {
        context.ui.toast.show({ message: string("noSession"), variant: "warning" })
        return false
      }
      if (!(await copy(value))) {
        context.ui.toast.show({ message: string("noClipboard"), variant: "error" })
        return false
      }
      await new Promise((resolve) => setTimeout(resolve, PASTE_DELAY_MS))
      if (!alive) return false
      context.keymap.dispatch("prompt.paste")
      return true
    }

    const claim = async (): Promise<string> => {
      try {
        const response = await fetch(`${endpoint}/api/voice/claim`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ app: "opencode-tui" }),
        })
        if (!response.ok) return ""
        const data = await response.json()
        return typeof data.text === "string" ? data.text : ""
      } catch {
        return ""
      }
    }

    const current = async (): Promise<{ state: VoiceState; text: string }> => {
      try {
        const response = await fetch(`${endpoint}/api/voice`, { cache: "no-store" })
        if (!response.ok) throw new Error(`voice endpoint ${response.status}`)
        const data = await response.json()
        return {
          state: normalize(data.state),
          text: typeof data.text === "string" ? data.text : "",
        }
      } catch {
        return { state: "offline", text: "" }
      }
    }

    const poll = async () => {
      const snapshot = await current()
      if (!alive) return
      setState(snapshot.state)
      if (snapshot.state === "ready" && snapshot.text) {
        // Claim first: a running Desktop window must not receive the same transcript.
        const value = await claim()
        if (!value || !alive) return
        lastText = value
        await insert(value)
      }
    }

    void poll()
    const timer = setInterval(() => void poll(), pollMs)

    context.ui.slot({
      append: "prompt.footer.status",
      render: () => <Pill state={() => state()} />,
    })

    context.keymap.layer(() => ({
      mode: "global",
      commands: [
        {
          id: "vibetool-voice.insert",
          title: string("title"),
          description: string("description"),
          group: "VibeTool",
          palette: true,
          slash: { name: "voice" },
          run: async () => {
            const snapshot = await current()
            let value = snapshot.state === "ready" && snapshot.text ? await claim() : ""
            if (!value) value = lastText
            if (!value) {
              context.ui.toast.show({ message: string("empty"), variant: "warning" })
              return
            }
            lastText = value
            if (await insert(value)) {
              context.ui.toast.show({ message: string("inserted"), variant: "success" })
            }
          },
        },
      ],
    }))

    return () => {
      alive = false
      clearInterval(timer)
    }
  },
})
