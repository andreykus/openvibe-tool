# Implementation Plan: фоновый перехват аудио и запись созвонов

**Branch**: `012-background-call-recording` | **Date**: 2026-12-09 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/012-background-call-recording/spec.md`

**Note**: спека имеет статус `Draft` — это закладка. План и артефакты Phase 0–1
описывают дизайн; реализация начинается только после явного решения владельца.

## Summary

Записывать созвон двумя неэксклюзивными потоками: микрофон и monitor системного
выхода. Оба захватываются через PulseAudio-совместимый API (`parec`), сводятся в
демоне в один WAV 16 кГц моно и сохраняются с метаданными рядом с диктофоном, но
отдельно от него. Управление — жест AU05, UI и HTTP API; устройства выбираются
пользователем, проверяются по кнопке; распознавание переиспользует существующий
`transcribe_worker`. Ключевой технический вывод research: нативный
`pw-record --target <sink>` молча пишет микрофон вместо выхода, поэтому monitor
берётся только через `<sink>.monitor`.

## Technical Context

**Language/Version**: Python 3.8+ (только стандартная библиотека) для `vibetool/`;
vanilla ES modules для `web/`; Electron/TypeScript не затрагивается.

**Primary Dependencies**: новых нет. Системные: `parec`/`pactl` из
`pulseaudio-utils` (уже в `Depends`), `pw-dump`/`pw-record` как диагностический
fallback. `ffmpeg`/`sox` не используются.

**Storage**: файловая система, `$XDG_DATA_HOME/vibetool/calls/<id>.raw` →
`<id>.wav` + `<id>.json` (атомарная запись метаданных, права 0700).

**Testing**: `python3 -m pytest -q`, `node --test tests/model.test.mjs`,
`ruff check .`, `sh scripts/build-deb.sh`; новые тесты —
`tests/test_callrec.py`, дополнения в `tests/test_runtime_api.py`.

**Target Platform**: Linux, Ubuntu 20.04–24.04, Wayland как основная сессия;
звук через PulseAudio или `pipewire-pulse`.

**Project Type**: single project — Python-демон + статический веб-UI.

**Performance Goals**: ≤ 5 % одного ядра при записи 16 кГц моно; прирост памяти
≤ 10 % между 1-й и 60-й минутой; расхождение голосов ≤ 200 мс за 60 минут.

**Constraints**: захват неэксклюзивный; без root; офлайн по умолчанию; одна
активная запись созвона; лимит 3 часа (~346 МБ); UI-строки через `web/i18n.mjs`
(`ru`/`en`/`zh`).

**Scale/Scope**: один пользователь, один созвон одновременно, до 3 часов;
поверхность — 1 вкладка UI, ~6 HTTP-маршрутов, 2 новых модуля демона.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Принцип | Проверка | Статус |
|---------|----------|--------|
| I. Standard Library Only | Новых runtime-зависимостей нет; `parec`/`pactl` уже в `Depends` (`pulseaudio-utils`). Диагностический `pw-dump` — системный интерфейс, как в `voice.py`. | PASS |
| II. Layered Device Pipeline | `audio_devices.py` и `callrec.py` — листья (config + subprocess), `runtime.py` их связывает, `server.py`/`web/` — края. Вверх импортов нет; `device.py`/`protocol.py` не затрагиваются. | PASS |
| III. Single Config Schema | Новая секция `callrec` добавляется синхронно в `config.py` (defaults, validate, migration), `web/model.mjs` и тесты обеих сторон. | PASS |
| IV. Device Compatibility Evidence | `protocol.py`/`device.py` не меняются; новых байтовых форматов нет. | N/A |
| V. Tests and Package Build | Планируются `tests/test_callrec.py` (микшер, метаданные, восстановление, probe), API-тесты, `model.test.mjs`; ручная проверка на AU05 и встроенном микрофоне с указанием дистрибутива/сессии. | PASS (с пометкой «hardware unverified до стенда») |

Нарушений, требующих `Complexity Tracking`, нет.

**Повторная проверка после Phase 1**: дизайн не добавил зависимостей, не поднял
слои и не изменил схему вне `config.py` + `web/model.mjs`; гейты остаются PASS.
Новые артефакты (`data-model.md`, `contracts/http-api.md`, `quickstart.md`)
согласованы со спекой и research.

## Project Structure

### Documentation (this feature)

```text
specs/012-background-call-recording/
├── spec.md
├── plan.md          # этот файл
├── research.md      # Phase 0
├── data-model.md    # Phase 1
├── quickstart.md    # Phase 1
├── contracts/
│   └── http-api.md  # Phase 1
├── checklists/
│   └── requirements.md
└── tasks.md         # Phase 2, создаётся /speckit.tasks
```

### Source Code (repository root)

```text
vibetool/
├── audio_devices.py   # NEW: перечисление источников/sink'ов, monitor, probe
├── callrec.py         # NEW: CallRecorder, микшер, хранилище, восстановление
├── config.py          # секция callrec: defaults, validate, migration
├── runtime.py         # проводка, действие callrec, tick, восстановление
├── server.py          # HTTP-маршруты /api/calls*
├── actions.py         # тип действия callrec (leaf, без побочных импортов)
└── transcribe_worker.py  # переиспользуется без изменений

