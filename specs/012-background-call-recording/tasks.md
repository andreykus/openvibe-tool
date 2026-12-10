---

description: "Task list for background call recording"
---

# Tasks: фоновый перехват аудио и запись созвонов

**Input**: Design documents from `/specs/012-background-call-recording/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/http-api.md](./contracts/http-api.md), [quickstart.md](./quickstart.md)

**Tests**: обязательны по конституции проекта (Principle V), даже если шаблон
считает их опциональными. Тесты пишутся до реализации и должны падать.

**Organization**: задачи сгруппированы по user story; каждая история — отдельный
проверяемый инкремент.

**Статус**: закладка. Задачи не начинать без явного решения владельца.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: можно делать параллельно (разные файлы, нет зависимостей)
- **[Story]**: US1…US5 из `spec.md`
- В описании — точный путь к файлу и ссылки на `data-model.md` для
  ограниченных полей

## Path Conventions

Один проект: `vibetool/`, `web/`, `tests/`, `docs/` в корне репозитория.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: схема конфигурации, клиентская модель и строки — общий фундамент.

- [x] T001 Добавить секцию `callrec` в `vibetool/config.py`: defaults, `validate`, миграция старых файлов; поля и границы — `data-model.md` → «Конфигурация `callrec`»: `callrec.source`, `callrec.sink`, `callrec.max_seconds`, `callrec.backend`, `callrec.auto_transcribe`, `callrec.beep`
- [x] T002 [P] Отразить ту же схему `callrec` в `web/model.mjs` (defaults, validate) и в `tests/model.test.mjs`
- [x] T003 [P] Добавить строки интерфейса для созвонов в `web/i18n.mjs` (ru/en/zh) без английских продуктовых терминов в переводе
- [x] T004 Добавить `callrec` в `ACTION_TYPES`/`ACTION_TYPE_ORDER` и валидацию операции `start|stop|toggle` в `vibetool/config.py` и `web/model.mjs` (после T001, T002; согласованно с действием диктофона)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: перечисление устройств, хранилище и каркас модуля. Без этого ни одна
история не работает.

**⚠️ CRITICAL**: user stories начинаются только после этой фазы.

- [x] T005 Реализовать перечисление устройств в `vibetool/audio_devices.py` через `pactl list short sources|sinks` с fallback на `pw-dump`; поля — `data-model.md` → `AudioDevice.name`, `AudioDevice.description`, `AudioDevice.kind`, `AudioDevice.is_monitor`, `AudioDevice.is_default`, `AudioDevice.available`; определить доступность `<sink>.monitor`
- [x] T006 Реализовать хранилище в `vibetool/callrec.py`: `calls_dir()` (0700), генерация `CallRecording.id` по regex, атомарная запись `.json.tmp` → `.json`, чтение списка, удаление WAV+JSON; раскладка и права — `data-model.md` → «Файловая раскладка»; поля — `CallRecording.id`, `CallRecording.created_at`, `CallRecording.name`
- [x] T007 Реализовать каркас `RecordingSession` и `snapshot()` в `vibetool/callrec.py`; поля — `data-model.md` → `RecordingSession.state`, `RecordingSession.id`, `RecordingSession.started_at`, `RecordingSession.deadline`, `RecordingSession.recorders`, `RecordingSession.mixer`, `RecordingSession.generation`, `RecordingSession.error`
- [x] T008 Реализовать `recorder_argv` для созвона в `vibetool/callrec.py`: `parec` для микрофона и для `<sink>.monitor`, 16 кГц, моно, s16le; снимок источников — `data-model.md` → `SourceSnapshot.name`, `SourceSnapshot.description`, `SourceSnapshot.default`, `SourceSnapshot.sink`, `SourceSnapshot.monitor`; **не использовать** `pw-record --target <sink>` (research R1)
- [x] T009 Подключить `CallRecorder` в `vibetool/runtime.py`: создание, `tick()`, `snapshot()` в общем состоянии, публикация событий `call`/`calls_changed` через существующий bus
- [x] T010 Завести маршруты `/api/calls*` в `vibetool/server.py` по контракту `contracts/http-api.md` (заглушки допустимы, формат ответов — окончательный)

**Checkpoint**: каркас собирается, `ruff` и `pytest` зелёные, UI видит пустое состояние.

---

## Phase 3: User Story 1 — фоновая запись созвона обеими сторонами (Priority: P1) 🎯 MVP

**Goal**: запись микрофона и системного выхода в один сведённый WAV, запуск и
остановка с AU05 и из UI, без прерывания звонка.

**Independent Test**: записать 10 секунд с речью и музыкой; получить один WAV,
где слышны обе стороны; звонок и воспроизведение не прерывались; в метаданных
видны выбранные устройства.

### Tests for User Story 1

- [x] T011 [P] [US1] Тест микшера в `tests/test_callrec.py`: суммирование s16 с насыщением, выравнивание по блокам, паддинг тишиной при недоборе
- [x] T012 [P] [US1] Тест старта/остановки и метаданных в `tests/test_callrec.py`; поля — `data-model.md` → `CallRecording.duration_ms`, `CallRecording.size_bytes`, `CallRecording.status`, `CallRecording.error`
- [x] T013 [P] [US1] Тест API `POST /api/calls` и `GET /api/calls/state` в `tests/test_runtime_api.py`: `start`, `stop`, `toggle`, `busy`, неверная операция

### Implementation for User Story 1

- [x] T014 [US1] Реализовать поток-микшер в `vibetool/callrec.py`: два stdout-потока, блоки 20 мс, сумма с saturate, запись в `<id>.raw`
- [x] T015 [US1] Реализовать `start`/`stop`/`_finish` в `vibetool/callrec.py`: два `Popen`, финализация `wave`, метаданные; не менять default source/sink и громкость (FR-003/FR-004)
- [x] T016 [US1] Реализовать действие `callrec` в `vibetool/runtime.py` (`start|stop|toggle`, занятость, notice) и привязку жеста AU05
- [x] T017 [US1] Реализовать `POST /api/calls` и `GET /api/calls/state` в `vibetool/server.py` строго по `contracts/http-api.md`
- [x] T018 [US1] Добавить вкладку «Созвоны» в `web/index.html` и `web/app.js`: выбор микрофона и выхода, старт/стоп, индикатор, таймер; сохранение выбора через существующий `PUT /api/config`
- [x] T019 [US1] Реализовать probe в `vibetool/callrec.py` и `POST /api/calls/probe` в `vibetool/server.py`; поля и порог тишины — `data-model.md` → `ProbeResult.duration_ms`, `ProbeResult.mic`, `ProbeResult.system`, `ProbeResult.suggestions`
- [x] T020 [US1] Добавить в `web/app.js` кнопку «Проверить», показ уровней и предложение замены без автоприменения; учитывать `AudioDevice.available` и `AudioDevice.is_default` (data-model.md)
- [x] T021 [US1] Покрыть `GET /api/calls/devices` и `POST /api/calls/probe` тестами в `tests/test_runtime_api.py`

**Checkpoint**: US1 проверяется по quickstart §1–§4; сведение и выбор устройств работают.

---

## Phase 4: User Story 2 — сосуществование с другими аудио-функциями (Priority: P1)

**Goal**: запись не блокирует звонок, PTT и диктофон; конфликты явные.

**Independent Test**: одновременно идут запись созвона, музыка и push-to-talk;
музыка не прерывается, PTT распознаёт фразу, запись продолжается.

- [x] T022 [P] [US2] Матричный тест сосуществования в `tests/test_callrec.py`: callrec+PTT, callrec+диктофон, двойной callrec; ожидаемое — параллельно или `busy` с сообщением, без потери аудио
- [x] T023 [P] [US2] Тест уведомлений о конфликте в `tests/test_runtime_api.py` (notice/busy, коды 400)
- [x] T024 [US2] Зафиксировать правила сосуществования в `vibetool/runtime.py`: единственная блокировка — «одна запись созвона»; убрать взаимные блокировки callrec ↔ dictaphone/voice
- [x] T025 [US2] Добавить notice-строки о занятости и конфликте в `web/i18n.mjs` (ru/en/zh)
- [x] T026 [US2] Показать в `web/app.js` состояние «запись уже идёт» и причину отказа, не сбрасывая текущую сессию

**Checkpoint**: US2 проверяется по quickstart §2; ни одна функция не теряет данные.

---

## Phase 5: User Story 3 — библиотека созвонов и распознавание (Priority: P2)

**Goal**: список, прослушивание, переименование, скачивание, удаление и
распознавание записей.

**Independent Test**: записать 10 секунд, найти в списке, прослушать с seek,
переименовать, скачать WAV, распознать и получить текст.

- [x] T027 [P] [US3] Тест хранилища и API записей в `tests/test_callrec.py`/`tests/test_runtime_api.py`: список, Range 206/416, PATCH, DELETE, повторное распознавание
- [x] T028 [P] [US3] Тест ограничения имени при переименовании в `tests/test_callrec.py`; поле — `data-model.md` → `CallRecording.name` (≤ 100, пустое запрещено)
- [x] T029 [US3] Реализовать `calls()`, `get()`, `rename()`, `delete()` и текстовый экспорт в `vibetool/callrec.py`; статусы — `data-model.md` → `CallRecording.status`
- [x] T030 [US3] Реализовать распознавание через `vibetool/transcribe_worker.py` в `vibetool/callrec.py`; поля — `data-model.md` → `CallRecording.transcript`, `CallRecording.backend`; учитывать `callrec.auto_transcribe` (data-model.md)
- [x] T031 [US3] Реализовать `GET /api/calls`, `GET /api/calls/<id>/audio`, `GET /api/calls/<id>/text`, `PATCH`, `DELETE`, `POST .../transcribe` в `vibetool/server.py` по контракту
- [x] T032 [US3] Добавить в `web/app.js` список записей, плеер, поиск, переименование, скачивание WAV/TXT, удаление и повторное распознавание
- [x] T033 [US3] Добавить строки библиотеки и плеера в `web/i18n.mjs` (ru/en/zh)

**Checkpoint**: US3 проверяется по quickstart §7; диктофон не затронут.

---

## Phase 6: User Story 4 — устойчивость и предсказуемая остановка (Priority: P2)

**Goal**: лимит, диск, падение демона и отключение устройства не теряют запись.

**Independent Test**: убить демон во время записи; после рестарта запись
восстановлена или закрыта, «вечно идущих» нет; при лимите запись остановлена с
причиной.

- [x] T034 [P] [US4] Тест восстановления в `tests/test_callrec.py`: `.json` в статусе `recording` + `.raw` → `recovered`; `.raw` без `.json` не удаляется
- [x] T035 [P] [US4] Тест лимита, окончания потока и нехватки места в `tests/test_callrec.py`; статус и причина — `data-model.md` → `CallRecording.status`, `CallRecording.error`
- [x] T036 [US4] Реализовать `recover()` при старте в `vibetool/callrec.py` и вызов из `vibetool/runtime.py`
- [x] T037 [US4] Реализовать авт-стоп по `deadline`, при `poll() != None` и при ошибке записи в `vibetool/callrec.py`; проверку свободного места до старта
- [x] T038 [US4] Показать причину остановки и восстановленные записи в `web/app.js`, строки — `web/i18n.mjs`

**Checkpoint**: US4 проверяется по quickstart §5.

---

## Phase 7: User Story 5 — прозрачность и согласие (Priority: P3)

**Goal**: запись всегда видна, сигнал старта/остановки отключаем, аудио не уходит
в сеть без явного распознавания.

**Independent Test**: старт/стоп дают сигнал и индикатор; без распознавания нет
сетевой активности с аудио; `callrec.beep=false` убирает сигнал.

- [x] T039 [P] [US5] Тест флага сигнала и отсутствия автоотправки в `tests/test_callrec.py`; поле — `data-model.md` → `callrec.beep`
- [x] T040 [US5] Добавить сигнал старта/остановки и постоянный индикатор в `vibetool/runtime.py`, `web/app.js`, шапку UI
- [x] T041 [US5] Добавить в `docs/call-recording.md` раздел о согласии участников, локальном хранении и видимости записи
- [x] T042 [US5] Проверить, что без `auto_transcribe`/ручного запуска нет сетевых вызовов; зафиксировать в `tests/test_callrec.py`

**Checkpoint**: US5 проверяется по quickstart §8.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: документация, гейты, проверка на стенде.

- [x] T043 [P] Написать пользовательскую инструкцию `docs/call-recording.md` (RU): выбор устройств, probe, ограничения, хранение, приватность
- [x] T044 [P] Проверить полноту `web/i18n.mjs` для всех новых ключей (`ru`/`en`/`zh`) тестом `tests/i18n.test.mjs`
- [x] T045 Прогнать гейты: `ruff check .`, `python3 -m pytest -q`, `node --test tests/i18n.test.mjs tests/model.test.mjs tests/plugin-pill.test.mjs`
- [x] T046 Собрать пакет: `sh scripts/build-deb.sh`; проверить, что `Depends` в собранном `.deb` не пополнился новыми пакетами
- [x] T047 Выполнить `specs/012-background-call-recording/quickstart.md` на стенде с AU05 и встроенным микрофоном; записать дистрибутив, сессию и результат в PR
- [ ] T048 Замерить CPU/RSS на 1-й и 60-й минуте и расхождение голосов; обновить раздел R8 в `specs/012-background-call-recording/research.md` фактическими числами
- [x] T049 Сверить реализацию с `contracts/http-api.md` и `data-model.md`; устранить расхождения до ревью

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: без зависимостей
- **Foundational (Phase 2)**: после Setup; блокирует все истории
- **US1 (Phase 3, P1)**: после Foundational; даёт MVP
- **US2 (Phase 4, P1)**: после Foundational; проверяет сосуществование, может идти параллельно с US1 при готовом каркасе
- **US3 (Phase 5, P2)**: после US1 (нужны завершённые файлы)
- **US4 (Phase 6, P2)**: после US1 (нужны raw/финализация)
- **US5 (Phase 7, P3)**: после US1
- **Polish (Phase 8)**: после нужных историй

### User Story Dependencies

- **US1**: независима после Foundational
- **US2**: зависит от US1 только в части запуска; тесты матрицы можно писать параллельно
- **US3**: требует US1 (файлы и метаданные)
- **US4**: требует US1 (raw и финализация)
- **US5**: требует US1 (события старта/остановки)

### Parallel Opportunities

- Setup: T002, T003, T004 — параллельно после T001
- Foundational: T005 и T006 — параллельно; T007–T010 последовательно
- US1: тесты T011–T013 параллельно; реализация T014→T015→T016→T017; T018 и T019–T020 — после API
- US2: T022, T023 параллельно
- US3: T027, T028 параллельно; реализация T029→T030→T031→T032
- US4: T034, T035 параллельно
- US5: T039 и T042 параллельно
- Polish: T043, T044 параллельно

### Within Each User Story

- Тесты пишутся первыми и падают
- Модель/хранилище → сервис → endpoint → UI
- Каждая история завершается самостоятельной проверкой

---

## Parallel Example: User Story 1

```bash
# Тесты US1 параллельно:
Task: "Тест микшера в tests/test_callrec.py"
Task: "Тест старта и метаданных в tests/test_callrec.py"
Task: "Тест API /api/calls в tests/test_runtime_api.py"

