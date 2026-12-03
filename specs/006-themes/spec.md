# Feature Specification: Interface Themes

**Feature Branch**: `main` | **Created**: 2026-12-02 | **Status**: implemented

**Input**: "добавь темы, а то только тёмная"

## User Scenarios & Testing

### User Story 1 - Choose a light interface (Priority: P1)

The user picks a theme in the settings; the page switches immediately and stays that way after a
restart, including the daemon-rendered pages.

**Independent Test**: `/api/settings` accepts `theme`, the page sets `data-theme`, the choice
survives a reload.

**Acceptance Scenarios**:

1. **Given** the settings page, **When** the user selects «Светлая», **Then** the interface switches
   to the light palette without a reload.
2. **Given** the dark theme, **When** the page loads, **Then** nothing changes for users who never
   touched the setting.
3. **Given** «Как в системе», **When** the OS prefers light, **Then** the light palette is used.
4. **Given** a reload, **When** the page opens, **Then** the saved theme is applied before content
   renders.

### Edge Cases

- An unknown theme in `settings.json` is rejected and the default (dark) is used.
- Switching the theme must not touch the deck configuration or trigger a device reconnect.
- Both palettes must keep the layout free of horizontal overflow.

## Requirements

- **FR-001**: `settings.json` MUST carry `theme` with values `dark`, `light`, `system`; default is
  `dark`.
- **FR-002**: `GET/PUT /api/settings` MUST expose and accept the theme alongside the language.
- **FR-003**: The interface MUST apply the theme through a `data-theme` attribute and keep the
  selection visible in the settings.
- **FR-004**: The light palette MUST be a complete override of the surface colours; no dark-only
  blocks may remain visible.
- **FR-005**: The theme switch MUST NOT write the deck configuration.

## Success Criteria

- **SC-001**: Settings round-trip the theme; an invalid value is rejected (tested).
- **SC-002**: A browser run applies the light theme and keeps the layout overflow-free at 1280 px
  and 340–1450 px widths.
- **SC-003**: Default behaviour is unchanged for users who never open the setting.
