import test from "node:test"
import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"

const root = new URL("../", import.meta.url)
const source = await readFile(new URL("contrib/opencode-vibetool-voice/tui.tsx", root), "utf8")
const manifest = JSON.parse(await readFile(new URL("contrib/opencode-vibetool-voice/package.json", root), "utf8"))

test("the TUI part is exported next to the desktop part", () => {
  assert.equal(manifest.exports["./tui"], "./tui.tsx")
  assert.equal(manifest.exports["./gui-experimental"], "./gui.cjs")
  assert.ok(manifest.files.includes("tui.tsx"))
  assert.ok(manifest.files.includes("gui.cjs"))
})

test("the TUI part declares its own id and imports the TUI SDK", () => {
  assert.match(source, /from "@opencode\/plugin\/tui"/)
  assert.match(source, /id:\s*"vibetool-voice\.tui"/)
})

test("it polls the daemon and claims transcripts once", () => {
  assert.match(source, /127\.0\.0\.1:8765/)
  assert.match(source, /\/api\/voice`/)
  assert.match(source, /\/api\/voice\/claim`/)
  assert.match(source, /method:\s*"POST"/)
})

test("it inserts through the built-in paste command and the clipboard", () => {
  assert.match(source, /dispatch\("prompt\.paste"\)/)
  assert.match(source, /wl-copy/)
  assert.match(source, /xclip/)
  assert.match(source, /copyToClipboardOSC52/)
})

test("it does not insert outside the prompt or send the message", () => {
  assert.match(source, /context\.ui\.router\.current\(\)\.type/)
  assert.match(source, /route !== "session" && route !== "home"/)
  assert.doesNotMatch(source, /session\.prompt\(/)
})

test("the footer indicator and the /voice command are registered", () => {
  assert.match(source, /prompt\.footer\.status/)
  assert.match(source, /slash:\s*\{\s*name:\s*"voice"/)
  assert.match(source, /palette:\s*true/)
})

test("the plugin cleans up its timer", () => {
  assert.match(source, /clearInterval\(timer\)/)
  assert.match(source, /return \(\) => \{/)
})
