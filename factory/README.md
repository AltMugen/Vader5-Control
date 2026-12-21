# Vader 5 Pro factory updater (7.1.5.4 / 7.2.2.8)

Локальный CLI-установщик штатного перехода **Flydigi Vader 5 Pro (F5, DeviceType 130)**
на связку **Main 7.2.2.8 + SI/JL 3.6.0.5 + RF 1.0.4.8 + приёмник 0.4.8.5** для
**Linux x86_64 (Wine)** и **Windows x64**.  
Local CLI installer for the factory transition to **Main 7.2.2.8 + SI/JL 3.6.0.5 +
RF 1.0.4.8 + receiver 0.4.8.5** for **Linux x86_64 (Wine)** and **Windows x64**.

> Черновики пользовательских описаний для последующей редакции лежат в
> [`descriptions/ru.md`](descriptions/ru.md) и [`descriptions/en.md`](descriptions/en.md).

## Русский

### Главное

- Вход: проводной контроллер с Main **7.1.5.4** или **7.2.2.8**; для 7.1.5.4
  поддерживаются старые SI **3.5.1.7** и **3.5.1.8**. Целевые версии проверяются
  после каждой перезагрузки.
- Порядок контроллера строго **SI -> RF -> Main**. Поставить Main первым нельзя:
  новая Main 7.2.2.8 со старой SI 3.5.1.7/3.5.1.8 приводит к некорректной работе
  дополнительной платы; утилита откажется начинать Main без подтверждённых
  SI 3.6.0.5 и RF 1.0.4.8.
- **Приёмник обновляется отдельно** командой `update-receiver` в режиме донгла
  (контроллер включён и связан с приёмником), с проверкой версии до и после.
- Прошивка выполняется только официальным `FirmwareConsole.exe` из Space Station
  **4.2.2.3** и исходной `jl_firmware_upgrade_x64.dll`. Самодельной записи raw
  flash в OTA здесь нет.
- На **Windows** `FirmwareConsole.exe` выполняется штатно.
- На **Linux** `FirmwareConsole.exe` запускается через Wine с
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`. Проверенный SCSI-мост перехватывает
  только raw-доступ официальной JL-DLL к `\\?\D:` и отправляет реальные команды
  через локальный SG_IO строго выбранному `/dev/sgN` того же физического
  USB-порта BR23/UBOOT1.00 (`4c4a:2342`). Другие диски и устройства не
  открываются и не доступны.
- Проверка SI: на legacy Main команда `0x1F 02` переводит устройство через
  `057e:2009` в `4c4a:2342 BR23UBOOT1.00`. На Linux возможна ошибка
  `xHCI descriptor read error -75`; помогает USB-C OTG-хаб. Утилита также умеет
  пересканировать/перепривязать **только** целевой USB Mass Storage к
  `usb-storage` (`vader5_factory_updater/linux_storage.py`).
- При ошибке любой проверки (хеш, версия, код возврата, `failed`, пустой stderr/
  ненулевой код, отсутствие целевой версии после перезагрузки) работа
  останавливается, следующие этапы не запускаются.

### Комплект `dist/kit` и проприетарные файлы

Официальные образы, `FirmwareConsole.exe`, `jl_firmware_upgrade_x64.dll`,
`hidapi.dll` и вспомогательные файлы **не входят в Git**. Они собираются локально
в `dist/kit` командой `fetch-kit` из проверенных источников с обязательной
сверкой SHA-256:

| Компонент | Источник | SHA-256 |
|---|---|---|
| Space Station 4.2.2.3 | официальный CDN Flydigi | `cee0ffe9ae6101256003995b424acf51b9518aa90736258872a0d710f0172e9f` |
| SI 3.6.0.5 (`5.0/si_chip_V3605.ufw`) | Space Station 4.2.2.3 | `4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53` |
| legacy SI 3.5.1.8 (`4.0/si_chip_V3518.ufw`) | Space Station 4.2.2.3 | `b9463b4cd73bd364144fb98997816bb52f134b8da03df2115d47f106de910005` |
| Main 7.2.2.8 | CDN из публичного `docs/flashing.md` | `16f5c6e953fa14758bc337e9f61c5ecad75dd7a01918b7a72a66763d82a542db` |
| RF 1.0.4.8 | CDN из публичного `docs/flashing.md` | `b8dae900e58b69fc6b0329bba89041042520d7aaf27860d44ca42e08a14d3eec` |
| Dongle 0.4.8.5 | CDN из публичного `docs/flashing.md` | `3116de578957f4745b794a75a412ab9ef6d098e3da4d639889bedc4e9edd2519` |
| FirmwareConsole.exe 4.2.2.3 | Space Station 4.2.2.3 | `76ececaa988c5493d38d045e366e7d327112c9f29d8be717a6b2be1ead70c971` |
| jl_firmware_upgrade_x64.dll 4.2.2.3 | Space Station 4.2.2.3 | `b29e78f9f9445251f5a59fd873fc00a5f058e73920575706080ece313553bdb1` |
| hidapi.dll 4.2.2.3 | Space Station 4.2.2.3 | `d4c05ba2138cb5259a7f796464b5eaa63b9f8f67bb5cb003f96989244ee01583` |

Linux-распаковка Inno Setup 7 выполняется `crazy-max/innoextract` **v1.13.0**
(`innoextract-linux-amd64`, SHA-256
`c898db2ecc282ff8d943e9868d03dd6f1fc6069ddd40430341b211f93826b360`); Windows
вариант — `innoextract-windows-amd64.exe`. Старые образы 5.0 из установщика
4.2.2.3 (`7221/1043/0483`) не используются: утилита берёт актуальные официальные
`7228/1048/0485` и проверяет их хеши.

`fetch-kit` умеет работать офлайн, если передать локальный официальный
установщик и локальные образы (они всё равно сверяются по SHA-256):

```bash
./vader5-factory-updater fetch-kit \
  --installer /path/to/Flydigi_Space_Station_setup_4.2.2.3.exe \
  --image main=/path/to/OTA_F5_MH2113_Refactor_V7228_1130.bin \
  --image rf=/path/to/OTA_F5_8208_V1048_1130.bin \
  --image dongle=/path/to/OTA_F5_Dongle_V0485_1130.bin
