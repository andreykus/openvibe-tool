# Feature Specification: Russian Localization

**Feature Branch**: `main` (no branch created; `before_specify` hook not registered)

**Created**: 2026-12-02

**Status**: Draft

**Input**: User description: "нужно русифицировать"

## Clarifications

### Session 2026-12-02

- Q: Какие сообщения демона должны быть на русском? → A: Стандартная локализация приложения: отдельный файл сообщений на каждую локаль, у приложения есть собственная настройка языка, которая управляет и интерфейсом, и сообщениями демона.
- Q: Как поставлять русскую документацию — отдельными файлами или заменой китайских? → A: Заменить китайские файлы русскими; китайский остаётся только языком интерфейса.
- Q: Какой язык выбирать при первом запуске? → A: Системная локаль, если она среди доступных; иначе язык проекта — русский. Пользователь может сменить язык в настройках приложения (русский, английский, китайский).
- Q: Какие русские термины закрепить как канонические? → A: Термины остаются английскими (profile, layer, gesture, binding, knob, hold, double press, preview, follow); переводится только окружающий текст.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Use the whole interface in Russian (Priority: P1)

A Russian-speaking user opens the local configuration page and sees every label, button, hint,
table header, empty state and validation message in Russian — nothing left in Chinese or English.

**Why this priority**: the interface is the product's surface; a half-translated screen is worse
than the current fully-Chinese one for this user.

**Independent Test**: open the page with the Russian locale selected, navigate every page and
dialog, and confirm no Chinese or English text remains in visible UI (a scripted scan of the
catalog plus a manual walkthrough).

**Acceptance Scenarios**:

1. **Given** the language is Russian, **When** the workspace page loads, **Then** the navigation,
   control names, gesture names, action types and buttons are Russian.
2. **Given** the language is Russian, **When** the user opens an action editor, **Then** field
   labels, placeholders, helper texts and validation messages are Russian.
3. **Given** the language is Russian, **When** a save fails, **Then** the error notice is Russian
   and understandable without knowing the original wording.
4. **Given** the language is Russian, **When** the user opens the follow-rules editor, the preset
   cards, the hardware panel and the voice panel, **Then** all their text is Russian.

### User Story 2 - Daemon messages arrive in Russian (Priority: P1)

Notices produced by the daemon (device errors, lighting confirmation, preview mode, text delivery,
voice failures, auto-follow unavailability) appear in Russian, because the UI displays them
verbatim.

**Why this priority**: these messages are the majority of what a user reads when something goes
wrong; leaving them Chinese defeats the purpose.

**Independent Test**: trigger each daemon-originated message in simulation (lighting refused,
preview on, text delivered, voice backend failure, follow unavailable) and read the result.

**Acceptance Scenarios**:

1. **Given** a session without X11 support, **When** the follow panel is opened, **Then** the
   unavailability reason is Russian.
2. **Given** a lighting change request without a read-back, **When** it is refused, **Then** the
   refusal is Russian.
3. **Given** text delivered on a Wayland session, **When** the notice appears, **Then** it is
   Russian and explains that the text is on the clipboard.
4. **Given** a failing transcription backend, **When** the error appears, **Then** it is Russian
   and suggests checking backend, model, network and credentials.

### User Story 3 - Presets read naturally in Russian (Priority: P2)

Built-in preset names, descriptions and per-key labels are Russian, while the keyboard shortcuts
they send stay unchanged.

**Why this priority**: presets are the first thing a new user sees; Chinese names make them
unusable even if the rest is translated.

**Independent Test**: open the preset cards and the Codex/Claude presets, read names, descriptions
and labels.

**Acceptance Scenarios**:

1. **Given** the preset catalog, **When** displayed in Russian, **Then** names and descriptions are
   Russian.
2. **Given** a preset applied, **When** a key is pressed, **Then** the shortcut/action behavior is
   byte-identical to before (only text changed).
3. **Given** the existing tests for presets, **When** they run after localization, **Then** they
   pass unchanged (structure and key codes preserved).