web/
├── index.html         # вкладка «Созвоны»
├── app.js             # состояние, плеер, список, кнопки probe/start/stop
├── model.mjs          # callrec: defaults, validate, action type
├── i18n.mjs           # строки ru/en/zh
└── style.css          # стили вкладки и индикатора

tests/
├── test_callrec.py    # NEW: микшер, файлы, восстановление, probe, конфликты
├── test_runtime_api.py
└── model.test.mjs

docs/
└── call-recording.md  # NEW: пользовательская инструкция (RU)
```

**Structure Decision**: плоская структура проекта сохраняется. Новые модули —
листья нижнего слоя, как `dictaphone.py`; UI — ещё одна вкладка в существующем
статическом SPA без сборщика.

## Design Decisions

1. **Два рекордера, а не виртуальное устройство.** `parec --device=<source>` для
   микрофона и `parec --device=<sink>.monitor` для выхода. Никаких null-sink,
   loopback и видимых пользователю устройств (research R1, R3).
2. **Микшер в демоне.** Два потока читаются блоками по 20 мс; блоки суммируются
   с насыщением s16 и пишутся в raw. Сервер уже выравнивает частоты по общему
   клоку, отдельная компенсация дрейфа не нужна.
3. **Неэксклюзивность.** `Popen` без `start_new_session`-монополии на устройство;
   нет `pactl set-default-*`, нет `suspend`, нет изменения громкости.
4. **Режим сосуществования.** Запись созвона не блокирует PTT и диктофон;
   диктофон и PTT не блокируют созвон. Конфликт только по лимиту «одна запись
   созвона» — повторный старт возвращает `busy`.
5. **Выбор устройств.** `""` = системное по умолчанию; значения — имена узлов.
   Смена выбора применяется к следующей записи.
6. **Probe по действию.** Короткая запись 1,5 с с каждого источника, пик в dBFS;
   UI предлагает замену молчащего источника.
7. **Хранение отдельно от диктофона.** Каталог `calls`, чтобы не смешивать
   списки и не ломать существующие записи.
8. **Восстановление.** При старте `.json` в статусе `recording` с живым `.raw`
   финализируется в WAV и помечается `recovered`; `.raw` без `.json` —
   игнорируется (не удаляется).
9. **Действие `callrec`.** `start|stop|toggle`, как у диктофона; доступно в
   редакторе биндингов и в макросах не участвует (как `voice`/`dictaphone`).
10. **Никакого автостарта.** Только явное действие (FR-007).
11. **Monitor снимается до mute/громкости.** Проверено: запись не зависит от
    того, убавлен звук или включён mute; UI показывает уровень потока, а не
    состояние громкости.

## Phase Plan

- **Phase 0 (research)** — выполнено: `research.md`. Ключевые неизвестные
  (monitor-захват, сведение, дрейф, зависимости) закрыты, два пункта помечены
  как требующие замера на стенде.
- **Phase 1 (design)** — `data-model.md`, `contracts/http-api.md`,
  `quickstart.md`.
- **Phase 2 (tasks)** — `/speckit.tasks` после подтверждения закладки.
- **Реализация** — после явного решения владельца; до этого код не пишется.

## Risks

| Риск | Влияние | Смягчение |
|------|---------|-----------|
| `parec <sink>.monitor` недоступен на стенде | Нет второй стороны | Probe и явная ошибка; fallback «только микрофон» по подтверждению |
| `pulseaudio-utils` не установлен: `Recommends: pulseaudio-utils | pipewire-bin` удовлетворён одним `pipewire-bin` | Функция недоступна | UI сообщает и подсказывает пакет; решение владельца — перевести в `Depends` или убрать альтернативу |
| Bluetooth HFP/HSP ухудшает звонок | Плохое качество связи | Приоритет звонка; предупреждение в UI; не переключать профиль |
| Приглушённый sink сбивает с толку | Ложная тревога «запись тихая» | Monitor снимается до mute/громкости (проверено); в UI показывать уровень, а не состояние громкости |
| Расхождение потоков на длинной записи | Сдвиг голосов | Оба потока по клоку сервера; замер на 60 мин в quickstart |
| Падение демона | Битая запись | raw + финализация и восстановление |
| Юридические претензии | Репутация | Явный старт, индикатор, сигнал, документация |

## Complexity Tracking

Нарушений конституции нет; таблица не заполняется.