./vader5-factory-updater verify-kit
```

### Сборка пакетов и локальные артефакты

```bash
# Linux x86_64: собрать proxy DLL (x86_64-w64-mingw32-gcc) и оба архива в dist/release
./scripts/build.sh
# Windows x64 (PowerShell, Python 3): собрать zip
powershell -ExecutionPolicy Bypass -File scripts/build.ps1
```

Архивы создаются только локально в `dist/release/` и не коммитятся. В
Linux-архив входит собранный нами proxy `jl_firmware_upgrade_x64.dll` (наш код);
проприетарные файлы в архивы не входят — они добавляются пользователем в
`dist/kit` через `fetch-kit`.

### Запуск

```bash
./vader5-factory-updater inspect
./vader5-factory-updater update-controller --dry-run
./vader5-factory-updater update-controller --yes
./vader5-factory-updater update-receiver --dry-run
./vader5-factory-updater update-receiver --yes
```

На Linux для Wine-моста нужен доступ к `/dev/sgN` (обычно root или группа
`disk`), собранный proxy и установленный `wine`. По умолчанию используется
`WINEPREFIX` пользователя; можно задать `--wineprefix` / `--wine`,
`--proxy-dll`, `--work-dir`, а для проверки без реального выполнения —
`--dry-run`. На Windows нужен Python 3.11+; `hidapi.dll` берётся из
проверенного `dist/kit`.

### Тесты (без реальных устройств)

```bash
python3 -m unittest discover -s tests -v
```

Тесты используют только синтетические sysfs-деревья, поддельные USB/HID/SCSI
ответы и mock-процессы; USB/HID/Bluetooth не открываются, прошивка не
выполняется.

## English

### Overview

- Inputs: wired controller with Main **7.1.5.4** or **7.2.2.8**; on legacy 7.1.5.4
  both SI **3.5.1.7** and **3.5.1.8** are accepted. Target versions are verified
  after every restart.
- Controller order is strictly **SI -> RF -> Main**. Installing Main first is
  refused because Main 7.2.2.8 with old SI 3.5.1.7/3.5.1.8 breaks the auxiliary
  board; Main requires confirmed SI 3.6.0.5 and RF 1.0.4.8.
- **The USB receiver is updated separately** by `update-receiver` in dongle mode
  (controller awake and paired), with before/after checks.
- Flashing uses only the official Space Station **4.2.2.3** `FirmwareConsole.exe`
  and the original `jl_firmware_upgrade_x64.dll`. There is no homemade raw-flash
  OTA writer.
- On **Windows** `FirmwareConsole.exe` runs natively.
- On **Linux** it runs under Wine with `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`.
  The local SCSI bridge intercepts only the official JL DLL's raw `\\?\D:`
  `CreateFile`/`DeviceIoControl` and forwards real commands via SG_IO to exactly
  one `/dev/sgN` of the same physical `4c4a:2342 BR23 UBOOT1.00` USB port. No
  other disk is exposed. Without `--write` only verified read/RAM-loader CDBs are
  allowed; with `--write` only bounded Flydigi vendor opcodes are allowed.
- Verified SI entry: legacy Main command `0x1F 02` moves through `057e:2009`
  to `4c4a:2342 BR23UBOOT1.00`. Linux may show xHCI descriptor read error -75;
  a USB-C OTG hub helps. The tool can also rescan/rebind **only** that target
  USB Mass Storage interface to `usb-storage`.
- Any failed check (hash, version, return code, `failed`, stderr, missing target
  version after restart) stops the run fail-closed; later phases never start.

### Local kit and proprietary files

`fetch-kit` downloads the official installer via the pinned URL and verifies all
SHA-256 values listed above, extracts with `innoextract` v1.13.0 on Linux (or the
Windows build on Windows), copies the official images and `FirmwareConsole.exe`,
the original JL DLL, `hidapi.dll` and Main's `tool/mhtool` helper into `dist/kit`.
`dist/kit` is ignored by Git. Local `--installer` and `--image KEY=PATH` inputs
are supported and still hash-checked.

### Commands

```bash
./vader5-factory-updater verify-kit
./vader5-factory-updater inspect
./vader5-factory-updater update-controller --dry-run
./vader5-factory-updater update-controller --yes
./vader5-factory-updater update-receiver --yes
```

On Windows use `vader5-factory-updater.cmd` with Python 3.11+. On Linux the Wine
bridge needs access to the selected `/dev/sgN` and a locally built proxy DLL.

### Tests

```bash
python3 -m unittest discover -s tests -v
```

All tests use synthetic fixtures only: no hardware, USB, HID, Bluetooth or flash.

### Safety notes

Close Steam, games, Flydigi Space Station and other controller software before
running. Keep USB connected and powered. Do not retry blindly after a failed or
uncertain flash. The verified SI path relies on the separate BR23 bootloader; a
failed Transfer leaves the controller in an intermediate state until the official
SI stage completes. Do not intentionally disconnect during a phase.