### User Story 4 - Choose the language in the application settings, and remember it (Priority: P2)

The application has its own language setting. The user picks Russian once; the choice governs the
interface and the messages the daemon shows, survives restarts and does not alter the deck
configuration. Chinese and English remain available.

**Why this priority**: without persistence the user re-selects the language every session.

**Independent Test**: select Russian in the application settings, reload the page, restart the
application; inspect that the deck configuration file is unchanged and daemon messages follow the
new language.

**Acceptance Scenarios**:

1. **Given** a first-time run on a system whose language is one of the available locales, **When**
   the application starts, **Then** that language is selected.
2. **Given** a first-time run on a system whose language is not available, **When** the application
   starts, **Then** the project language (Russian) is selected.
3. **Given** the user selects a language in the application settings, **When** the page is reloaded
   or the application restarts, **Then** the selection is preserved.
4. **Given** unsaved edits in the form, **When** the language changes, **Then** the draft content
   is preserved and only labels change.
5. **Given** the language switch, **When** it completes, **Then** the deck configuration file is not
   modified.
6. **Given** the language switch, **When** the next daemon message is shown, **Then** it appears in
   the newly selected language.

### User Story 5 - Documentation in Russian replaces the Chinese originals (Priority: P3)

README, the setup guides and the voice/follow guides are published in Russian and replace the
Chinese files in the repository, using the same terminology as the interface. Chinese remains
available as an interface language only.

**Why this priority**: documentation matters for onboarding, but the interface comes first.

**Independent Test**: read the Russian README and follow the installation steps on a clean system.

**Acceptance Scenarios**:

1. **Given** the Russian README, **When** a user follows it, **Then** every command is executable
   as written and every referenced file exists.
2. **Given** the Russian guides, **When** compared with the interface, **Then** the same concepts
   use the same Russian terms.
3. **Given** the repository after localization, **When** it is inspected, **Then** no Chinese
   documentation files remain and no link points to a removed Chinese page.
4. **Given** an upstream documentation update after localization, **When** it is merged, **Then**
   the affected Russian page is updated in the same change (drift is not accepted silently).

### Edge Cases

- A translation key missing in Russian falls back to English, never to a raw key identifier or an
  empty string.
- Placeholders and technical tokens (shortcut names such as `CTRL+SHIFT+A`, `/dev/uinput`,
  `RIGHTALT`, file paths, profile identifiers) are never translated.
- Messages that embed dynamic values (seconds, counts, device names) keep the value and translate
  the surrounding sentence; plural forms follow Russian grammar.
- Very long Russian words must not break the layout: buttons, tabs and table headers stay legible
  at the default window width, and text wraps instead of overflowing.
- The language switch must not trigger a save, a device reconnect or an action.
- A message emitted while the page is closed is still Russian when it appears later.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Russian MUST be available as a complete locale with its own message file alongside
  Chinese and English; the same message files MUST supply both interface text and daemon-originated
  messages.
- **FR-002**: Every user-visible string in the interface (labels, buttons, hints, placeholders,
  validation, empty states, tooltips, confirmations) MUST have a Russian translation.
- **FR-003**: Every daemon-originated message shown to the user (notices, errors, status
  explanations) MUST be produced in the language selected in the application, with no
  Chinese-only or English-only leftovers in Russian mode.
- **FR-004**: Preset names, descriptions and per-key labels MUST be Russian; the actions they bind
  MUST remain unchanged.
- **FR-005**: A missing Russian translation MUST fall back to English and MUST NOT display a raw
  key or an empty element.
- **FR-006**: Technical identifiers, shortcut strings, environment variable names, file paths,
  profile identifiers and the product terms listed in FR-012 MUST remain in English and MUST NOT be
  transliterated or replaced by Russian synonyms.
- **FR-007**: Dynamic values in messages MUST be preserved, with grammatically correct Russian for
  singular and plural forms.
