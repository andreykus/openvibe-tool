# HTTP API Contract: запись созвонов

**Дата**: 2026-12-09
**Базовый URL**: `http://127.0.0.1:8765`
**Формат**: JSON (`application/json; charset=utf-8`), кроме аудио/текста.
**Аутентификация**: как у остального API — локальный Host/Origin + write-token
для изменяющих запросов (`POST`/`PATCH`/`DELETE`).

Стиль повторяет диктофон (`/api/dictaphone`, `/api/recordings`), чтобы UI и
клиенты не обзавелись вторым способом работы.

## Состояние

### GET `/api/calls/state`

```json
{
  "state": "recording",
  "id": "20261209-181500-a1b2c3",
  "elapsed": 42,
  "error": "",
  "max_seconds": 10800
}
```

`state`: `idle` | `recording` | `finalizing`.

## Управление

### POST `/api/calls`

```json
{"operation": "start"}
```

`operation`: `start` | `stop` | `toggle`. Ответ:

```json
{"ok": true, "call": {"state": "recording", "id": "...", "elapsed": 0, "error": "", "max_seconds": 10800}}
```

Ошибки:

| Код | Условие | Тело |
|-----|---------|------|
| 400 | неизвестная операция | `{"error": "Unknown call operation"}` |
| 400 | уже идёт запись (при `start`) | `{"error": "Recording already in progress"}` |
| 400 | нет PulseAudio-совместимого сервера / нет рекордера | `{"error": "Audio capture unavailable"}` |
| 400 | выбранный sink без monitor | `{"error": "Output monitor unavailable"}` |
| 403 | нет write-token | `{"error": "Missing write token"}` |

## Устройства

### GET `/api/calls/devices`

```json
{
  "sources": [
    {"name": "alsa_input.pci-0000_00_1f.3.analog-stereo", "description": "Built-in Audio", "kind": "source", "is_monitor": false, "is_default": true, "available": true},
    {"name": "alsa_output.pci-0000_00_1f.3.analog-stereo.monitor", "description": "Monitor of Built-in Audio", "kind": "source", "is_monitor": true, "is_default": true, "available": true}
  ],
  "sinks": [
    {"name": "alsa_output.pci-0000_00_1f.3.analog-stereo", "description": "Built-in Audio", "kind": "sink", "is_monitor": false, "is_default": true, "available": true}
  ],
  "selected": {"source": "", "sink": ""}
}
```

`selected` — сохранённый выбор (`""` = системное по умолчанию). Список
`source` включает monitor-источники, чтобы UI мог показать, что выход доступен.

### POST `/api/calls/probe`

Тело необязательно; можно передать кандидатов без сохранения:

```json
{"source": "", "sink": ""}
```

Ответ:

```json
{
  "duration_ms": 1500,
  "mic": {"level_dbfs": -28.4, "ok": true, "reason": ""},
  "system": {"level_dbfs": null, "ok": false, "reason": "silent"},
  "suggestions": [
    {"kind": "source", "name": "alsa_input.usb-AU05_AU05_202609081030-00.analog-stereo", "description": "AU05 Analog Stereo", "level_dbfs": -21.0}
  ]
}
```

Правила: замер 1–2 с, настройки не меняются, запись не стартует, `suggestions`
не применяются автоматически. Тишина — ниже −50 dBFS.

## Записи

### GET `/api/calls`

```json
{
  "calls": [
    {
      "id": "20261209-181500-a1b2c3",
      "name": "Созвон 09.12.2026 18:15",
      "created_at": 1796907300.0,
      "duration_ms": 1830000,
      "size_bytes": 58560000,
      "status": "ready",
      "transcript": "",
      "backend": "",
      "error": "",
      "audio": "/api/calls/20261209-181500-a1b2c3/audio",
      "text": "/api/calls/20261209-181500-a1b2c3/text"
    }
  ]
}
```

Сортировка — `created_at` по убыванию. `status` включает `recovered`.

### GET `/api/calls/<id>/audio`

WAV (`audio/wav`) с поддержкой `Range` (206/416), как у диктофона.

### GET `/api/calls/<id>/text`

`text/plain; charset=utf-8`; пустой файл, если текста нет.

### POST `/api/calls/<id>/transcribe`

```json
{"ok": true, "call": {"id": "...", "status": "transcribing"}}
```

Повторный запуск при `transcribing` — 400.

### PATCH `/api/calls/<id>`

```json
{"name": "Планёрка с командой"}
```

Ответ: `{"ok": true, "call": {...}}`. Имя ≤ 100 символов, пустое запрещено.

### DELETE `/api/calls/<id>`

Удаляет WAV и JSON; `{"ok": true}`. Во время записи этой записи — 400.

## События

Через существующий SSE/WebSocket-канал публикуются:

| Событие | Данные |
|---------|--------|
| `call` | снимок состояния при старте/остановке/ошибке |
| `calls_changed` | после финализации, переименования, удаления, распознавания |
| `notice` | уведомления: busy, monitor unavailable, disk full |

Формат — как у `dictaphone`/`recordings_changed`; новых механизмов доставки нет.