# После T015:
Task: "Действие callrec в vibetool/runtime.py"
Task: "Вкладка «Созвоны» в web/app.js"
```

## Parallel Example: User Story 3

```bash
Task: "Тест хранилища и API записей"
Task: "Тест ограничения имени"
```

---

## Implementation Strategy

### MVP First (US1)

1. Phase 1 → Phase 2 → Phase 3
2. Остановиться и проверить US1 по quickstart §1–§4
3. Только после этого — US2/US3/US4/US5

### Incremental Delivery

1. Setup + Foundational → каркас
2. US1 → запись обеих сторон (MVP)
3. US2 → безопасное сосуществование
4. US3 → библиотека и текст
5. US4 → устойчивость
6. US5 → прозрачность
7. Polish → документация и гейты

### Параллельная работа

- Разработчик A: US1
- Разработчик B: US2 (после каркаса)
- Разработчик C: US3 (после US1)
- Разработчик D: US4/US5

---

## Notes

- `[P]` — разные файлы, нет зависимостей
- `[Story]` связывает задачу со спекой
- Тесты обязательны (конституция, Principle V)
- Не начинать реализацию, пока спека остаётся `Draft`
- Коммит после каждой задачи или логической группы
- Перед ревью — `quickstart.md` и гейты Phase 8
