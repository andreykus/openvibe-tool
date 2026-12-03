"""WorkBuddy profiles recovered from Studio, plus native CLI interaction profiles."""
import copy

from .config import CONTROLS


def presets():
    result = {}
    for pid, name, knob, description in (
        ("workbuddy-default", "preset.workbuddy.default.name", "SHIFT+ALT+W", "preset.workbuddy.default.description"),
        ("workbuddy-dispatch", "preset.workbuddy.dispatch.name", "CTRL+N", "preset.workbuddy.dispatch.description"),
        ("workbuddy-multitask", "preset.workbuddy.multitask.name", "SHIFT+ALT+W", "preset.workbuddy.multitask.description"),
    ):
        bindings = {
            control: {"single": {"type": "shortcut", "keys": keys, "label": label}}
            for control, keys, label in (
                ("top", "CTRL+D", "preset.label.voice"), ("middle", "ENTER", "preset.label.send"),
                ("bottom", "ESC", "preset.label.stop"),
                ("knob", knob, "preset.label.new_session" if knob == "CTRL+N" else "preset.label.show_workbuddy"),
                ("ccw", "CTRL+LEFTBRACE", "preset.label.prev_task"),
                ("cw", "CTRL+RIGHTBRACE", "preset.label.next_task"),
            )
        }
        if pid == "workbuddy-default":
            bindings["ccw"] = {"single": {"type": "scroll", "direction": "up"}}
            bindings["cw"] = {"single": {"type": "scroll", "direction": "down"}}
        layers = [{"name": "preset.label.main_layer", "bindings": bindings}]
        layers.extend({"name": "Layer %d" % i, "bindings": {
            c: {"single": {"type": "inherit"}} for c in CONTROLS}} for i in range(1, 4))
        result[pid] = {"description": description, "profile": {"name": name, "layers": layers}}
    for pid, name, knob, label, description in (
        ("codex-cli", "Codex CLI", "CTRL+R", "preset.label.search_history", "preset.codex.description"),
        ("claude-code", "Claude Code", "CTRL+O", "preset.label.expand", "preset.claude.description"),
        ("opencode", "OpenCode", "CTRL+P", "preset.label.command_palette", "preset.opencode.description"),
    ):
        layers = copy.deepcopy(result["workbuddy-default"]["profile"]["layers"])
        layers[0]["bindings"] = {
            "top": {"single": {"type": "shortcut", "keys": "RIGHTALT", "mode": "hold", "label": "preset.label.voice"}},
            **{control: {"single": {"type": "shortcut", "keys": keys, "label": title}}
               for control, keys, title in (
                   ("middle", "ENTER", "preset.label.confirm"), ("bottom", "ESC", "preset.label.cancel"),
                   ("knob", knob, label), ("cw", "DOWN", "preset.label.next_history"), ("ccw", "UP", "preset.label.prev_history"))},
        }
        if pid == "opencode":
            # Rotation runs OpenCode commands through the leader key instead of arrows.
            def leader(key, label):
                return {"single": {"type": "macro", "label": label, "steps": [
                    {"type": "shortcut", "keys": "CTRL+X"},
                    {"delay_ms": 60},
                    {"type": "shortcut", "keys": key},
                ]}}
            layers[0]["bindings"]["ccw"] = leader("N", "preset.label.new_session")
            layers[0]["bindings"]["cw"] = leader("C", "preset.label.compact")
        if pid.startswith("opencode"):
            # Built-in push-to-talk works offline (whisper/sherpa/Vosk); fcitx5-vinput
            # users can switch this binding back to a held RIGHTALT shortcut.
            layers[0]["bindings"]["top"] = {
                "single": {"type": "voice", "operation": "ptt", "label": "preset.label.voice"}}
        result[pid] = {"description": description, "profile": {"name": name, "layers": layers}}
    layers = copy.deepcopy(result["workbuddy-default"]["profile"]["layers"])
    layers[0]["bindings"] = {
        "top": {"single": {"type": "dictaphone", "operation": "toggle",
                           "label": "preset.label.dictaphone"}},
        "middle": {"single": {"type": "none"}},
        "bottom": {"single": {"type": "none"}},
        "knob": {"single": {"type": "volume", "operation": "mute"}},
        "cw": {"single": {"type": "volume", "operation": "up"}},
        "ccw": {"single": {"type": "volume", "operation": "down"}},
    }
    result["dictaphone"] = {
        "description": "preset.dictaphone.description",
        "profile": {"name": "preset.dictaphone.name", "layers": layers},
    }
    desktop = copy.deepcopy(result["opencode"])
    desktop["profile"]["name"] = "preset.opencode_desktop.name"
    # The desktop app has no TUI leader. Its own keybinds are mod+t/mod+n
    # (new tab) and alt+arrowup/down (previous/next session). Letter shortcuts
    # only match when the layout produces Latin keys, so the knob uses the
    # app's `opencode://new-session` command through the helper; compact has no
    # keybind, so a held bottom key calls the helper too.
    desktop["profile"]["layers"][0]["bindings"].update({
        "knob": {"single": {"type": "exec",
                            "argv": ["/usr/lib/vibetool/helpers/opencode-ctl"],
                            "payload": "{\"op\":\"session.new-ui\"}",
                            "timeout_s": 10, "label": "preset.label.new_session"}},
        "ccw": {"single": {"type": "shortcut", "keys": "ALT+DOWN",
                           "label": "preset.label.next_session"}},
        "cw": {"single": {"type": "shortcut", "keys": "ALT+UP",
                          "label": "preset.label.prev_session"}},
        "bottom": {
            "single": {"type": "shortcut", "keys": "ESC", "label": "preset.label.cancel"},
            "hold": {"type": "exec",
                     "argv": ["/usr/lib/vibetool/helpers/opencode-ctl"],
                     "payload": "{\"op\":\"session.compact\"}",
                     "timeout_s": 10, "label": "preset.label.compact"},
        },
    })
    result["opencode-desktop"] = {
        "description": "preset.opencode_desktop.description",
        "profile": desktop["profile"],
    }
    for extra, name_key, description_key in (
        ("opencode-voice", "preset.opencode_voice.name", "preset.opencode_voice.description"),
        ("opencode-voice-desktop", "preset.opencode_voice_desktop.name",
         "preset.opencode_voice_desktop.description"),
    ):
        base = "opencode" if extra == "opencode-voice" else "opencode-desktop"
        variant = copy.deepcopy(result[base])
        variant["profile"]["name"] = name_key
        # The application's own voice plugin owns recognition; the deck only sends its hotkey.
        variant["profile"]["layers"][0]["bindings"]["top"] = {
            "single": {"type": "shortcut", "keys": "CTRL+R", "label": "preset.label.voice"}}
        result[extra] = {"description": description_key, "profile": variant["profile"]}

    return copy.deepcopy(result)
