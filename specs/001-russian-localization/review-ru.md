# Ревью русской локализации

**Статус:** ревью проведено 2026-12-02 владельцем проекта (носитель языка). Формулировки приняты без правок; открытые вопросы закрыты решением «принять как есть».

## Как посмотреть

```sh
cd <repo>
/usr/bin/python3 -m vibetool --simulate --port 8765
```

Откройте <http://127.0.0.1:8765>, в разделе «Настройки» выберите язык **Русский** (или запустите с
`LANG=ru_RU.UTF-8`). Проверяются страницы: **Рабочее место**, **Голос**, **Настройки** и карточки
пресетов. Сообщения демона вызываются в режиме симуляции: отказ подсветки, недоступность follow,
вставка текста, ошибки голоса.

## Что проверить

- [ ] Подписи кнопок и вкладок читаются без догадок.
- [ ] Названия действий в матрице: «Одинарное / Двойное / Удержание» звучат естественно.
- [ ] Термины `profile`, `layer`, `gesture`, `binding`, `knob`, `hold`, `double press`, `preview`,
      `follow` остаются английскими и согласованы по роду и падежу в окружающем тексте.
- [ ] Ошибки (красные сообщения) объясняют, что делать, а не только что случилось.
- [ ] Пресеты: названия и описания WorkBuddy/Codex/Claude понятны.
- [ ] Длинные подсказки (голос, follow) не обрываются и не переполняют блок.
- [ ] Документация: `README.md`, `docs/advanced-setup.md`, `docs/auto-follow.md`,
      `docs/fcitx5-vinput.md` — команды выполняются как написано.

## Глоссарий

| English | Решение | Не использовать |
|---|---|---|
| profile | `profile` (не склоняется) | профиль, профили |
| layer | `layer` | слой, уровень |
| gesture | `gesture` | жест |
| binding | `binding` | привязка |
| knob | `knob` | энкодер, крутилка |
| hold | `hold` / «удержание» в подписях жеста | зажатие |
| double press | `double press` | двойной клик |
| preview | `preview` / «предпросмотр» | превью |
| follow | `follow` / «автопереключение» | слежение |
| macro | `macro` | макрос |

## Уже исправлено по автоматической проверке

- Убраны русские синонимы слова `binding`: «привязка/привязки» → `binding` (7 строк).
- Проверено: в русских значениях нет китайских символов, нет строк, совпадающих с английскими.

## Открытые вопросы к ревьюеру

1. «Голос» как название страницы и «голосовой ввод» в описаниях — не путает ли?
2. «Временный layer» — понятно ли, что действие действует только пока клавиша нажата?
3. «Активно: <profile> · layer 1» — не лучше ли «Текущий profile»?
4. Формы с английскими терминами в падежах («измените binding», «binding single») — приемлемо или
   переформулировать без падежей?
5. Нужно ли переводить названия пресетов WorkBuddy («Пресет по умолчанию», «Быстрая постановка»,
   «Режим многозадачности») или оставить ближе к оригиналу?

## Все строки

