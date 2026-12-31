[English](#english) | [**Русская версия ↓**](#russian)

<p align="center">
  <img src="gui/assets/vader5-control.png" width="192" alt="Vader5 Control">
</p>

<h1 align="center">Vader5 Control</h1>

---

## English

> **Experimental AppImage:** Firmware flashing via AppImage has not yet been tested on hardware; use the regular installed application for flashing. See [Linux AppImage instructions and limitations](docs/Linux-AppImage.md).


Configuration utility and SDL3 fixes for **Flydigi Vader 5 Pro** on Windows and Linux (USB ID `37d7:2401`, 2.4G dongle and wired connection). Continuation of [flydigi-vader5-pro-linux](https://github.com/AltMugen/flydigi-vader5-pro-linux).

**Firmware target:** the build is focused on Main **7.2.2.8** and compatible custom firmware based on it. Support for legacy Main **7.1.5.4** is still preserved.

### What's new in 2.2.2

- Redesigned native Qt interface with a compact live tester, lighting studio, configurable motion, and a separate app settings page.
- Optional firmware catalog and separate automatic preparation, manual installation and legacy modes. Downloads and per-component writes always require user action. The dedicated factory mirror offers 7.1.5.4 and 7.2.2.8; 7.1.5.4 automatic rollback restores only Main and SI; RF/USB remain unchanged. An incomplete upstream kit can optionally obtain the exact pinned factory SI image; transient downloads retry at most twice and can be cancelled.
- Native Go flasher now recognizes an additional exact SI NOR identity observed on early controllers. Existing loader, image, source checksum, backup and readback safeguards remain unchanged.
- Background stable app-release checks with a non-blocking notice; manual check and opt-out in Settings. No automatic application installation or firmware flashing.

### What's new in 2.2.1

- **Trigger vibration source** on [AltMugen custom firmware `altmugen-0.1.0-lighting.3`](https://github.com/AltMugen/flydigi-vader-5-pro-fw/releases/tag/altmugen-0.1.0-lighting.3): Auto, Game only, Linked to grip vibration, and Off, saved for the active profile. Separate short tests for the left/right grip and LT/RT vibration channels.
- The new controls appear only after reading an exact HCFG v1 record on a qualified custom GPA6 device. Ordinary stock and older custom firmware retain the existing controls; installing the application alone does not add firmware features.
- On one physical Linux controller, all four independent Auto-mode channels were tested over wired USB and 2.4 GHz; Game only, Linked and Off were physically checked over 2.4 GHz only. These were GUI vibration requests, not tests in actual Steam games. Windows remains experimental (Wine software test only; no physical Windows hardware test).

### What's new in 2.2.0

- **Portable Windows build**: extract the whole ZIP and run `Vader5-Control.exe`; Python, Qt and SDL are bundled.
- **Linux installer**: per-user installation with an application menu shortcut and `--uninstall`; it keeps presets and leaves Steam, Padctl, udev rules and system services unchanged.
- **Qt Quick interface**: simplified navigation, collapsible diagnostics, unified color picker with palette/RGB/HEX and smooth previews.
- **What’s new**: application and AltMugen firmware release notes from GitHub, a sidebar unread indicator and an offline cache. News follows the existing startup update-check preference; manual refresh remains available. No update is installed from this page.
- **Lighting**: named local presets that survive restarts, ready-made effects that replace each other instead of stacking, corrected active-mode detection.
- **Linux**: Steam Native / Padctl mode switching in Overview when the driver components are configured.
- **Tester**: SDL input tester for buttons, sticks, triggers and available motion sensors; it only checks input and does not change controller settings.
- **Firmware (beta)**: bundled native Go flasher for Main, SI, RF and separate receiver updates, with explicit confirmation, preflight checks, backup and progress. Linux Main/SI upgrade and rollback were hardware-tested on one controller.
- **Experimental input settings**: compatible GPA6 stick/trigger curves, vibration controls, third-party access and native mappings/macros, including recording. The editor adapts to the firmware dialect.
- **Controller diagram**: live schematic tester and clickable mapping workspace; clearer lighting layers and accurate idle preview.

### Firmware support

| Firmware | Supported |
| --- | --- |
| **Main 7.2.2.8 (stock)** | GPA6 device info and diagnostics, six LGHT v2 base effects (default/flow, breathing, gradient, solid, off), input tester. Per-channel static, frame animation and combined layers are not available. |
| **Custom firmware based on 7.2.2.8** | All stock features plus GPA6 extended records: LTCF v2 (A3 kind 8, 137 bytes: 10-channel background, tilt, charge), LTRX v1 (kind 9, 97 bytes: 8 reaction slots, LT/RT analog, battery overlay) and LANT frames (kind 10, 329 bytes: 10×10) when exposed by the firmware. Applying extended layers also requires LSTA (kind 11) flag bit 1 (`flags & 2`). |
| **Main 7.1.5.4 and other 7.1.x** | Legacy protocol is preserved: LGHT base effects, legacy per-channel/frame lighting, experimental profile, motor and hardware settings. GPA6 custom records are not used. |

### What this repository includes

- **Overview and diagnostics**: connection, discrete battery level (10 steps on GPA6, 5 levels on legacy), controller and receiver firmware, lighting owner, third-party access status, and collapsible read-only A3 diagnostics.
- **Input tester**: SDL input for buttons, sticks, triggers and available motion sensors. It is an input check only and does not configure profiles or write settings.
- **Lighting**: standard effects, color picker, named local presets and import of legacy GTK presets JSON, plus the advanced LTCF/LTRX/LANT editor with an all-channel brightness slider and a collapsible per-channel mask for compatible custom firmware. The tested combination from `Gamepad.json` can be loaded as a local advanced draft.
- **Experimental pages**: sticks, triggers, vibration, mappings and macros, enabled in **Settings → Experimental settings**. Qualified legacy/GPA6 settings are detected automatically; unsupported fields stay read-only or hidden. GPA6 writes require fresh compatible snapshots, explicit opt-in, backup and readback. Do not switch profiles during writes. Mapping/gyro and firmware limitations are described in [qt/README.md](qt/README.md).
- **Firmware page**: drop or select multiple local `.bin` / `.ufw` files, inspect the device and review the component plan. The native Go backend is pinned to [v0.5.0 with Windows guarded Main recovery](docs/native-v0.5.0.md) (Linux `73922bf`, Windows `6ec0da9`); firmware images are never downloaded automatically. Read-only `verify` + dry run precede one explicitly confirmed flash in a visible terminal. Catalog downloads are user-initiated. Manual installation and legacy tools remain separate tabs.
- **Linux SDL3, Steam and Padctl**: sources and scripts for the patched SDL3, Xbox-interface rumble, the `vader5` switcher, udev rules and Padctl integration.

### Installation — Windows x64

Download the **Windows x64** ZIP from [Releases](https://github.com/AltMugen/Vader5-Control/releases), extract it completely to its own folder and run **`Vader5-Control.exe`**. Keep the `runtime`, `qt`, `gui` and `factory` directories next to it. Python installation is not required.

Hardware observations below concern earlier releases. Windows x64 is experimental. On one physical Windows controller, stock catalog downloads, native inspect and RF dry-run were verified; a separate read-only SI backup on a custom controller also passed. One physical Main update through the GUI also passed: native spare-slot write/readback and unchanged controller identity after restart; active Main CRC is not reported. Same-version restoration of factory SI 3.6.0.5 from a verified palette-only source succeeded on one physical Windows controller, with a full 512 KiB backup, byte-for-byte target and unchanged 290816-byte tail verification and normal return. One stock 3.6.0.5 → 3.5.1.8 Windows downgrade was programmed using 1d13370; its interrupted post-read was recovered through the separate read-only verifier in 3fc721e, confirming the full 512 KiB and normal controller return. The uninterrupted downgrade path with 3fc721e and the reverse SI upgrade, RF and receiver writes remain untested. See [release notes](release-notes/v2.2.2.md).

### Installation — Linux x86_64

Python **3.11–3.13** and a graphical desktop are required. Qt and SDL are bundled in the installer. Download the current installer from [Releases](https://github.com/AltMugen/Vader5-Control/releases/latest) and run it from the downloads folder as a regular user (no `sudo`), using its actual filename; for 2.2.9:

```bash
bash Vader5-Control-2.2.9-Linux-x86_64.run
```

Launch **Vader5 Control** from the application menu or run `~/.local/bin/vader5-control`. To update, close the application and run the new installer. To uninstall, run the installer with `--uninstall`; launchers are removed and user presets are kept. Build directories are retained deliberately to avoid deleting unknown or modified user files; inspect the reported `~/.local/opt/vader5-control` directory before manually removing builds you no longer need. The app installer does not modify Steam, Padctl, udev rules or system services.


**Upgrading from 0.1 (GTK):** The old app used `~/.local/share/vader5-control` and a regular launcher at `~/.local/bin/vader5-control`, whereas the new installer uses `~/.local/opt/vader5-control`. The installer can recognize the original 0.1 launcher and menu entry, back them up, and replace them after the new app passes its startup check. The original GTK files and user presets remain untouched. If an unknown or modified path is reported, inspect that exact path and move it to a backup location yourself; do not delete the whole application or configuration directory. For an older installer without this migration support (e.g. 2.2.2), close Vader5 Control, inspect the regular launcher and old `io.github.AltMugen.Vader5Control.desktop` entry, and move only those known legacy entry points out of their current locations before running the installer again. Keep `~/.config/vader5-control` and the old GTK files. This is separate from the Steam patch and driver installation.

If you run from source, follow [START-RU.md](START-RU.md): create `.venv` and install `qt/requirements.txt`, then run `sh Vader5-Control.sh` (Linux) or `Vader5-Control.cmd` (Windows), or simply `python3 qt/app.py`. For the tester on Windows, place a trusted Flydigi-capable `SDL3.dll` in `gui`; on Linux use the installed driver SDL or system SDL3. Developer notes are in [qt/README.md](qt/README.md).

### First connection and lighting

1. Close Steam and connect the controller with a data-capable USB cable or the 2.4G dongle.
2. Open **Overview** and read the device. On Linux, if HID access is denied, check [60-vader5-sdl.rules](60-vader5-sdl.rules).
3. In **Lighting**, select **Read from device**. Choose an effect, adjust colors, brightness and speed, preview it and save a named local preset if needed. The controller is updated only by the separate **Apply** button.
4. On stock 7.2.2.8 only the six LGHT v2 base effects can be written. Per-channel static and frame animation on GPA6 are routed through LTCF (kind 8) and LANT (kind 10) records and require compatible custom firmware; combined layers also need LTRX (kind 9) and LSTA flag `flags & 2`. In the advanced editor, load `Gamepad.json` and apply LTCF first, then LTRX. On legacy 7.1.5.4, per-channel and frame modes remain available in the legacy format.
5. Writes are transactional: the application makes a backup, writes the selected record, saves the active slot and verifies the result by reading it back. The lighting editor does not change mappings or macros.

### Linux: Steam Native, Padctl and patched SDL3

The desktop app installer only installs the application itself. The temporary Steam Input fix is available in **Overview → Steam SDL fix** on Linux and Windows; close Steam, check compatibility and install or restore explicitly. On Linux it uses a private launcher; on Windows it backs up and replaces the client SDL without changing its size. The signed patch channel checks for independent SDL updates without reinstalling the application; the fix disappears from Overview once retired and restored. See [docs/steam-sdl-fix.md](docs/steam-sdl-fix.md) and [docs/steam-sdl-channel.md](docs/steam-sdl-channel.md). The optional driver, rumble service, udev rule and `vader5` command are installed separately; see [docs/Linux-SDL.md](docs/Linux-SDL.md) for build dependencies and source installation (`./build.sh`, then `./install.sh`). The driver installer installs Padctl by default; set `SKIP_PADCTL=1` to omit it.

If `~/.local/bin/vader5`, the user services `vader5-rumble` / `padctl` and a [Padctl](https://github.com/BANANASJIM/padctl) profile are configured, close Steam and switch modes in **Overview** or from the terminal. Follow the prompts and reconnect the controller. Check the state with `vader5 status` and `padctl config list`.

Close Steam before switching modes and reconnect the controller afterwards. The input tester only shows input from the active SDL device; it does not configure Padctl. For direct hardware access and controller configuration, switch back to Steam Native and keep Steam closed. SDL input requires controller firmware **7.1.4.1** or newer. Experimental Bluetooth Flashplay is configured from the terminal with `vader5 bluetooth`; see [docs/Linux-SDL.md](docs/Linux-SDL.md) for limitations.

### Firmware update and rollback

In **Firmware**, drop or select the local images. Use the pinned local [Go flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher), inspect the device, review current → target versions and run verify + dry run for the next component. Files and backend are fingerprinted; only an explicit confirmation opens a terminal for that component, where the CLI requests its native confirmation and any required privileges. No background write, automatic next stage or silent download; inspect again after each stage. Recovery after a failed flash is not supported.

For a native 7.1.5.4 → 7.2.2.8 transition, the required order is **RF 1.0.4.8 → SI 3.6.0.5 → Main 7.2.2.8**; already-compatible components are identified by fresh inspection. SI upgrade requires the exact target UFW and a verified local service-loader cache; the source flash is matched to a pinned digest and backed up before any write. Main 7.2.2.8 is blocked on incompatible SI/RF. The receiver is a separate connection. The old factory transition (Wine/DLL on Linux) remains under Manual mode, not the native default. Do not mix workflows. For the reverse transition, use stock Main 7.1.5.4, then SI 3.5.1.8; RF and receiver remain unchanged. Both SI directions were hardware-tested on one Linux controller. Windows native inspect, RF dry-run and read-only SI backup have been tested on one physical controller. One Main update through the actual Windows GUI verified the spare slot and restart. Same-version restoration of factory SI 3.6.0.5 from a verified palette-only source succeeded on one physical Windows controller, with a full 512 KiB backup, byte-for-byte target and unchanged 290816-byte tail verification and normal return. One stock 3.6.0.5 → 3.5.1.8 Windows downgrade was programmed using 1d13370; its interrupted post-read was recovered through the separate read-only verifier in 3fc721e, confirming the full 512 KiB and normal controller return. The uninterrupted downgrade path with 3fc721e and the reverse SI upgrade, RF and receiver writes remain untested.

### Credits & References

- [savely-krasovsky/flydigi-vader-5-pro-fw](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw) and [flydigi-vader-5-pro-flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) — firmware reconstruction, protocol research and open flasher.
- [BANANASJIM/padctl](https://github.com/BANANASJIM/padctl) — research on the Vader 5 Pro dongle and its HID input interface.
- [OpenFlydigi](https://github.com/mkaliaha/openflydigi) — GPA6/LGHT protocol documentation and research.
- [firefloc, vader5-pro-linux-fix issue #8](https://github.com/DuncanTPerkins/vader5-pro-linux-fix/issues/8) — the original Steam SDL replacement and file-size adjustment method.
- [SDL](https://github.com/libsdl-org/SDL), [Qt](https://www.qt.io/) and [Qt for Python](https://doc.qt.io/qtforpython-6/) — input and interface libraries. Licenses and notices: [gui/THIRD_PARTY_NOTICES.md](gui/THIRD_PARTY_NOTICES.md).

---

<a id="russian"></a>

## Русский

> **Экспериментальный AppImage:** прошивка через AppImage пока не проверялась на устройстве; для прошивки используйте обычную установленную версию. [Запуск и ограничения](docs/Linux-AppImage.md).


Программа настройки и исправления SDL3 для **Flydigi Vader 5 Pro** на Windows и Linux (USB ID `37d7:2401`, 2.4G-донгл и проводное подключение). Продолжение [flydigi-vader5-pro-linux](https://github.com/AltMugen/flydigi-vader5-pro-linux).

**Ориентация сборки:** основная работа рассчитана на Main **7.2.2.8** и совместимые кастомные прошивки на её основе. Поддержка legacy Main **7.1.5.4** пока сохраняется.

### Что нового в 2.2.2

- Новый интерфейс Qt: компактный тестер, студия подсветки, настраиваемые анимации и отдельные настройки программы.
- Каталог прошивок, отдельные режимы автоматической подготовки, ручной и старой установки. Загрузка и запись компонентов требуют действий пользователя. В отдельном зеркале есть заводские 7.1.5.4 и 7.2.2.8; поддерживаемый автоматический откат 7.1.5.4 восстанавливает только Main и SI, не меняет RF и USB. Отсутствующая в upstream штатная SI может быть явно добавлена из закреплённого зеркала; при временных сбоях сети загрузка повторяется не более двух раз и отменяется.
- Go-прошивальщик распознаёт дополнительный точный идентификатор NOR SI ранней партии. Проверки загрузчика, образа, исходной контрольной суммы, резервной копии и сверки сохранены.
- Фоновая проверка стабильных релизов приложения, ручная проверка и отключение уведомлений в «Настройках». Нет автоматической установки или записи прошивки.

### Что нового в 2.2.1

- **Источник триггерной вибрации** на [кастомной прошивке AltMugen `altmugen-0.1.0-lighting.3`](https://github.com/AltMugen/flydigi-vader-5-pro-fw/releases/tag/altmugen-0.1.0-lighting.3): авто, только из игры, связь с рукоятками, выключено. Настройка сохраняется отдельно для активного профиля. Короткий тест четырёх каналов: левая/правая рукоятки и LT/RT.
- Новые параметры появляются только после чтения точной записи HCFG v1 на совместимой кастомной GPA6-прошивке. На штатных и старых кастомных прошивках прежние параметры сохраняются; одного обновления приложения недостаточно для новых функций прошивки.
- На одном реальном геймпаде под Linux проверены все четыре независимых канала режима «Авто» по USB и 2.4 ГГц, а режимы «Только из игры», «Связана с рукоятками» и «Выключена» — только по 2.4 ГГц. Использовались запросы вибрации из интерфейса; тесты в реальных играх Steam не проводились. Windows остаётся экспериментальной (программная проверка в Wine; без физического геймпада под Windows).

### Что нового в 2.2.0

- **Переносимая сборка для Windows**: распакуйте весь ZIP и запустите `Vader5-Control.exe`; Python, Qt и SDL уже внутри.
- **Установщик для Linux**: установка от пользователя с ярлыком в меню приложений и удалением через `--uninstall`; пресеты сохраняются, Steam, Padctl, правила udev и системные службы не меняются.
- **Интерфейс Qt Quick**: упрощённая навигация, сворачиваемая диагностика, единое меню выбора цвета с палитрой/RGB/HEX и плавные предпросмотры.
- **Что нового**: заметки о релизах приложения и прошивок AltMugen из GitHub, индикатор непрочитанного в боковом меню и локальный кэш. Новости используют существующую настройку проверки обновлений при запуске; ручное обновление списка доступно всегда. Установка обновлений с этой страницы не выполняется.
- **Подсветка**: именованные локальные пресеты, которые сохраняются после перезапуска, готовые эффекты заменяют друг друга без наслоения, исправлено определение активного режима.
- **Linux**: переключение режимов Steam Native / Padctl в «Обзоре», если компоненты драйвера настроены.
- **Тестер**: SDL-тестер ввода кнопок, стиков, триггеров и доступных датчиков движения; он только проверяет ввод и не меняет настройки геймпада.
- **Прошивки (бета)**: встроенный открытый Go-прошивальщик Main, SI, RF и отдельное обновление приёмника; проверки, резервная копия, явное подтверждение и прогресс. Переход и откат Main/SI проверены на одном геймпаде под Linux.
- **Экспериментальные настройки**: кривые стиков/триггеров GPA6, вибрация, сторонний доступ, маппинги и макросы с записью.
- **Схема геймпада**: наглядный тестер и интерактивный маппинг; переработаны слои и предпросмотр подсветки.

### Поддержка прошивок

| Прошивка | Что поддерживается |
| --- | --- |
| **Main 7.2.2.8 (штатная)** | Информация и диагностика GPA6, шесть базовых эффектов LGHT v2 (по умолчанию/радуга, дыхание, градиент, статика, выключение), тестер ввода. Поканальная статика, покадровая анимация и комбинированные слои недоступны. |
| **Кастомная прошивка на основе 7.2.2.8** | Все возможности штатной версии и расширенные записи GPA6: LTCF v2 (A3 kind 8, 137 байт: 10-канальный фон, наклон, заряд), LTRX v1 (kind 9, 97 байт: 8 слотов реакций, аналоговые LT/RT, батарея поверх) и кадры LANT (kind 10, 329 байт: 10×10), если они реализованы в прошивке. Для применения расширенных слоёв также нужен бит 1 флагов LSTA (kind 11, `flags & 2`). |
| **Main 7.1.5.4 и другие 7.1.x** | Сохранена поддержка legacy-протокола: базовые эффекты LGHT, прежние поканальная подсветка и кадры, экспериментальные настройки профиля, моторов и оборудования. Расширенные записи GPA6 не используются. |

### Что входит в репозиторий

- **Обзор и диагностика**: подключение, дискретный заряд (10 ступеней на GPA6, 5 уровней на legacy), прошивка геймпада и приёмника, владелец подсветки, статус доступа сторонних приложений и сворачиваемая диагностика A3 только для чтения.
- **Тестер ввода**: SDL-ввод кнопок, стиков, триггеров и доступных датчиков движения. Это только проверка ввода: тестер не настраивает профили и не записывает настройки.
- **Подсветка**: стандартные эффекты, выбор цвета, именованные локальные пресеты и импорт JSON-пресетов старого GTK, а также продвинутый редактор LTCF/LTRX/LANT с ползунком яркости всех каналов и сворачиваемой маской каналов для совместимой кастомной прошивки. Проверенное сочетание из `Gamepad.json` можно загрузить как локальный расширенный черновик.
- **Экспериментальные вкладки**: стики, триггеры, вибрация, маппинги и макросы, включаются в **«Настройки» → «Экспериментальные настройки»**. Формат 7.1/GPA6 определяется автоматически. Неподдерживаемые параметры скрыты или доступны только для чтения. Запись GPA6 требует свежего совместимого снимка, явного разрешения, копии и сверки; не переключайте профиль во время записи. Ограничения описаны в [qt/README.md](qt/README.md).
- **Страница «Прошивки»**: перетащите или выберите несколько локальных `.bin` / `.ufw`, выполните inspect и проверьте план компонентов. Нативный Go-backend закреплён за проверенной локальной сборкой PR; образы не скачиваются автоматически. Verify + dry run предшествуют одному явно подтверждённому запуску в видимом терминале. Загрузка через каталог начинается по нажатию. Ручная установка и старые инструменты вынесены в отдельные вкладки.
- **SDL3, Steam и Padctl для Linux**: исходники и скрипты пропатченной SDL3, вибрация через Xbox-интерфейс, переключатель `vader5`, правила udev и интеграция с Padctl.

### Установка — Windows x64

Скачайте ZIP **Windows x64** из [Releases](https://github.com/AltMugen/Vader5-Control/releases), полностью распакуйте его в отдельную папку и запустите **`Vader5-Control.exe`**. Оставьте рядом каталоги `runtime`, `qt`, `gui` и `factory`. Устанавливать Python отдельно не нужно.

Аппаратные проверки ниже относятся к предыдущим версиям. Windows x64 экспериментальная. На одном реальном Windows-контроллере проверены загрузка штатных образов, inspect, RF dry-run и отдельно чтение SI на кастомной прошивке. На одном реальном геймпаде также проверена запись Main через GUI: запись и сверка запасного слота, возврат того же контроллера после перезапуска. Активный CRC Main не выдаётся. На одном геймпаде под Windows проверено восстановление заводской SI 3.6.0.5 из совместимого образа с изменениями только палитры: полный бэкап, побайтовая сверка результата и неизменившегося хвоста, нормальный возврат. Один откат SI 3.6.0.5 → 3.5.1.8 под Windows подтверждён после записи 1d13370 отдельной сверкой чтением в 3fc721e и возвратом геймпада. Непрерывный откат с новым бинарником, обратный переход SI, запись RF и приёмника пока не проверены. [Примечания к релизу](release-notes/v2.2.2.md).

### Установка — Linux x86_64

Нужны Python **3.11–3.13** и графическое окружение. Qt и SDL входят в установщик. Скачайте актуальный установщик из [Releases](https://github.com/AltMugen/Vader5-Control/releases/latest) и запустите из папки загрузок от обычного пользователя (без `sudo`), указав его фактическое имя; для 2.2.9:

```bash
bash Vader5-Control-2.2.9-Linux-x86_64.run
```

Запуск — **Vader5 Control** в меню приложений или `~/.local/bin/vader5-control`. Для обновления закройте приложение и запустите новый установщик. Для удаления запустите установщик с параметром `--uninstall`; ярлыки удаляются, пресеты сохраняются. Каталоги сборок намеренно сохраняются, чтобы не удалять неизвестные или изменённые пользовательские файлы; проверьте указанный каталог `~/.local/opt/vader5-control` перед ручной очисткой ненужных сборок. Установщик приложения не меняет Steam, Padctl, правила udev и системные службы.

**Обновление с 0.1 (GTK):** Старая программа использовала `~/.local/share/vader5-control` и обычный файл запуска `~/.local/bin/vader5-control`, новый установщик использует `~/.local/opt/vader5-control`. Установщик распознаёт оригинальный запускатель и ярлык 0.1, сохраняет их копии и заменяет после успешной проверки запуска новой программы. Файлы GTK и пользовательские пресеты остаются на месте. Если указан неизвестный или изменённый путь, проверьте его и вручную переместите в резервную папку, не удаляя приложение и настройки целиком. В старом установщике без поддержки миграции (например, 2.2.2) закройте Vader5 Control, проверьте обычный запускатель и старый ярлык `io.github.AltMugen.Vader5Control.desktop`, затем переместите только эти известные файлы в резервную папку и снова запустите установщик. Сохраните `~/.config/vader5-control` и старые файлы GTK. Это не затрагивает патч Steam и установку драйвера.

Для запуска из исходников следуйте [START-RU.md](START-RU.md): создайте `.venv`, установите `qt/requirements.txt`, затем запустите `sh Vader5-Control.sh` (Linux) или `Vader5-Control.cmd` (Windows) либо просто `python3 qt/app.py`. Для тестера на Windows положите доверенную SDL3.dll с поддержкой Flydigi в `gui`; в Linux используется SDL из установленного драйвера или системная SDL3. Заметки для разработки — в [qt/README.md](qt/README.md).

### Первое подключение и подсветка

1. Закройте Steam и подключите геймпад кабелем передачи данных или через 2.4G-донгл.
2. Откройте «Обзор» и считайте устройство. Если Linux запрещает доступ к HID, проверьте [60-vader5-sdl.rules](60-vader5-sdl.rules).
3. В «Подсветке» нажмите «Считать с устройства». Выберите эффект, настройте цвета, яркость и скорость, посмотрите предпросмотр и при необходимости сохраните именованный локальный пресет. Запись в геймпад выполняется только отдельной кнопкой «Применить».
4. На штатной 7.2.2.8 записываются только шесть базовых эффектов LGHT v2. Поканальная статика и покадровая анимация на GPA6 идут через записи LTCF (kind 8) и LANT (kind 10) и требуют совместимой кастомной прошивки; для комбинированных слоёв нужны также LTRX (kind 9) и флаг LSTA `flags & 2`. В продвинутом редакторе загрузите `Gamepad.json` и применяйте сначала LTCF, затем LTRX. На legacy 7.1.5.4 поканальный режим и кадры по-прежнему доступны в прежнем формате.
5. Запись выполняется транзакционно: приложение делает резервную копию, записывает выбранную запись, сохраняет активный слот и проверяет результат обратным чтением. Редактор подсветки не меняет назначения кнопок и макросы.

### Linux: Steam Native, Padctl и пропатченная SDL3

Установщик приложения ставит только само приложение. Временный фикс Steam Input доступен в «Обзор → Исправление Steam SDL» на Linux и Windows: закройте Steam, проверьте совместимость и установите фикс либо восстановите штатную SDL. В Linux используется отдельный пользовательский ярлык, на Windows — замена SDL клиента с бэкапом и сохранением размера. Подписанный канал позволяет обновлять патч SDL отдельно от приложения; после снятия с распространения и отката карточка скрывается. Подробнее: [docs/steam-sdl-fix.md](docs/steam-sdl-fix.md), [docs/steam-sdl-channel.md](docs/steam-sdl-channel.md). Дополнительный драйвер, служба вибрации, правило udev и команда `vader5` устанавливаются отдельно; зависимости и сборка из исходников описаны в [docs/Linux-SDL.md](docs/Linux-SDL.md) (`./build.sh`, затем `./install.sh`). Установщик драйвера по умолчанию ставит Padctl; для установки без него задайте `SKIP_PADCTL=1`.

Если уже настроены `~/.local/bin/vader5`, пользовательские службы `vader5-rumble` / `padctl` и профиль [Padctl](https://github.com/BANANASJIM/padctl), закройте Steam и переключите режим в «Обзоре» или через терминал. Следуйте подсказкам и переподключите геймпад. Состояние проверяется командами `vader5 status` и `padctl config list`.

Перед переключением режимов закройте Steam и после переключения переподключите геймпад. Тестер ввода только показывает ввод от активного SDL-устройства и не настраивает Padctl. Для прямого доступа к оборудованию и настройки геймпада вернитесь в Steam Native и держите Steam закрытым. Для SDL-ввода нужна прошивка геймпада **7.1.4.1** или новее. Экспериментальный Bluetooth Flashplay настраивается из терминала командой `vader5 bluetooth`; ограничения описаны в [docs/Linux-SDL.md](docs/Linux-SDL.md).

### Обновление прошивки и возврат

В разделе «Прошивки» перетащите или выберите локальные образы. Используйте закреплённую проверенную сборку [Go-прошивальщика](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher), выполните inspect, проверьте текущие → целевые версии и запустите verify + dry run следующего компонента. Проверяются SHA-256 файлов и backend. Только явное подтверждение открывает терминал для выбранного компонента, где CLI сам запрашивает родное подтверждение и необходимые права. Нет фоновой записи, автоматического следующего шага или скачивания; после каждого шага заново выполняйте inspect. Восстановление после неудачной записи не поддерживается.

Нативный переход 7.1.5.4 → 7.2.2.8 выполняется в порядке **RF 1.0.4.8 → SI 3.6.0.5 → Main 7.2.2.8**; уже совместимые компоненты определяются свежим inspect. Для обновления SI выбирается только точный целевой UFW; служебный загрузчик подготавливается отдельно, исходная память сверяется с эталонным SHA-256 и сохраняется в резервную копию до записи. Main 7.2.2.8 блокируется при несовместимых SI/RF. Приёмник подключается отдельно. Старый заводской переход (Wine/DLL на Linux) остаётся в ручном режиме, не в нативном сценарии; не смешивайте их. Для полного обратного перехода сначала Main 7.1.5.4, затем SI 3.5.1.8; RF и приёмник не меняются. Оба направления SI проверены на одном геймпаде под Linux. Под Windows на одном физическом геймпаде проверены inspect, RF dry-run и чтение SI. На одном геймпаде также пройдена запись Main через GUI (сверка запасного слота и возврат); На одном геймпаде под Windows проверено восстановление заводской SI 3.6.0.5 из совместимого образа с изменениями только палитры: полный бэкап, побайтовая сверка результата и неизменившегося хвоста, нормальный возврат. Один откат SI 3.6.0.5 → 3.5.1.8 под Windows подтверждён после записи 1d13370 отдельной сверкой чтением в 3fc721e и возвратом геймпада. Непрерывный откат с новым бинарником, обратный переход SI, запись RF и приёмника пока не проверены.

### Благодарности и ссылки

- [savely-krasovsky/flydigi-vader-5-pro-fw](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw) и [flydigi-vader-5-pro-flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) — восстановление прошивки, исследование протокола и открытый прошивальщик.
- [BANANASJIM/padctl](https://github.com/BANANASJIM/padctl) — исследование донгла Vader 5 Pro и его HID-интерфейса ввода.
- [OpenFlydigi](https://github.com/mkaliaha/openflydigi) — документация и исследование протокола GPA6/LGHT.
- [firefloc, vader5-pro-linux-fix issue #8](https://github.com/DuncanTPerkins/vader5-pro-linux-fix/issues/8) — исходный метод подмены SDL в Steam с подгонкой размера файла.
- [SDL](https://github.com/libsdl-org/SDL), [Qt](https://www.qt.io/) и [Qt for Python](https://doc.qt.io/qtforpython-6/) — библиотеки ввода и интерфейса. Лицензии и уведомления: [gui/THIRD_PARTY_NOTICES.md](gui/THIRD_PARTY_NOTICES.md).
