# Specification Quality Checklist: фоновый перехват аудио и запись созвонов

**Purpose**: Validate specification completeness and quality before proceeding to planning
**Created**: 2026-12-09
**Feature**: [spec.md](../spec.md)

## Content Quality

- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

## Requirement Completeness

- [x] No [NEEDS CLARIFICATION] markers remain
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Success criteria are technology-agnostic (no implementation details)
- [x] All acceptance scenarios are defined
- [x] Edge cases are identified
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

## Feature Readiness

- [x] All functional requirements have clear acceptance criteria
- [x] User scenarios cover primary flows
- [x] Feature meets measurable outcomes defined in Success Criteria
- [x] No implementation details leak into specification

## Notes

- 2026-12-09: решено владельцем — запись **одним сведённым файлом** через
  системный микшер (PipeWire/PulseAudio), без раздельных дорожек; расшифровка
  единым текстом, без разделения по спикерам, потому что на стороне собеседника
  может быть несколько участников.
- 2026-12-09: триггер — **только ручной запуск** (вариант A). Автоопределение
  звонка вынесено за scope. Маркеров `[NEEDS CLARIFICATION]` не осталось,
  чек-лист закрыт.
- 2026-12-09: зафиксирован состав захвата — ровно два источника (один микрофон +
  один системный выход), не «все устройства». Добавлены FR-021 и FR-022.
- 2026-12-09: добавлен пользовательский выбор устройств: раздельные селекторы
  микрофона и выхода, сохранение выбора, список доступных устройств, фиксация
  выбранного в метаданных (FR-022…FR-024, сценарии 4–5 US1).
- 2026-12-09: проверка источников — по действию, а не постоянным мониторингом:
  короткий замер уровня и предложение заменить молчащий источник (FR-025,
  сценарий 6, SC-010).
- 2026-12-09: research на живом графе показал, что сведение «системным
  аудиографом» требует хирургии графа; FR-002 переформулирован — важен один
  сведённый файл и отсутствие дрейфа. Детали — `research.md` (R1, R3).
- 2026-12-09: план и артефакты Phase 0–1 готовы: `plan.md`, `research.md`,
  `data-model.md`, `contracts/http-api.md`, `quickstart.md`. Реализация не
  начата: спека остаётся закладкой.
- 2026-12-09: сгенерирован `tasks.md` — 49 задач, 5 историй, MVP = US1. Задачи не
  начаты.
- 2026-12-09: ключевой риск снят на живом графе: `parec --device=<sink>.monitor`
  записал чистый цифровой тон (пик 11 999, 440 Гц), одновременно с микрофоном,
  оба потока по 32 000 фреймов. Уточнено: monitor снимается **до** mute и
  громкости. Правки внесены в `research.md`, `spec.md`, `quickstart.md`,
  `plan.md`.
- Осознанные исключения из «no implementation details»: FR-018 (зеркалирование
  схемы в `web/model.mjs` и миграция `config.py`) и FR-019 (набор API) —
  обязательные требования конституции проекта и существующей поверхности UI,
  а не выбор технологий. Раздел «Техническая выполнимость» помечен как
  предварительный и непроверенный на стенде.
- Спецификация не пересекается с `010-dictaphone`: диктофон пишет только
  микрофон и блокирует PTT, здесь — две стороны и неэксклюзивный захват.
