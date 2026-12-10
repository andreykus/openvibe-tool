# Data Model: фоновый перехват аудио и запись созвонов

**Дата**: 2026-12-09
**Основание**: [spec.md](./spec.md), [research.md](./research.md)

## Сущности

### 1. CallRecording (запись созвона)

Хранится как `<id>.json` рядом с `<id>.wav` в
`$XDG_DATA_HOME/vibetool/calls/`.

| Поле | Тип | Обязательно | Правило |
|------|-----|-------------|---------|
| `id` | string | да | `YYYYMMDD-HHMMSS-xxxxxx` (hex), уникален, regex `^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$` |
| `name` | string | да | по умолчанию `Созвон DD.MM.YYYY HH:MM`, ≤ 100 символов |
| `created_at` | number | да | epoch seconds, момент старта |
| `duration_ms` | integer | да | из WAV при финализации, 0 пока идёт запись |
| `size_bytes` | integer | да | размер WAV |
| `status` | enum | да | `recording`, `recovered`, `transcribing`, `ready`, `error` |
| `transcript` | string | да | текст или `""` |
| `backend` | string | да | `""` = как в `voice`; иначе один из бэкендов диктофона |
| `error` | string | да | `""` или причина остановки |
| `sources` | object | да | `{"mic": {...}, "system": {...}}` — снимок выбора |
| `levels` | object | нет | `{"mic": dBFS|null, "system": dBFS|null}` — пиковый уровень каждой стороны; отсутствует у восстановленных записей |

`status` отражает жизненный цикл, но не является единственным источником правды:
файл на диске и метаданные сверяются при старте.

**Инварианты**

- `status = recording` ⇒ существует `<id>.raw`; `<id>.wav` ещё нет.
- `status ∈ {ready, error, recovered}` ⇒ существует `<id>.wav`.
- `duration_ms ≈ 0` только у `recording`.
- Аудио не удаляется автоматически; удаление — явная операция.

### 2. SourceSnapshot (снимок источника)

Внутри `sources.mic` и `sources.system`.

| Поле | Тип | Правило |
|------|-----|---------|
| `name` | string | имя узла PulseAudio (`alsa_input...`, `alsa_output....monitor`) |
| `description` | string | человекочитаемое имя на момент старта |
| `default` | boolean | был ли выбран системный вариант |

Для `system` дополнительно:

| Поле | Тип | Правило |
|------|-----|---------|
| `sink` | string | имя sink'а, чей monitor записан |
| `monitor` | string | `<sink>.monitor` |

### 3. AudioDevice (устройство)

Не хранится, вычисляется по запросу.

| Поле | Тип | Источник |
|------|-----|----------|
| `name` | string | `pactl list short sources/sinks`, fallback `pw-dump` |
| `description` | string | `node.description` / `Description` |
| `kind` | enum | `source`, `sink` |
| `is_monitor` | boolean | имя оканчивается на `.monitor` |
| `is_default` | boolean | совпадает с default source/sink |
| `available` | boolean | узел присутствует в текущем графе |

Правила выбора:

- `callrec.source = ""` → default source, но **не** AU05 по предпочтению
  `voice.py` (дека далеко от рта).
- `callrec.sink = ""` → default sink, monitor = `<sink>.monitor`.
- Если у выбранного sink'а нет monitor-источника → `available=false`,
  `reason="monitor_unavailable"`.

### 4. ProbeResult (проверка источников)

Не хранится, возвращается API.

| Поле | Тип | Правило |
|------|-----|---------|
| `duration_ms` | integer | фактическая длительность замера, 1000–2000 |
| `mic` | object | `{level_dbfs, ok, reason}` |
| `system` | object | `{level_dbfs, ok, reason}` |
| `suggestions` | array | список `{kind, name, description, level_dbfs}` для замены молчащего источника |

`ok=false`, если пик ниже порога тишины (например, −50 dBFS) или источник
недоступен. Probe не меняет настройки и не запускает запись.

### 5. RecordingSession (сессия, только в памяти)

| Поле | Тип | Смысл |
|------|-----|-------|
| `state` | enum | `idle`, `recording`, `finalizing` |
| `id` | string | текущая запись |
| `started_at` | float | `time.monotonic()` |
| `deadline` | float | старт + `max_seconds` |
| `recorders` | list | два `Popen` (`mic`, `system`) |
| `mixer` | thread | читает оба stdout, пишет raw |
| `generation` | integer | защита от гонок при stop/start |
| `error` | string | причина остановки |

Переходы:

```text
idle --start--> recording --stop/limit/disk/stream_end--> finalizing
finalizing --wav ready--> transcribing --worker--> ready | error
recording --crash--> (restart) recovered
```

Повторный `start` при `recording` → `busy` (ошибка, не второй файл).

### 6. Конфигурация `callrec`

Секция в `~/.config/vibetool/config.json`; ключи фиксированы, лишние
запрещены (как у `voice`/`dictaphone`).

```json
{
  "callrec": {
    "source": "",
    "sink": "",
    "max_seconds": 10800,
    "backend": "",
    "auto_transcribe": true,
    "beep": true
  }
}
```

| Ключ | Тип | Правило |
|------|-----|---------|
| `source` | string | имя источника или `""`; ≤ 512 |
| `sink` | string | имя sink'а или `""`; ≤ 512 |
| `max_seconds` | integer | 60…10800 |
| `backend` | string | `""` или известный бэкенд диктофона |
| `auto_transcribe` | boolean | запускать распознавание после записи |
| `beep` | boolean | сигнал старта/остановки |

Миграция: отсутствующая секция добавляется значениями по умолчанию при загрузке;
существующие профили и записи не затрагиваются.

## Файловая раскладка

```text
$XDG_DATA_HOME/vibetool/
├── recordings/            # существующий диктофон, не трогаем
└── calls/                 # новый каталог, 0700
    ├── 20261209-181500-a1b2c3.raw   # пока идёт запись
    ├── 20261209-181500-a1b2c3.wav
    └── 20261209-181500-a1b2c3.json
```

- Метаданные пишутся атомарно: `.json.tmp` → `replace`.
- `.backend.json` (конфиг распознавания) создаётся на время воркера и удаляется.
- Права каталога и файлов — `0700`/`0600`.

## Связи

- `CallRecording` 1—1 `WAV` и 1—1 `JSON`.
- `CallRecording.sources` — снимок `AudioDevice` на момент старта (не ссылка).
- `RecordingSession` создаёт ровно один `CallRecording` за цикл.
- `ProbeResult` ссылается на `AudioDevice` по имени, но не сохраняется.
