// The OpenCode Desktop half of VibeTool: a composer pill that mirrors the microphone
// badge of the local UI. The deck key records; this only shows what the daemon reports.
//
// Hand-written CommonJS: the app provides `@opencode/plugin/gui` and `solid-js` to the
// bundle, so no build step is involved and the plugin ships as one file.

const { Plugin, ComposerPill, TitlebarItem } = require("@opencode/plugin/gui")
const { createSignal } = require("solid-js")

const ENDPOINT = "http://127.0.0.1:8765/api/voice"
const CLAIM = "http://127.0.0.1:8765/api/voice/claim"
const FOCUS = "http://127.0.0.1:8765/api/focus"
const POLL_MS = 800
const HEARTBEAT_MS = 5000

const TONES = {
  recording: "danger",
  transcribing: "warning",
  ready: "success",
  error: "danger",
  offline: "danger",
}

const STATES = ["idle", "recording", "transcribing", "ready", "error"]

function normalize(state) {
  return STATES.includes(state) ? state : "idle"
}

module.exports = {
  default: Plugin.define({
    i18n: {
      en: {
        "pill.idle": "Microphone idle",
        "pill.recording": "Recording",
        "pill.transcribing": "Transcribing",
        "pill.ready": "Text ready",
        "pill.error": "Microphone error",
        "pill.offline": "VibeTool offline",
      },
      ru: {
        "pill.idle": "Микрофон свободен",
        "pill.recording": "Запись",
        "pill.transcribing": "Распознавание",
        "pill.ready": "Текст готов",
        "pill.error": "Ошибка микрофона",
        "pill.offline": "VibeTool не отвечает",
      },
    },
    setup(ctx) {
      const [voice, setVoice] = createSignal({ state: "offline" })
      let alive = true
      let reachable = null
      let windowFocused = typeof document !== "undefined" && typeof document.hasFocus === "function"
        ? document.hasFocus()
        : true

      const insert = (text) => {
        const screen = ctx.screen && ctx.screen.current ? ctx.screen.current() : undefined
        const composer = screen && screen.composer
        if (!composer || typeof composer.insert !== "function") {
          console.warn("[vibetool] no composer to insert into")
          return
        }
        composer.insert(text + " ")
        console.info("[vibetool] transcript inserted into the composer")
      }

      const claim = async () => {
        try {
          const response = await fetch(CLAIM, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ app: "opencode-desktop" }),
          })
          if (!response.ok) return null
          const data = await response.json()
          return typeof data.text === "string" && data.text ? data.text : null
        } catch {
          return null
        }
      }

      const poll = async () => {
        try {
          const response = await fetch(ENDPOINT, { cache: "no-store" })
          if (!response.ok) throw new Error("voice endpoint " + response.status)
          const data = await response.json()
          if (!alive) return
          if (reachable !== true) {
            reachable = true
            console.info("[vibetool] microphone pill connected")
          }
          setVoice({ state: normalize(data.state) })
          if (data.state === "ready" && data.text && windowFocused) {
            // Claim first: two OpenCode windows must not insert the same transcript.
            const text = await claim()
            if (text && alive) insert(text)
          }
        } catch (error) {
          if (!alive) return
          // Keep the pill visible: a missing pill is indistinguishable from a missing plugin.
          if (reachable !== false) {
            reachable = false
            console.warn("[vibetool] microphone pill cannot reach the daemon:", error && error.message)
          }
          setVoice({ state: "offline" })
        }
      }

      console.info("[vibetool] microphone pill loaded, polling " + ENDPOINT)
      void poll()
      const timer = setInterval(poll, POLL_MS)

      // The daemon cannot read Wayland focus, so the window reports it. Push-to-talk
      // starts only while this window is active; a heartbeat covers a crashed window.
      const reportFocus = (focused) => {
        try {
          void fetch(FOCUS, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ app: "opencode-desktop", focused: !!focused }),
            cache: "no-store",
            keepalive: true,
          }).catch(() => {})
        } catch {
          // Focus reporting is best effort; voice falls back to the legacy behaviour.
        }
      }
      const hasWindow = typeof window !== "undefined" && typeof document !== "undefined"
      const onFocus = () => { windowFocused = true; reportFocus(true); void poll() }
      const onBlur = () => { windowFocused = false; reportFocus(false) }
      const onHide = () => { windowFocused = false; reportFocus(false) }
      let heartbeat = null
      if (hasWindow) {
        window.addEventListener("focus", onFocus)
        window.addEventListener("blur", onBlur)
        window.addEventListener("pagehide", onHide)
        reportFocus(document.hasFocus())
        heartbeat = setInterval(() => {
          if (document.hasFocus()) reportFocus(true)
        }, HEARTBEAT_MS)
      }

      ctx.add(ComposerPill, {
        id: "vibetool-voice",
        order: 10,
        show() {
          const current = voice()
          const label = ctx.t("pill." + current.state)
          return {
            label,
            icon: "outline-audio",
            tone: TONES[current.state],
            title: label,
          }
        },
      })

      // A new session is a draft: the host mounts no session and renders no
      // composer pills until the first message. Keep a microphone indicator in
      // the titlebar for that state, then hand over to the composer pill.
      ctx.add(TitlebarItem, () => {
        if (ctx.sessions.current()) return undefined
        const current = voice()
        const label = ctx.t("pill." + current.state)
        return {
          id: "vibetool-voice-draft",
          label,
          title: label,
          icon: "outline-audio",
          pressed: current.state === "recording",
        }
      })

      return () => {
        alive = false
        clearInterval(timer)
        if (heartbeat !== null) clearInterval(heartbeat)
        if (hasWindow) {
          window.removeEventListener("focus", onFocus)
          window.removeEventListener("blur", onBlur)
          window.removeEventListener("pagehide", onHide)
          reportFocus(false)
        }
      }
    },
  }),
}