| Key | English | Русский |
|---|---|---|
| `err.cli.launch` | Unable to open the CLI terminal | Не удалось открыть терминал CLI |
| `err.cli.missing_tools` | Install the selected CLI and GNOME Terminal first | Сначала установите выбранный CLI и GNOME Terminal |
| `err.device.absent` | Connect a real device to read its status | Подключите реальное устройство, чтобы прочитать его состояние. |
| `err.follow.x11_only` | Automatic switching currently supports X11 | Автопереключение (follow) пока поддерживается только на X11 |
| `err.follow.xprop_missing` | Automatic switching requires xprop | Для follow нужен xprop |
| `err.lighting.offline` | Wake the connected device before changing lighting | Разбудите подключённое устройство, прежде чем менять подсветку. |
| `err.lighting.pending` | Waiting for device confirmation | Ждём подтверждения от устройства. |
| `err.lighting.unread` | Read device lighting before changing it | Сначала прочитайте подсветку устройства. |
| `err.server.cli_simulation` | Simulation does not start a real CLI | В режиме симуляции реальный CLI не запускается |
| `err.text.helper` | Text helper unavailable; copy the result from the web interface | Текстовый помощник недоступен; скопируйте результат со страницы |
| `err.ui.action_in_use` | The action is still bound or used by a macro; remove those references first | Действие ещё привязано или используется в macro — сначала уберите ссылки |
| `err.ui.combo_invalid` | Invalid shortcut | Неверное сочетание |
| `err.ui.command_array` | The command must be a JSON array | Команда должна быть JSON-массивом |
| `err.ui.delay_range` | Wait must be 0–30000 ms | Пауза должна быть 0–30000 мс |
| `err.ui.executable_required` | Enter an executable | Укажите исполняемый файл |
| `err.ui.file_too_large` | The configuration file must not exceed 1 MiB | Файл конфигурации не должен превышать 1 MiB |
| `err.ui.follow_ref` | Automatic switching still uses this profile; change the bindings or the default first | Автопереключение ещё использует этот profile — измените binding или profile по умолчанию |
| `err.ui.import_shape` | Invalid configuration structure or version; only version 1 can be imported | Неверная структура или версия конфигурации; импортируется только версия 1 |
| `err.ui.keep_one_profile` | Keep at least one profile | Должен остаться хотя бы один profile |
| `err.ui.macro_empty` | Add at least one macro step | Добавьте хотя бы один шаг macro |
| `err.ui.macro_full` | The macro already has 100 steps | В macro уже 100 шагов |
| `err.ui.macro_library_ref` | A macro in the library still references this profile | На этот profile ещё ссылается macro из библиотеки |
| `err.ui.macro_limit` | A macro can have at most 100 steps | В macro не больше 100 шагов |
| `err.ui.macro_ref` | A macro still references this profile | На этот profile ещё ссылается macro |
| `err.ui.momentary_single` | Momentary layer only accepts a single press binding | Временный layer допускает только binding single |
| `err.ui.preview_first` | Turn on preview and press a control on the device | Включите предпросмотр и нажмите контрол на устройстве |
| `err.ui.profile_in_use` | This profile is still bound by actions; remove those bindings first | На этот profile ещё ссылаются действия — сначала уберите binding |
| `err.ui.profile_missing` | The profile does not exist | Такого profile нет |
| `err.ui.profile_name_empty` | The profile name cannot be empty | Название profile не может быть пустым |
| `err.ui.profiles_limit` | At most 32 profiles | Не больше 32 profile |
| `err.ui.repeat_range` | Repeat count must be 1–20 | Повторов должно быть 1–20 |
| `err.ui.rotation_ptt` | Rotation cannot hold push-to-talk | Вращение не может удерживать запись речи |
| `err.ui.rules_limit` | At most 64 application bindings | Не больше 64 привязок приложений |
| `err.ui.select_window` | Refresh and select an application window first | Сначала обновите список и выберите окно приложения |
| `err.ui.voice_single` | Voice actions only accept a single press binding | Голосовое действие допускает только binding single |
| `err.voice.empty` | Transcription returned no text | Распознавание не вернуло текст |
| `err.voice.failed` | Transcription failed; check backend executable, model, network and credentials | Распознавание не удалось: проверьте программу, модель, сеть и учётные данные |
| `err.voice.output_large` | Transcription output too large | Результат распознавания слишком большой |
| `err.voice.recorder` | Cannot start parec; check the microphone and PulseAudio/PipeWire | Не удалось запустить parec: проверьте микрофон и PulseAudio/PipeWire |
| `err.voice.stream_ended` | Microphone stream ended; check the selected source | Поток с микрофона завершился; проверьте выбранный источник |
| `err.voice.timeout` | Transcription timed out | Истекло время распознавания |
| `err.voice.too_short` | Recording is too short | Запись слишком короткая |
| `err.window.unreadable` | Unable to read window properties | Не удалось прочитать свойства окна |
| `msg.follow.window_unreadable` | Unable to read the focused window | Не удалось прочитать активное окно |
| `msg.lighting.confirmed` | Lighting confirmed by the device | Подсветка подтверждена чтением с устройства |
| `msg.lighting.pending` | Sent, waiting for device readback… | Отправлено, ждём чтения с устройства… |
| `msg.lighting.timeout` | No confirmation. Wake the device, refresh and retry. | Устройство не подтвердило подсветку. Разбудите его и обновите. |
| `msg.server.windows_unavailable` | Unable to list desktop windows | Не удалось получить список окон |
| `msg.text.copied` | Text copied. Paste it in the target application. | Текст скопирован. Вернитесь в нужное приложение и вставьте его. |
| `msg.ui.config_loaded` | Configuration loaded into the draft; the daemon validates every field on save. | Конфигурация загружена в черновик; при сохранении демон проверит все поля. |
| `msg.ui.copied` | Result copied | Результат скопирован |
| `msg.ui.last_input_waiting` | Last input: waiting | Последний ввод: ожидание |
| `msg.ui.loading_config` | Loading configuration… | Загрузка конфигурации… |
| `msg.ui.macro_applied` | Macro code parsed and applied | Код macro разобран и применён |
| `preset.claude.description` | Voice · Send & confirm · Transcript details | Голос · Отправка и подтверждение · Детали диалога |
| `preset.claude.name` | Claude Code | Claude Code |
| `preset.codex.description` | Voice · Send & confirm · Prompt history | Голос · Отправка и подтверждение · История запросов |
| `preset.codex.name` | Codex CLI | Codex CLI |
| `preset.label.cancel` | Interrupt / cancel | Прервать / отменить |
| `preset.label.confirm` | Send / confirm | Отправить / подтвердить |
| `preset.label.expand` | Expand transcript details | Детали диалога |
| `preset.label.main_layer` | Main layer | Основной layer |
| `preset.label.new_session` | New conversation | Новый диалог |
| `preset.label.next_history` | Next history entry | Следующая запись |
| `preset.label.next_task` | Next task | Следующая задача |
| `preset.label.prev_history` | Previous history entry | Предыдущая запись |
| `preset.label.prev_task` | Previous task | Предыдущая задача |
| `preset.label.search_history` | Search prompt history | Поиск по истории |
| `preset.label.send` | Send message | Отправить сообщение |
| `preset.label.show_workbuddy` | Show WorkBuddy | Показать WorkBuddy |
| `preset.label.stop` | Stop generating | Остановить генерацию |
| `preset.label.voice` | Voice input | Голосовой ввод |
| `preset.workbuddy.default.description` | Show WorkBuddy · Scroll content | Показать WorkBuddy · Прокрутка |
| `preset.workbuddy.default.name` | Default preset | Пресет по умолчанию |
| `preset.workbuddy.dispatch.description` | New conversation · Dispatch tasks | Новый диалог · Постановка задач |
| `preset.workbuddy.dispatch.name` | Quick dispatch | Быстрая постановка |
| `preset.workbuddy.multitask.description` | Show WorkBuddy · Switch tasks | Показать WorkBuddy · Переключение задач |
| `preset.workbuddy.multitask.name` | Multitask mode | Режим многозадачности |
| `ui.absolute_model_path` | Absolute model path | Абсолютный путь к модели |
| `ui.action_application` | Launch application | Запустить приложение |
| `ui.action_editor` | Action editor | Редактор действия |
| `ui.action_inherit` | Inherit | Наследовать |
| `ui.action_layer` | Switch layer | Переключить layer |
| `ui.action_macro` | Macro | macro |
| `ui.action_momentary_layer` | Momentary layer | Временный layer |
| `ui.action_name` | Action name | Название действия |
| `ui.action_none` | No action | Без действия |
| `ui.action_profile` | Switch profile | Переключить profile |
| `ui.action_scroll` | Mouse wheel | Колесо мыши |
| `ui.action_settings` | Action settings | Настройки действия |
| `ui.action_shell` | Shell command | Команда shell |
| `ui.action_shortcut` | Shortcut | Сочетание |
| `ui.action_text` | Type text | Ввести текст |
| `ui.action_type` | Action type | Тип действия |
| `ui.action_unknown` | Not set | Не задано |
| `ui.action_voice` | Voice | Голос |
| `ui.action_volume` | Volume | Громкость |
| `ui.action_website` | Open website | Открыть сайт |
| `ui.activate_manually_disable_following` | Activate manually (disable following) | Активировать вручную (выключить follow) |
| `ui.activate_profile_layer` | Activate profile & layer | Активировать profile и layer |
| `ui.add_app` | + Add APP | + Добавить приложение |
| `ui.add_app_2` | Add APP | Добавить приложение |
| `ui.add_matching_rule` | Add matching rule | Добавить правило |
| `ui.add_profile` | Add profile | Добавить profile |
| `ui.advanced_configuration_json` | Advanced configuration JSON | Расширенный JSON конфигурации |
| `ui.all_off` | All off | Всё выключено |
| `ui.all_on` | All on | Всё включено |
| `ui.api_key_environment_variable` | API key environment variable | Переменная окружения с API-ключом |
| `ui.app` | + APP | + Приложение |
| `ui.app_title` | VibeTool · Key workspace | VibeTool · Рабочее место |
| `ui.application_list_unavailable_enter_a_command_man` | Application list unavailable. Enter a command manually. | Список приложений недоступен. Введите команду вручную. |
| `ui.application_name` | Application name | Название приложения |
| `ui.application_profile_active` | Application profile active | Активен profile приложения |
| `ui.apply_json_to_draft` | Apply JSON to draft | Применить JSON к черновику |
| `ui.apply_lighting` | Apply lighting | Применить подсветку |
| `ui.arguments_one_per_line` | Arguments (one per line) | Аргументы (по одному в строке) |
| `ui.assign_push_to_talk_confirm_and_cancel_actio_2` | Assign push-to-talk, confirm and cancel actions, then configure recording and transcription below. | Назначьте действия «удержание для речи», подтверждение и отмену, затем настройте запись и транскрипцию ниже. |
| `ui.assign_push_to_talk_confirm_and_cancel_actions_t` | Assign push-to-talk, confirm and cancel actions to your preferred controls. | Назначьте действия «удержание для речи», подтверждение и отмену на удобные контролы. |
| `ui.assign_shortcut` | Assign shortcut | Назначить сочетание |
| `ui.au05_connected` | AU05 connected | AU05 подключён |
| `ui.au05_connected_2` | ● AU05 connected | ● AU05 подключён |
| `ui.au05_serial_optional` | AU05 serial (optional) | Серийный номер AU05 (необязательно) |
| `ui.automatic_application_profiles` | Automatic application profiles | Автоматические profile приложений |
| `ui.basic` | Basic | Основное |
| `ui.battery` | Battery | Батарея |
| `ui.battery_unknown` | Battery unknown | Заряд неизвестен |
| `ui.bind_selected_window` | Bind selected window | Привязать выбранное окно |
| `ui.bottom_key` | Bottom key | Нижняя кнопка |
| `ui.brightness_in_all_on_mode` | Brightness in all-on mode | Яркость в режиме «всё включено» |
| `ui.cancel` | Cancel | Отмена |
| `ui.cancel_transcription` | Cancel transcription | Отменить транскрипцию |
| `ui.capabilities_diagnostics` | Capabilities & diagnostics | Возможности и диагностика |
| `ui.category_app` | APP | APP |
| `ui.category_chars` | Characters | Символы |
| `ui.category_combo` | Shortcut | Сочетание |
| `ui.category_common` | Common | Частые |
| `ui.category_function` | Function keys | Функциональные |
| `ui.category_layer` | Layer | layer |
| `ui.category_macro` | Macro | macro |
| `ui.category_media` | Media | Медиа |
| `ui.category_numpad` | Numeric keypad | Цифровой блок |
| `ui.category_other` | Other | Другое |
| `ui.category_terminal` | Terminal | Терминал |
| `ui.changes_stay_in_the_draft_until_saved` | Changes stay in the draft until saved. | Изменения остаются в черновике до сохранения. |
| `ui.characters` | Characters | Символы |
| `ui.choose_from_app_library` | Choose from APP library | Выбрать из библиотеки приложений |
| `ui.click_a_card_to_assign_it_editing_a_library_acti` | Click a card to assign it. Editing a library action updates its bindings after saving. | Нажмите карточку, чтобы назначить. Изменение действия в библиотеке обновит binding после сохранения. |
| `ui.clockwise` | Clockwise | По часовой |
| `ui.clockwise_next_pane_counterclockwise_previous_pa` | Clockwise: next pane; counterclockwise: previous pane. Uses Terminator default shortcuts. | По часовой — следующая панель, против часовой — предыдущая. Используются стандартные сочетания Terminator. |
| `ui.clockwise_next_tab_counterclockwise_previous_tab` | Clockwise: next tab; counterclockwise: previous tab. Requires Ctrl + PageUp / PageDown support. | По часовой — следующая вкладка, против часовой — предыдущая. Нужна поддержка Ctrl + PageUp / PageDown. |
| `ui.close` | Close | Закрыть |
| `ui.codex_claude_heading` | Codex CLI & Claude Code | Codex CLI и Claude Code |
| `ui.command_arguments_json_array` | Command arguments (JSON array) | Аргументы команды (JSON-массив) |
| `ui.compatible_transcription_api` | Compatible transcription API | Совместимый API транскрипции |
| `ui.configuration_diagnostics` | Configuration & diagnostics | Конфигурация и диагностика |
| `ui.configuration_loaded` | Configuration loaded | Конфигурация загружена |
| `ui.confirm_text` | Confirm text | Подтвердить текст |
| `ui.connect_a_device_to_adjust_lighting` | Connect a device to adjust lighting. | Подключите устройство, чтобы менять подсветку. |
| `ui.connecting` | Connecting | Подключение |
| `ui.connection` | Connection | Подключение |
| `ui.copy_result` | Copy result | Скопировать результат |
| `ui.counterclockwise` | Counterclockwise | Против часовой |
| `ui.cpu_is_the_default_install_whisper_cpp_and_a_mul` | CPU is the default. Install whisper.cpp and a multilingual model separately. | По умолчанию используется CPU. Установите whisper.cpp и многоязычную модель отдельно. |
| `ui.create_from_current_action` | Create from current action | Создать из текущего действия |
| `ui.credentials_are_read_only_from_the_daemon_enviro` | Credentials are read only from the daemon environment. | Учётные данные читаются только из окружения демона. |
| `ui.custom` | Custom | Своё |
| `ui.custom_profile` | Custom profile | Свой profile |
| `ui.default_fallback_profile` | Default fallback profile | profile по умолчанию (fallback) |
| `ui.default_layer` | Default layer | layer по умолчанию |
| `ui.default_preset` | Default preset | Пресет по умолчанию |
| `ui.default_profile` | Default profile | profile по умолчанию |
| `ui.default_profile_active` | Default profile active | Активен profile по умолчанию |
| `ui.delay` | + Delay | + Задержка |
| `ui.delay_ms` | Delay (ms) | Задержка (мс) |
| `ui.delete` | Delete | Удалить |
| `ui.delete_2` | Delete | Удалить |
| `ui.delete_profile` | Delete profile | Удалить profile |
| `ui.deliver_text_automatically` | Deliver text automatically | Вставлять текст автоматически |
| `ui.delivered` | Delivered | Доставлено |
| `ui.detailed_settings` | Detailed settings → | Подробные настройки → |
| `ui.device_asleep` | Device asleep | Устройство спит |
| `ui.device_key_configuration` | Device key configuration | Настройка клавиш устройства |
| `ui.device_profiles` | Device & profiles | Устройство и profile |
| `ui.device_serial` | Device serial | Серийный номер устройства |
| `ui.device_settings_received` | Device settings received | Настройки устройства получены |
| `ui.device_status` | Device status | Состояние устройства |
| `ui.discard_changes` | Discard changes | Отменить изменения |
| `ui.discard_reload` | Discard & reload | Отменить и перезагрузить |
| `ui.double` | Double | Двойное |
| `ui.double_press_window_ms` | Double-press window (ms) | Окно double press (мс) |
| `ui.duplicate_profile` | Duplicate profile | Дублировать profile |
| `ui.edit` | Edit | Изменить |
| `ui.edit_app` | Edit APP | Изменить приложение |
| `ui.edit_macro` | Edit macro | Изменить macro |
| `ui.edit_macro_steps` | Edit macro steps | Шаги macro |
| `ui.edit_profile` | Edit profile | Изменить profile |
| `ui.editable_profiles_for_workbuddy_and_cli_tools` | Editable profiles for WorkBuddy and CLI tools. | Редактируемые profile для WorkBuddy и CLI. |
| `ui.editing` | Editing | Редактирование |
| `ui.enable_automatic_switching` | Enable automatic switching | Включить автоматическое переключение |
| `ui.enable_preview_press_a_physical_control_then_map` | Enable preview, press a physical control, then map its signal. | Включите предпросмотр, нажмите физический контрол и сопоставьте его сигнал. |
| `ui.error` | Error | Ошибка |
| `ui.executable` | Executable | Исполняемый файл |
| `ui.export_configuration` | Export configuration | Экспорт конфигурации |
| `ui.external_program` | External program | Внешняя программа |
| `ui.fcitx_hold_hint` | Hold to speak, release to recognize. Start fcitx5-vinput first. | Удерживайте для речи, отпустите для распознавания. Сначала запустите fcitx5-vinput. |
| `ui.for_fcitx5_vinput_select_a_physical_button_s_sin` | For fcitx5-vinput, select a physical button’s single slot, choose fcitx5-vinput in Other, and save. Hold to speak and release to recognize. Set up Fcitx5, vinput and an ASR model first. The input method commits text to the focused field. | Для fcitx5-vinput выберите слот single у физической кнопки, укажите fcitx5-vinput в разделе «Другое» и сохраните. Удерживайте для речи, отпустите для распознавания. Сначала настройте Fcitx5, vinput и модель ASR; текст вводит метод ввода в активное поле. |
| `ui.function` | Function | Функция |
| `ui.gesture_double` | Double | Двойное |
| `ui.gesture_hold` | Long press | Удержание |
| `ui.gesture_single` | Single | Одинарное |
| `ui.hold` | Hold | Удержание |
| `ui.idle` | Idle | Ожидание |
| `ui.import_configuration` | Import configuration | Импорт конфигурации |
| `ui.inherit` | Inherit | Наследовать |
| `ui.inherit_the_same_gesture_from_lower_layers_an_ex` | Inherit the same gesture from lower layers. An explicit no-action blocks inheritance. | Наследовать этот gesture из нижних layer. Явное «без действия» блокирует наследование. |
| `ui.installed_ubuntu_applications` | Installed Ubuntu applications | Установленные приложения Ubuntu |
| `ui.interface_language` | Interface language | Язык интерфейса |
| `ui.keep_the_active_voice_binding` | Keep the active voice binding | Сохранить текущий binding голоса |
| `ui.keymap` | Keymap | Раскладка |
| `ui.knob_press` | Knob press | Нажатие knob |
| `ui.knob_rotation` | Knob rotation | Вращение knob |
| `ui.knob_rotation_mode` | Knob rotation mode | Режим вращения knob |
| `ui.label_1` | APP | APP |
| `ui.label_2` | Reading… | Чтение… |
| `ui.label_text` | Text | Текст |
| `ui.language` | Language | Язык |
| `ui.language_zh` | Chinese (Simplified) | Китайский |
| `ui.launch_a_dedicated_terminal_below_for_matching_t` | Launch a dedicated terminal below for matching that survives title changes. For existing terminals, match both the window class and title to distinguish them from ordinary terminals. | Запускайте отдельный терминал кнопками ниже — так сопоставление переживает смену заголовка. Для существующих терминалов указывайте и класс окна, и часть заголовка, чтобы отличать их от обычных. |
| `ui.launch_application` | Launch application | Запустить приложение |
| `ui.launch_claude_code` | Launch Claude Code | Запустить Claude Code |
| `ui.launch_codex_cli` | Launch Codex CLI | Запустить Codex CLI |
| `ui.layer` | Layer | layer |
| `ui.learn_device_input` | Learn device input | Обучение вводу устройства |
| `ui.leave_blank_for_the_default_microphone` | Leave blank for the default microphone | Оставьте пустым для микрофона по умолчанию |
| `ui.light_mode` | Light mode | Светлый режим |
| `ui.lighting` | Lighting | Подсветка |
| `ui.lighting_brightness_and_keepalive_writes_are_not` | Lighting, brightness and keepalive writes are not yet verified. Hardware write controls remain unavailable. Battery is shown only when reported. | Запись подсветки, яркости и keepalive пока не подтверждена. Управление записью в железо недоступно. Батарея показывается только когда устройство её сообщает. |
| `ui.lighting_confirmed_by_device_readback` | Lighting confirmed by device readback | Подсветка подтверждена чтением с устройства |
| `ui.lighting_keepalive` | Lighting & keepalive | Подсветка и keepalive |
| `ui.local_api` | Local / API | Локально / API |
| `ui.local_open_source` | Local · Open source | Локально · Открытый код |
| `ui.long` | Long | Долгое |
| `ui.long_press_threshold_ms` | Long-press threshold (ms) | Порог долгого нажатия (мс) |
| `ui.macro` | Macro | macro |
| `ui.macro_steps_continue_after_the_launcher_exits_ad` | Macro steps continue after the launcher exits. Add to the APP library to reuse. | Шаги macro продолжаются после выхода из лаунчера. Добавьте в библиотеку приложений, чтобы использовать повторно. |
| `ui.macros` | Macros | macro |
| `ui.map_to_selected_control` | Map to selected control | Сопоставить выбранному контролу |
| `ui.maximum_recording_seconds_120` | Maximum recording (seconds, ≤120) | Максимум записи (секунды, ≤120) |
| `ui.media` | Media | Медиа |
| `ui.microphone_pulseaudio_source` | Microphone PulseAudio source | Источник микрофона PulseAudio |
| `ui.middle_key` | Middle key | Средняя кнопка |
| `ui.model` | Model | Модель |
| `ui.momentary_layer` | Momentary layer | Временный layer |
| `ui.mouse_wheel` | Mouse wheel | Колесо мыши |
| `ui.move_rule_down` | Move rule down | Опустить правило |
| `ui.move_rule_up` | Move rule up | Поднять правило |
| `ui.multitask_mode` | Multitask mode | Режим многозадачности |
| `ui.new_conversation_dispatch_tasks` | New conversation · Dispatch tasks | Новый диалог · Постановка задач |
| `ui.new_macro` | + New macro | + Новый macro |
| `ui.new_macro_2` | New macro | Новый macro |
| `ui.next_tab` | Next tab | Следующая вкладка |
| `ui.next_terminal` | Next terminal | Следующий терминал |
| `ui.no_action` | No action | Без действия |
| `ui.no_action_is_assigned_to_this_gesture` | No action is assigned to this gesture. | Для этого gesture действие не назначено. |
| `ui.no_application_bindings` | No application bindings | Нет привязок приложений |
| `ui.no_apps_yet_choose_an_installed_application_or_e` | No apps yet. Choose an installed application or enter a launch command. | Приложений пока нет. Выберите установленное приложение или введите команду запуска. |
| `ui.no_confirmation_wake_the_device_refresh_and_retr` | No confirmation. Wake the device, refresh and retry. | Подтверждения нет. Разбудите устройство, обновите и повторите. |
| `ui.no_macros_yet_record_or_compose_a_sequence_then` | No macros yet. Record or compose a sequence, then assign it to a control. | macro пока нет. Запишите или составьте последовательность, затем назначьте её контролу. |
| `ui.no_matching_apps_enter_a_command_manually` | No matching apps. Enter a command manually. | Подходящих приложений нет. Введите команду вручную. |
| `ui.no_matching_keys` | No matching keys | Нет подходящих клавиш |
| `ui.no_steps_add_shortcuts_apps_or_delays_or_record` | No steps. Add shortcuts, apps or delays, or record a sequence. | Шагов нет. Добавьте сочетания, приложения или задержки либо запишите последовательность. |
| `ui.numpad` | Numpad | Цифровой блок |
| `ui.off` | Off | Выкл |
| `ui.offline_whisper_cpp` | Offline whisper.cpp | Офлайн whisper.cpp |
| `ui.on` | On | Вкл |
| `ui.one_argument_per_line_no_shell` | One argument per line; no shell | По одному аргументу в строке; без shell |
| `ui.open_website` | Open website | Открыть сайт |
| `ui.other` | Other | Другое |
| `ui.other_keys_use_the_official_windows_bindings_and` | Other keys use the official Windows bindings and remain editable. | Остальные клавиши используют официальные binding Windows и остаются редактируемыми. |
| `ui.outlined_editing_flashing_live_input` | Outlined = editing · Flashing = live input | Обведено — редактирование · Мигает — живой ввод |
| `ui.pass_the_audio_path_with_audio_the_program_write` | Pass the audio path with {audio}. The program writes UTF-8 text to stdout without a shell. | Передайте путь к аудио через {audio}. Программа пишет UTF-8 в stdout без shell. |
| `ui.press_shortcuts_in_sequence_click_stop_or_press` | Press shortcuts in sequence. Click Stop or press Esc to finish. Only this page's keyboard input is recorded. | Нажимайте сочетания по порядку. Нажмите «Стоп» или Esc, чтобы закончить. Записывается только ввод клавиатуры на этой странице. |
| `ui.preview_learn` | Preview / learn | Предпросмотр / обучение |
| `ui.previous_tab` | Previous tab | Предыдущая вкладка |
| `ui.previous_terminal` | Previous terminal | Предыдущий терминал |
| `ui.profile` | Profile | profile |
| `ui.profile_being_edited` | Profile being edited | Редактируемый profile |
| `ui.profile_name` | Profile name | Название profile |
| `ui.profile_presets` | Profile presets | Пресеты profile |
| `ui.push_to_talk` | Push to talk | Удержание для речи |
| `ui.quick_dispatch` | Quick dispatch | Быстрая постановка |
| `ui.ready` | Ready | Готово |
| `ui.recent_events` | Recent events | Последние события |
| `ui.reconnect_device` | Reconnect device | Переподключить устройство |
| `ui.record` | Record | Запись |
| `ui.record_a_shortcut_or_choose_modifiers_and_enter` | Record a shortcut or choose modifiers and enter a key. Some system shortcuts are captured by the browser; enter those manually. | Запишите сочетание или выберите модификаторы и введите клавишу. Часть системных сочетаний перехватывает браузер — такие вводите вручную. |
| `ui.record_macro` | Record macro | Записать macro |
| `ui.record_shortcut` | Record shortcut | Записать сочетание |
| `ui.record_timing` | Record timing | Записать тайминги |
| `ui.recording` | Recording | Запись |
| `ui.recording_esc_to_cancel` | Recording… Esc to cancel | Запись… Esc — отмена |
| `ui.refresh_battery_lighting` | Refresh battery & lighting | Обновить батарею и подсветку |
| `ui.refresh_windows` | Refresh windows | Обновить окна |
| `ui.rename_layer` | Rename layer | Переименовать layer |
| `ui.rename_profile` | Rename profile | Переименовать profile |
| `ui.reset_counts` | Reset counts | Сбросить счётчики |
| `ui.rotation` | Rotation | Вращение |
| `ui.save_to_activate_the_driver_keeps_running_when_t` | Save to activate. The driver keeps running when this page closes. | Сохраните, чтобы активировать. Демон продолжает работать после закрытия страницы. |
| `ui.save_to_library` | Save to library | Сохранить в библиотеку |
| `ui.save_to_this_computer` | Save to this computer | Сохранить на этом компьютере |
| `ui.saved` | Saved | Сохранено |
| `ui.scroll_direction` | Scroll direction | Направление прокрутки |
| `ui.scroll_down` | Scroll down | Прокрутка вниз |
| `ui.scroll_up` | Scroll up | Прокрутка вверх |
| `ui.search_installed_apps` | Search installed apps | Поиск установленных приложений |
| `ui.search_keys_or_actions` | Search keys or actions | Поиск клавиш или действий |
| `ui.select_a_profile_manually` | Select a profile manually | Выбрать profile вручную |
| `ui.select_a_profile_preset` | Select a profile preset | Выберите пресет profile |
| `ui.select_an_open_application_window` | Select an open application window | Выберите открытое окно приложения |
| `ui.selected_profile_activated_automatic_switching_i` | Selected profile activated. Automatic switching is off. | Выбранный profile активирован. Автопереключение выключено. |
| `ui.sent_waiting_for_device_readback` | Sent, waiting for device readback… | Отправлено, ждём чтения с устройства… |
| `ui.session` | Session | Сессия |
| `ui.set_up_cli_following` | Set up CLI following | Настроить follow для CLI |
| `ui.settings` | Settings | Настройки |
| `ui.shell_command` | Shell command | Команда shell |
| `ui.shortcut` | Shortcut | Сочетание |
| `ui.shortcut_2` | Shortcut | Сочетание |
| `ui.shortcut_3` | + Shortcut | + Сочетание |
| `ui.shortcuts` | Shortcuts | Сочетания |
| `ui.show_workbuddy_scroll_content` | Show WorkBuddy · Scroll content | Показать WorkBuddy · Прокрутка |
| `ui.show_workbuddy_switch_tasks` | Show WorkBuddy · Switch tasks | Показать WorkBuddy · Переключение задач |
| `ui.simulate_input` | Simulate input | Имитировать ввод |
| `ui.simulation` | Simulation | Симуляция |
| `ui.simulation_2` | ● Simulation | ● Симуляция |
| `ui.single` | Single | Одинарное |
| `ui.status_active` | Active | Активно |
| `ui.step_type` | Step type | Тип шага |
| `ui.stop_all_actions` | Stop all actions | Остановить все действия |
| `ui.stop_recording` | Stop recording | Остановить запись |
| `ui.stop_transcribe` | ■ Stop / transcribe | ■ Стоп / транскрипция |
| `ui.switch_layer` | Switch layer | Переключить layer |
| `ui.switch_profile` | Switch profile | Переключить profile |
| `ui.tap_repeat` | Tap / repeat | Нажатие / повтор |
| `ui.target_layer` | Target layer | Целевой layer |
| `ui.target_profile` | Target profile | Целевой profile |
| `ui.terminal` | Terminal | Терминал |
| `ui.terminal_tabs` | Terminal tabs | Вкладки терминала |
| `ui.terminator_panes` | Terminator panes | Панели Terminator |
| `ui.test_recording` | ● Test recording | ● Проверить запись |
| `ui.text_helper.copy` | Copy edited text | Скопировать изменённый текст |
| `ui.text_helper.title` | VibeTool · Voice result | VibeTool · Результат распознавания |
| `ui.text_to_insert` | Text to insert | Текст для вставки |
| `ui.the_default_trigger_is_right_alt_match_any_custo` | The default trigger is Right Alt; match any customized vinput hotkey. The recording, confirm and cancel buttons below control built-in voice only. | По умолчанию триггер — Right Alt; подойдёт любое настроенное сочетание vinput. Кнопки записи, подтверждения и отмены ниже управляют только встроенным голосом. |
| `ui.times` | times | раз |
| `ui.title_contains` | Title contains | Заголовок содержит |
| `ui.toggle_mute` | Toggle mute | Выключить/включить звук |
| `ui.top_key` | Top key | Верхняя кнопка |
| `ui.transcribing` | Transcribing | Транскрипция |
| `ui.transcription_backend` | Transcription backend | Бэкенд транскрипции |
| `ui.transcription_endpoint` | Transcription endpoint | Эндпоинт транскрипции |
| `ui.transcription_timeout_seconds` | Transcription timeout (seconds) | Таймаут транскрипции (секунды) |
| `ui.transcription_will_appear_here` | Transcription will appear here | Здесь появится транскрипция |
| `ui.type_text` | Type text | Ввести текст |
| `ui.unsaved_changes` | Unsaved changes | Несохранённые изменения |
| `ui.unset` | Unset | Не задано |
| `ui.updates_when_the_focused_application_changes` | Updates when the focused application changes | Обновляется при смене активного приложения |
| `ui.usb_path_optional_e_g_3_9_4` | USB path (optional, e.g. 3-9.4) | USB-путь (необязательно, например 3-9.4) |
| `ui.use_the_bound_profile_for_the_focused_applicatio` | Use the bound profile for the focused application and the default for other applications. The first matching rule wins. | Для активного приложения используется привязанный profile, для остальных — profile по умолчанию. Выигрывает первое подходящее правило. |
| `ui.validate_apply_code` | Validate & apply code | Проверить и применить код |
| `ui.visual` | Visual | Визуально |
| `ui.voice` | Voice | Голос |
| `ui.voice_2` | Voice | Голос |
| `ui.voice_input` | Voice input | Голосовой ввод |
| `ui.voice_key` | Voice key | Голосовая клавиша |
| `ui.voice_operation` | Voice operation | Действие голоса |
| `ui.voice_send_confirm_prompt_history` | Voice · Send & confirm · Prompt history | Голос · Отправка и подтверждение · История запросов |
| `ui.voice_send_confirm_transcript_details` | Voice · Send & confirm · Transcript details | Голос · Отправка и подтверждение · Детали диалога |
| `ui.voice_test_note` | The test uses the saved configuration and accesses the microphone even in simulation. X11 pastes through the clipboard; Wayland shows and copies the text so you can paste it manually. | Проверка использует сохранённую конфигурацию и обращается к микрофону даже в режиме симуляции. На X11 текст вставляется через буфер обмена; на Wayland он показывается и копируется — вставьте его вручную в нужном приложении. |
| `ui.volume` | Volume | Громкость |
| `ui.volume_down` | Volume down | Тише |
| `ui.volume_operation` | Volume operation | Действие громкости |
| `ui.volume_up` | Volume up | Громче |
| `ui.waiting_for_device` | Waiting for device | Ожидание устройства |
| `ui.waiting_for_device_2` | Waiting for device | Ожидание устройства |
| `ui.waiting_for_device_3` | ○ Waiting for device | ○ Ожидание устройства |
| `ui.waiting_for_device_settings` | Waiting for device settings | Ожидание настроек устройства |
| `ui.waiting_for_input` | Waiting for input | Ожидание ввода |
| `ui.wake_the_device_to_read_and_adjust_lighting` | Wake the device to read and adjust lighting. | Разбудите устройство, чтобы прочитать и изменить подсветку. |
| `ui.website_url_http_https` | Website URL (HTTP / HTTPS) | URL сайта (HTTP / HTTPS) |
| `ui.whisper_cpp_executable` | whisper.cpp executable | Исполняемый файл whisper.cpp |
| `ui.window_class` | Window class | Класс окна |
| `ui.window_role_optional` | Window role (optional) | Роль окна (необязательно) |
| `ui.work_mode` | Work mode | Рабочий режим |
| `ui.workbuddy_presets` | WorkBuddy presets | Пресеты WorkBuddy |
| `ui.workspace_profiles` | Workspace & profiles | Рабочее пространство и profile |
| `ui.x11_window_class_optional` | X11 window class (optional) | Класс окна X11 (необязательно) |


## Результат ревью (2026-12-02)

- Ревьюер: владелец проекта, носитель русского языка.
- Итог: правок не требуется, терминология и формулировки приняты.
- Открытые вопросы 1–5: приняты в текущей редакции.
- Замечаний по раскладке и длине строк нет (дополнительно подтверждено автоматической проверкой
  `tests/i18n-layout.mjs` на ширинах 1450–340 px).
