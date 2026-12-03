# Contract: tray menu

**Feature**: `008-desktop-shell`

The tray is an optional surface. When the desktop provides an indicator (GNOME with the
AppIndicator extension on Ubuntu), the shell creates one entry with the following menu. When no
indicator is available, the window carries the same actions.

## Menu items

| Order | Label (ru) | Action | Enabled |
|-------|------------|--------|---------|
| 1 | Открыть VibeTool | Show and focus the window | always |
| 2 | Статус: <connected/disconnected> · <profile> · <voice> | None (informational) | always |
| 3 | Запустить драйвер | Start `vibetool.service` if stopped | driver stopped |
| 4 | Остановить драйвер | Stop `vibetool.service` (explicit action) | driver running |
| 5 | Запускать при входе | Toggle autostart; checkmark reflects the entry | always |
| 6 | Выход | Quit the shell; driver keeps running | always |

## Rules

- Clicking the icon (not the menu) toggles the window: hidden → show/focus; visible → hide.
- "Остановить драйвер" asks for confirmation and is the only tray action that stops the driver.
- "Выход" never stops the driver and never touches other services.
- Status updates at most once per second and stops when the window and driver are both gone.
- The tray tooltip carries the same status line as item 2.
- The menu is rebuilt when the language changes; labels come from the existing catalogs.
