[English](#english) | [**Русская версия ↓**](#russian)

<p align="center">
  <img src="gui/assets/vader5-control.png" width="192" alt="Vader5 Control">
</p>

<h1 align="center">Vader5 Control</h1>

---

## English

Configuration utility and SDL3 fixes for **Flydigi Vader 5 Pro** on Windows and Linux (USB ID `37d7:2401`, 2.4G dongle and wired connection). Continuation of [flydigi-vader5-pro-linux](https://github.com/AltMugen/flydigi-vader5-pro-linux).

**Firmware target:** the build is focused on Main **7.2.2.8** and compatible custom firmware based on it. Support for legacy Main **7.1.5.4** is still preserved.

### What's new in 2.1.0

- **Portable Windows build**: extract the whole ZIP and run `Vader5-Control.exe`; Python, Qt and SDL are bundled.
- **Linux installer**: per-user installation with an application menu shortcut and `--uninstall`; it keeps presets and leaves Steam, Padctl, udev rules and system services unchanged.
- **Qt Quick interface**: simplified navigation, collapsible diagnostics, unified color picker with palette/RGB/HEX and smooth previews.
- **Lighting**: named local presets that survive restarts, ready-made effects that replace each other instead of stacking, corrected active-mode detection.
- **Linux**: Steam Native / Padctl mode switching in Overview when the driver components are configured.
- **Tester**: SDL input tester for buttons, sticks, triggers and available motion sensors; it only checks input and does not change controller settings.
- **Firmware**: validation of the selected local flasher and image, plus explicit flash confirmation in a visible terminal.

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
- **Experimental pages**: sticks, triggers and vibration, enabled in **About → Experimental settings**. Settings are applied to active profile memory in the legacy 7.1 format; 7.2.x writes are blocked. On Linux stick curves are read-only, and motor settings are not guaranteed to survive power-off.
- **Firmware page**: select a trusted local `flydigi-vader-5-pro-flasher` binary and `.bin` image separately; run read-only `inspect`, `verify` and dry run; real flashing opens a visible terminal with native CLI confirmation. A local 7.1.5.4 ↔ 7.2.2.8 transition menu is included. The flasher and firmware images are not bundled or downloaded automatically.
- **Linux SDL3, Steam and Padctl**: sources and scripts for the patched SDL3, Xbox-interface rumble, the `vader5` switcher, udev rules and Padctl integration.

### Installation — Windows x64

Download the **Windows x64** ZIP from [Releases](https://github.com/AltMugen/Vader5-Control/releases), extract it completely to its own folder and run **`Vader5-Control.exe`**. Keep the `runtime`, `qt`, `gui` and `factory` directories next to it. Python installation is not required.

Windows 10 / 11 x64 is supported. The build was launched under Wine; checking it on real Windows hardware is still recommended.

### Installation — Linux x86_64

Python **3.11–3.13** and a graphical desktop are required. Qt and SDL are bundled in the installer. Run from the downloads folder as a regular user (no `sudo`):

```bash
bash Vader5-Control-2.1.0-Linux-x86_64.run
```

Launch **Vader5 Control** from the application menu or run `~/.local/bin/vader5-control`. To update, close the application and run the new installer. To uninstall, run the installer with `--uninstall`; user presets are kept. The app installer does not modify Steam, Padctl, udev rules or system services.

If you run from source, follow [START-RU.md](START-RU.md): create `.venv` and install `qt/requirements.txt`, then run `sh Vader5-Control.sh` (Linux) or `Vader5-Control.cmd` (Windows), or simply `python3 qt/app.py`. For the tester on Windows, place a trusted Flydigi-capable `SDL3.dll` in `gui`; on Linux use the installed driver SDL or system SDL3. Developer notes are in [qt/README.md](qt/README.md).

### First connection and lighting

1. Close Steam and connect the controller with a data-capable USB cable or the 2.4G dongle.
2. Open **Overview** and read the device. On Linux, if HID access is denied, check [60-vader5-sdl.rules](60-vader5-sdl.rules).
3. In **Lighting**, select **Read from device**. Choose an effect, adjust colors, brightness and speed, preview it and save a named local preset if needed. The controller is updated only by the separate **Apply** button.
4. On stock 7.2.2.8 only the six LGHT v2 base effects can be written. Per-channel static and frame animation on GPA6 are routed through LTCF (kind 8) and LANT (kind 10) records and require compatible custom firmware; combined layers also need LTRX (kind 9) and LSTA flag `flags & 2`. In the advanced editor, load `Gamepad.json` and apply LTCF first, then LTRX. On legacy 7.1.5.4, per-channel and frame modes remain available in the legacy format.
5. Writes are transactional: the application makes a backup, writes the selected record, saves the active slot and verifies the result by reading it back. The lighting editor does not change mappings or macros.

### Linux: Steam Native, Padctl and patched SDL3

The desktop app installer only installs the application itself. The Steam SDL3 patch, rumble service, udev rule and `vader5` command are installed separately; see [docs/Linux-SDL.md](docs/Linux-SDL.md) for build dependencies and source installation (`./build.sh`, then `./install.sh`). The driver installer installs Padctl by default; set `SKIP_PADCTL=1` to omit it.

If `~/.local/bin/vader5`, the user services `vader5-rumble` / `padctl` and a [Padctl](https://github.com/BANANASJIM/padctl) profile are configured, close Steam and switch modes in **Overview** or from the terminal. Follow the prompts and reconnect the controller. Check the state with `vader5 status` and `padctl config list`.

Close Steam before switching modes and reconnect the controller afterwards. The input tester only shows input from the active SDL device; it does not configure Padctl. For direct hardware access and controller configuration, switch back to Steam Native and keep Steam closed. SDL input requires controller firmware **7.1.4.1** or newer. Experimental Bluetooth Flashplay is configured from the terminal with `vader5 bluetooth`; see [docs/Linux-SDL.md](docs/Linux-SDL.md) for limitations.

### Firmware update and rollback

Use a [compatible flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) and a matching image; choose both files separately in **Firmware**. The application validates the selected local flasher and image, records their SHA-256, runs read-only `inspect`, `verify` and dry run, and allows real flashing only after successful checks for the exact same binary, image and target. The write opens in a visible terminal where the CLI asks for its native confirmation; on Linux, `main` additionally uses `sudo` in that terminal. Flashing never runs in the background, and recovery after a failed flash is not supported.

The **7.1.5.4 ↔ 7.2.2.8** transition menu opens the local `factory/` utility in a terminal. It can verify or fetch the official kit with SHA-256 checks, show an update plan, update in the strict order **SI 3.6.0.5 → RF 1.0.4.8 → Main 7.2.2.8**, and roll back Main to the allowed official 7.1.5.4 image. Installing Main 7.2.2.8 on old SI 3.5.1.7/3.5.1.8 breaks the auxiliary board; the receiver is updated separately. See [factory/README.md](factory/README.md) for the full procedure.

### Credits & References

- [savely-krasovsky/flydigi-vader-5-pro-fw](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw) and [flydigi-vader-5-pro-flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) — firmware reconstruction, protocol research and open flasher.
- [BANANASJIM/padctl](https://github.com/BANANASJIM/padctl) — research on the Vader 5 Pro dongle and its HID input interface.
- [OpenFlydigi](https://github.com/mkaliaha/openflydigi) — GPA6/LGHT protocol documentation and research.
- [firefloc, vader5-pro-linux-fix issue #8](https://github.com/DuncanTPerkins/vader5-pro-linux-fix/issues/8) — the original Steam SDL replacement and file-size adjustment method.
- [SDL](https://github.com/libsdl-org/SDL), [Qt](https://www.qt.io/) and [Qt for Python](https://doc.qt.io/qtforpython-6/) — input and interface libraries. Licenses and notices: [gui/THIRD_PARTY_NOTICES.md](gui/THIRD_PARTY_NOTICES.md).

---

<a id="russian"></a>

## Русский

Программа настройки и исправления SDL3 для **Flydigi Vader 5 Pro** на Windows и Linux (USB ID `37d7:2401`, 2.4G-донгл и проводное подключение). Продолжение [flydigi-vader5-pro-linux](https://github.com/AltMugen/flydigi-vader5-pro-linux).

**Ориентация сборки:** основная работа рассчитана на Main **7.2.2.8** и совместимые кастомные прошивки на её основе. Поддержка legacy Main **7.1.5.4** пока сохраняется.

### Что нового в 2.1.0

- **Переносимая сборка для Windows**: распакуйте весь ZIP и запустите `Vader5-Control.exe`; Python, Qt и SDL уже внутри.
- **Установщик для Linux**: установка от пользователя с ярлыком в меню приложений и удалением через `--uninstall`; пресеты сохраняются, Steam, Padctl, правила udev и системные службы не меняются.
- **Интерфейс Qt Quick**: упрощённая навигация, сворачиваемая диагностика, единое меню выбора цвета с палитрой/RGB/HEX и плавные предпросмотры.
- **Подсветка**: именованные локальные пресеты, которые сохраняются после перезапуска, готовые эффекты заменяют друг друга без наслоения, исправлено определение активного режима.
- **Linux**: переключение режимов Steam Native / Padctl в «Обзоре», если компоненты драйвера настроены.
- **Тестер**: SDL-тестер ввода кнопок, стиков, триггеров и доступных датчиков движения; он только проверяет ввод и не меняет настройки геймпада.
- **Прошивки**: проверка выбранных локальных прошивальщика и образа и явное подтверждение записи в видимом терминале.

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
- **Экспериментальные вкладки**: стики, триггеры и вибрация, включаются в **«О программе» → «Экспериментальные настройки»**. Настройки применяются в память активного профиля в прежнем формате 7.1; запись на 7.2.x заблокирована. В Linux кривые стиков доступны только для чтения, а сохранение настроек моторов после выключения не гарантируется.
- **Страница «Прошивки»**: отдельно выбираются доверенный локальный бинарник `flydigi-vader-5-pro-flasher` и образ `.bin`; доступны проверки `inspect`, `verify` и dry run без записи; реальная прошивка открывается в видимом терминале с родным подтверждением CLI. Встроено локальное меню перехода 7.1.5.4 ↔ 7.2.2.8. Прошивальщик и образы прошивок не входят в комплект и не скачиваются автоматически.
- **SDL3, Steam и Padctl для Linux**: исходники и скрипты пропатченной SDL3, вибрация через Xbox-интерфейс, переключатель `vader5`, правила udev и интеграция с Padctl.

### Установка — Windows x64

Скачайте ZIP **Windows x64** из [Releases](https://github.com/AltMugen/Vader5-Control/releases), полностью распакуйте его в отдельную папку и запустите **`Vader5-Control.exe`**. Оставьте рядом каталоги `runtime`, `qt`, `gui` и `factory`. Устанавливать Python отдельно не нужно.

Поддерживается Windows 10 / 11 x64. Сборка проверена запуском под Wine; на реальном Windows-оборудовании её ещё стоит проверить.

### Установка — Linux x86_64

Нужны Python **3.11–3.13** и графическое окружение. Qt и SDL входят в установщик. Запустите из папки загрузок от обычного пользователя (без `sudo`):

```bash
bash Vader5-Control-2.1.0-Linux-x86_64.run
```

Запуск — **Vader5 Control** в меню приложений или `~/.local/bin/vader5-control`. Для обновления закройте приложение и запустите новый установщик. Для удаления запустите установщик с параметром `--uninstall`; пользовательские пресеты сохранятся. Установщик приложения не меняет Steam, Padctl, правила udev и системные службы.

Для запуска из исходников следуйте [START-RU.md](START-RU.md): создайте `.venv`, установите `qt/requirements.txt`, затем запустите `sh Vader5-Control.sh` (Linux) или `Vader5-Control.cmd` (Windows) либо просто `python3 qt/app.py`. Для тестера на Windows положите доверенную SDL3.dll с поддержкой Flydigi в `gui`; в Linux используется SDL из установленного драйвера или системная SDL3. Заметки для разработки — в [qt/README.md](qt/README.md).

### Первое подключение и подсветка

1. Закройте Steam и подключите геймпад кабелем передачи данных или через 2.4G-донгл.
2. Откройте «Обзор» и считайте устройство. Если Linux запрещает доступ к HID, проверьте [60-vader5-sdl.rules](60-vader5-sdl.rules).
3. В «Подсветке» нажмите «Считать с устройства». Выберите эффект, настройте цвета, яркость и скорость, посмотрите предпросмотр и при необходимости сохраните именованный локальный пресет. Запись в геймпад выполняется только отдельной кнопкой «Применить».
4. На штатной 7.2.2.8 записываются только шесть базовых эффектов LGHT v2. Поканальная статика и покадровая анимация на GPA6 идут через записи LTCF (kind 8) и LANT (kind 10) и требуют совместимой кастомной прошивки; для комбинированных слоёв нужны также LTRX (kind 9) и флаг LSTA `flags & 2`. В продвинутом редакторе загрузите `Gamepad.json` и применяйте сначала LTCF, затем LTRX. На legacy 7.1.5.4 поканальный режим и кадры по-прежнему доступны в прежнем формате.
5. Запись выполняется транзакционно: приложение делает резервную копию, записывает выбранную запись, сохраняет активный слот и проверяет результат обратным чтением. Редактор подсветки не меняет назначения кнопок и макросы.

### Linux: Steam Native, Padctl и пропатченная SDL3

Установщик приложения ставит только само приложение. Патч SDL3 для Steam, служба вибрации, правило udev и команда `vader5` устанавливаются отдельно; зависимости и сборка из исходников описаны в [docs/Linux-SDL.md](docs/Linux-SDL.md) (`./build.sh`, затем `./install.sh`). Установщик драйвера по умолчанию ставит Padctl; для установки без него задайте `SKIP_PADCTL=1`.

Если уже настроены `~/.local/bin/vader5`, пользовательские службы `vader5-rumble` / `padctl` и профиль [Padctl](https://github.com/BANANASJIM/padctl), закройте Steam и переключите режим в «Обзоре» или через терминал. Следуйте подсказкам и переподключите геймпад. Состояние проверяется командами `vader5 status` и `padctl config list`.

Перед переключением режимов закройте Steam и после переключения переподключите геймпад. Тестер ввода только показывает ввод от активного SDL-устройства и не настраивает Padctl. Для прямого доступа к оборудованию и настройки геймпада вернитесь в Steam Native и держите Steam закрытым. Для SDL-ввода нужна прошивка геймпада **7.1.4.1** или новее. Экспериментальный Bluetooth Flashplay настраивается из терминала командой `vader5 bluetooth`; ограничения описаны в [docs/Linux-SDL.md](docs/Linux-SDL.md).

### Обновление прошивки и возврат

Используйте [совместимый прошивальщик](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) и подходящий образ; в разделе «Прошивки» оба файла выбираются отдельно. Приложение проверяет выбранные локальные прошивальщик и образ, запоминает их SHA-256, выполняет `inspect`, `verify` и dry run только для чтения и разрешает реальную запись только после успешных проверок для тех же бинарника, образа и цели. Запись открывается в видимом терминале, где CLI сам запрашивает родное подтверждение; на Linux для `main` в этом терминале дополнительно используется `sudo`. В фоне прошивка не выполняется, восстановление после неудачной записи не поддерживается.

Меню **«Переход 7.1.5.4 ↔ 7.2.2.8»** открывает в терминале локальную утилиту `factory/`. Она умеет проверить или скачать официальный комплект со сверкой SHA-256, показать план, обновить строго по порядку **SI 3.6.0.5 → RF 1.0.4.8 → Main 7.2.2.8** и вернуть Main на разрешённый официальный образ 7.1.5.4. Установка Main 7.2.2.8 на старую SI 3.5.1.7/3.5.1.8 нарушает работу дополнительной платы; приёмник обновляется отдельно. Полный порядок действий описан в [factory/README.md](factory/README.md).

### Благодарности и ссылки

- [savely-krasovsky/flydigi-vader-5-pro-fw](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw) и [flydigi-vader-5-pro-flasher](https://github.com/savely-krasovsky/flydigi-vader-5-pro-flasher) — восстановление прошивки, исследование протокола и открытый прошивальщик.
- [BANANASJIM/padctl](https://github.com/BANANASJIM/padctl) — исследование донгла Vader 5 Pro и его HID-интерфейса ввода.
- [OpenFlydigi](https://github.com/mkaliaha/openflydigi) — документация и исследование протокола GPA6/LGHT.
- [firefloc, vader5-pro-linux-fix issue #8](https://github.com/DuncanTPerkins/vader5-pro-linux-fix/issues/8) — исходный метод подмены SDL в Steam с подгонкой размера файла.
- [SDL](https://github.com/libsdl-org/SDL), [Qt](https://www.qt.io/) и [Qt for Python](https://doc.qt.io/qtforpython-6/) — библиотеки ввода и интерфейса. Лицензии и уведомления: [gui/THIRD_PARTY_NOTICES.md](gui/THIRD_PARTY_NOTICES.md).
