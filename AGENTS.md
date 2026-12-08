# AGENTS.md

Инструкции для агентов, работающих в этом репозитории. Глобальные правила
OpenCode находятся в `~/.config/opencode/AGENTS.md`; при конфликте приоритет у
явных указаний владельца проекта.

## Проект

**VibeTool** — пользовательский драйвер Ulanzi AU05 (Vibe Key) для Linux:
раскладка кнопок и knob, profile, layer, голосовой ввод, диктофон, подсветка,
заряд и локальный веб-интерфейс.

- Рабочий каталог: `/home/akustov/src/open-vibekey`
- Git remote: `andreykus/openvibe-tool`
- Отображаемое имя: **VibeTool**
- Debian-пакет: **vibetool**
- Команды и пути: `vibetool`, `/usr/lib/vibetool`, `~/.config/vibetool`,
  `~/.local/share/vibetool`
- Старое имя `vibekey` допустимо только в коде миграции и в
  `Conflicts/Replaces` пакета.

## Обязательные правила

1. `vibetool/` — только стандартная библиотека Python 3.8+ и системные
   интерфейсы Linux. Никаких pip/vendored/compiled зависимостей в рантайме.
2. Electron/TypeScript разрешён только в `desktop/`, а также в
   `contrib/opencode-vibetool-voice/` для частей плагина OpenCode (их транспилирует
   сам OpenCode). Ни те, ни другие не выполняют device I/O и общаются с драйвером
   только через локальный HTTP API.
3. `web/` — vanilla HTML/CSS/ES modules, без сборщика и фреймворков.
4. Изменение схемы конфигурации обязательно синхронно отражается в
   `web/model.mjs`, миграции в `vibetool/config.py` и тестах.
5. Документация — на русском. Продуктовые термины (`profile`, `layer`,
   `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`, `follow`)
   остаются английскими.
6. Не добавлять секреты, токены, ключи и пользовательские конфиги в Git.
   `/.opencode/` игнорируется.
7. Не делать `git push`, tag, force-push, rebase опубликованной истории или
   менять remote без явной просьбы владельца.
8. Не удалять атрибуцию из `THIRD_PARTY.md` и лицензионные уведомления.
   Изображения из Ulanzi Studio имеют неясную лицензию — не добавлять новые и
   не публиковать без решения владельца.
9. `LICENSE` содержит copyright `BushОфф` по решению владельца. Не менять без
   отдельной просьбы.

## Структура

```text
vibetool/          Python-демон, HTTP API, голос, диктофон, конфиг
web/               локальный UI (HTML/CSS/JS)
desktop/           Electron-оболочка (TypeScript)
packaging/         deb-скрипты, systemd, udev, desktop entries, иконки
scripts/           сборка, вспомогательные скрипты, GigaAM worker
specs/             Spec Kit: спеки, планы, задачи
docs/              пользовательская документация
tests/             Python и Node-тесты
.specify/          конституция и шаблоны Spec Kit
```

Перед изменениями в архитектуре прочитать
`.specify/memory/constitution.md` и профильную спеку в `specs/`.

## Сборка и проверки

```sh
python3 -m pytest -q
ruff check .
node --test tests/i18n.test.mjs tests/model.test.mjs tests/plugin-pill.test.mjs
```

Сборка Debian-пакета:

```sh
./scripts/build-deb.sh
# dist/vibetool_<version>_amd64.deb
```

Установка (нужен sudo):

```sh
sudo apt install ./dist/vibetool_<version>_amd64.deb
systemctl --user restart vibetool
vibetool --diagnose
```

Запуск:

```sh
vibetool-open          # веб-интерфейс
vibetool-desktop       # Electron-окно
vibetool --simulate    # без устройства
```

## Голос и GigaAM

- Медиатор бэкендов: `vibetool/voice_backends.py`.
- Захват и состояния push-to-talk: `vibetool/voice.py`.
- GigaAM: `vibetool/voice_models.py`, `vibetool/voice_install.py`,
  `scripts/gigaam_worker.py`.
- Режим `onnx` использует NumPy + ONNX Runtime; PyTorch не импортируется.
- Режим `runtime` использует пакет `gigaam` + PyTorch и является опциональным.
- GigaAM worker всегда запускается отдельным процессом; демон не импортирует
  тяжёлый стек.
- Модели не входят в основной `.deb`; не добавлять веса в Git.

## Диктофон

Реализован отдельный `Dictaphone` (`vibetool/dictaphone.py`) с постоянными WAV +
JSON в `~/.local/share/vibetool/recordings`, автораспознаванием и отдельным
backend. Не смешивать его с временным аудио push-to-talk. Спецификация:
`specs/010-dictaphone/spec.md`.

## Git и релизы

- Не пушить без просьбы.
- Не коммитить `dist/`, `desktop/node_modules/`, `.opencode/`, кэши.
- `.github/workflows/check.yml` временно отсутствует в истории из-за scope
  токена; копия лежит в `/tmp/opencode/check.yml`. Возвращать только после
  включения `Workflows: Read and write`.
- Токены GitHub не хранить в репозитории и не печатать в логах.