- **FR-008**: The application MUST expose its own language setting with Russian, English and Chinese
  options. The setting MUST persist between sessions, govern interface text and daemon messages, and
  MUST NOT write to the deck configuration file. On first run the language MUST be the system locale
  when it is one of the available locales, otherwise the project language (Russian).
- **FR-009**: Switching the language MUST preserve unsaved form content and MUST NOT trigger a save,
  device reconnect or action; new daemon messages MUST use the newly selected language without an
  application restart.
- **FR-010**: The Russian layout MUST remain usable at the default window width, with no clipped
  buttons, tabs or table headers.
- **FR-011**: Russian documentation MUST cover installation, first run, key/knob configuration,
  voice input, follow rules and troubleshooting, and MUST replace the Chinese documentation files;
  no Chinese-only documentation may remain in the repository.
- **FR-012**: Interface and documentation MUST keep one shared set of English product terms —
  `profile`, `layer`, `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`, `follow` — in
  identical spelling and capitalization, with only the surrounding Russian text translated.
- **FR-013**: Available languages MUST be determined by the locale files present, so that adding or
  removing a language does not require code changes elsewhere.

### Key Entities

- **Message file**: one catalog per locale (Chinese, English, Russian) holding keys → text for both
  interface and daemon messages.
- **Language setting**: the user's chosen language, an application-level setting independent of the
  deck configuration.
- **Glossary**: fixed set of English product terms (see FR-012) used unchanged in the Russian
  interface and documentation.
- **Preset metadata**: human-readable names, descriptions and key labels attached to built-in
  presets.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of catalog keys used by the interface have a Russian entry; a parity check
  reports zero missing keys.
- **SC-002**: A scripted scan of the interface sources finds zero hard-coded Chinese strings left
  in user-facing text.
- **SC-003**: A native Russian speaker completes the core tasks (change a binding, save, apply a
  preset, start and confirm voice input) without switching to another language and reports no
  unclear wording.
- **SC-004**: All daemon-originated messages observed in a simulation session are Russian (target:
  100% of the message types listed in FR-003).
- **SC-005**: Switching the language preserves the draft form exactly (same values before and
  after) in 100% of attempts.
- **SC-006**: No layout overflow or clipped text is observed on the default window width after
  localization.
- **SC-007**: Preset behavior is unchanged: the existing preset and shortcut tests pass without
  modification.
- **SC-008**: The Russian documentation replaces the Chinese files: the README can be followed
  end-to-end on a clean supported system, and a repository scan finds no leftover Chinese
  documentation files or links to them.
- **SC-009**: The language setting survives an application restart in 100% of attempts, and after a
  change new daemon messages appear in the selected language without restarting the application.
- **SC-010**: A fresh installation selects the system language when supported (verified for Russian,
  English and Chinese systems) and Russian otherwise, in 100% of tested cases.
- **SC-011**: A review of the Russian interface and documentation finds every product term from
  FR-012 in English, with zero Russian synonyms or transliterations of those terms.

## Assumptions

- "Русифицировать" means the product surface: interface, daemon messages, presets and
  documentation. It does not mean translating source code comments, test names, logs or internal
  identifiers.
- The project language is Russian: it is the fallback when the system locale is not one of the
  available locales, and it is the language of the repository documentation (Chinese documentation
  files are replaced, not kept side by side). Chinese and English remain available as interface
  locales.
- Documentation translation is tracked separately in priority and may ship after the interface.
- Because upstream ships Chinese documentation, future upstream merges will conflict in the
  documentation files; resolving them by updating the Russian page is part of the maintenance cost
  of this decision.
- The language is an application-level setting (not the deck configuration and not only a browser
  preference): it must survive restarts and apply to daemon messages as well as the page.
- Product terms (profile, layer, gesture, binding, knob, hold, double press, preview, follow) stay in
  English inside Russian sentences by decision; this is deliberate terminology, not an untranslated
  leftover, and reviewers must not "fix" it into Russian.
- Engineering logs, `--diagnose` JSON keys and CLI flags stay in English.
- A native-speaker review is available for the final wording check; without it, the work is
  reported as "translated but unreviewed".
