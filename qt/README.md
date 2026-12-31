# Vader5 Control · Qt Quick

[Запуск из исходников](../START-RU.md) · [Установка и совместимость](../README.md)

Интерфейс находится в `qml/`, модель черновиков и мост Qt в `vader5qt/`. Модуль `compat.py` подключает протоколы из `../gui/` без GTK. Именованные пресеты хранятся в каталоге `vader5-control/lighting` внутри XDG_CONFIG_HOME или APPDATA.

Для проверки из корня проекта в активированном окружении выполните

```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONPATH=qt python -B -m unittest discover -s qt/tests
python -B -m unittest discover -s gui/tests
(cd factory && PYTHONPATH=. python -B -m unittest discover -s tests)
```

## Безопасность снимков и операций

- Черновики привязаны к HID-экземпляру, версиям компонентов и слоту. При переходе между слотами изменения остаются в исходном черновике; отдельная кнопка с подтверждением копирует только изменённые слои. Идентификатор платы/UID не предоставляется текущими командами GUI, поэтому снимок не является доказательством физической идентичности при переподключении через тот же приёмник. Перед записью заново проверяются актуальный A1, identity/slot и исходные записи. Снимок не означает непрерывную проверку подключения.
- Резервные копии RGB хранятся в подкаталогах `backups/<id>/profile-N/`, в записи сохранены HID-идентификатор и слот. Откат исходного профиля 1 доступен только на исходном устройстве в активном профиле 1.
- При невозможности подтвердить запись снимок считается устаревшим. После A7 перечитывается согласованный снимок и LSTA; если LSTA отсутствует, сообщается только о подтверждении записи в RAM, не о подтверждённом постоянном сохранении. Перезапуск контроллера этим не проверяется.
- Встроенная запись, тестер и запуск внешних процедур не идут параллельно; окно не закрывается посреди внутренней операции. Для внешней команды используется видимый терминал с родным подтверждением CLI, без передачи stdin из UI. Внешняя операция разблокируется только по маркеру фактического завершения дочерней команды. Если окно приложения закрыть, маркер сохраняется и при следующем запуске блокирует операции до завершения.
- Если терминал пропал или маркер не появился, **не отключайте контроллер и не выполняйте повторную запись**. Сначала убедитесь, что процедура действительно остановлена/завершена. После перезапуска компьютера, если он подтверждён приложением, используйте кнопку снятия блокировки и выполните заново inspect и считывание. Это не запускает запись. При повреждении маркера или недоказанном перезапуске блокировка не снимается автоматически: только после проверенного завершения всех процедур и перезапуска компьютера можно вручную переименовать каталог `active-terminal` в пользовательском `vader5-control` (Linux: XDG_CONFIG_HOME или ~/.config; Windows: LOCALAPPDATA) в архивный, закрыв приложение. После запуска обязательна новая проверка состояния. На Windows подтверждение reboot по счётчику uptime консервативно; если кнопка недоступна, не считайте это разрешением продолжить.
- Нативный Go-план SI/RF/Main доступен в существующей вкладке «Прошивки»; прежний заводской инструмент остался явно отмеченным fallback в ручном режиме. Для квалифицированной GPA6 7.2.2.8 есть нативный редактор точек стиков/триггеров XMUL v10 с проверкой исходного слота/снимка и CRC. Аппаратные параметры GPA6 пока не поддерживаются; legacy 7.1 редакторы не используются для GPA6.

## Просмотр без подключения

`python -B qt/tests/ux_smoke.py --interactive` открывает интерфейс с синтетическим контроллером, отдельными временными настройками и отключёнными физическими вызовами, записью, прошивальщиком и терминалом. Синтетические кривые XMUL можно прочитать в preview; реальных HID-вызовов нет. Для автоматических скриншотов RU/EN на размерах 1000×660 и 1240×840: `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python -B qt/tests/ux_smoke.py /tmp/vader5-screens`. Не используйте реальную установку для preview.

### Предпросмотр подсветки

Покой и демонстрация — разные состояния. В покое кнопки/триггеры отпущены, условный наклон в центре (как у Main при отсутствии IMU); обычный зарядный индикатор зависит от считанного состояния зарядки. Кнопочная реакция Mode/заряда не активируется сама. «Демонстрация» явно имитирует движение/заряд либо реакцию выбранного слота. Это локальная имитация, не телеметрия SI; отображаемый цвет может отличаться из-за фактического наклона, напряжения батареи, динамического состояния эффектов и физического LED. LTCF/LTRX используют ту же целочисленную Q16-композицию и маску, что и C-рендер Main. Штатные эффекты и интерполяция кадров SI остаются приближёнными.

### GPA6: вибрация (экспериментально)

- Четыре кривые XMUL v10: local 6/7 — левый/правый триггер (игровой отклик); grip 8/9 — левая/правая рукоятка. «Сила» меняет пик выходной кривой, сохраняя X и пропорции активных Y. Если вся кривая была нулевой, при явном увеличении задаётся линейный отклик по её X. Бит 0 grip включает соответствующую кривую; остальные биты, неиспользуемые точки, макросы и неизвестные записи сохраняются побайтно. Пустые/отсутствующие записи не синтезируются.
- HapticProfile/overrides (kind 6) показываются справочно, команда 0x53 не используется для изменения режимов. Для записи XMUL нужен свежий квалифицированный снимок, подтверждённая расширенная LSTA без dirty/save_error, разрешённый доступ и отсутствие владельца. Резервная копия всего исходного XMUL проверяется до A4. После A4 проверяются весь результат, CRC и активный слот; A7 запрашивает сброс всех ожидающих сохранений, не подтверждает Flash. После A7 RAM повторно читается и сверяется.
- Экспериментальная запись отключена по умолчанию. Включение только на один Apply: **не переключайте профиль и не нажимайте соответствующие кнопки во время передачи**. Прошивка 7.2 допускает гонку смены слота после последней проверки перед A4 commit. Host проверяет её до и после, но не гарантирует атомарность. Не повторяйте и не откатывайте запись вслепую при любой ошибке; заново считайте состояние. Реальные записи этим изменением ещё не проверены.
- Короткий пользовательский тест 0x12 передаёт только два значения игрового L/R отклика, не четыре отдельных мотора. Он шлёт пять команд через 50 мс и нулевую в finally; Main сам сбрасывает значения после 100 тиков без повторения. Вибрация зависит от текущих кривых/режимов. ACK или измерения движения нет. Команды проверены только на синтетическом транспорте.

### GPA6: стики и триггеры (экспериментально)

- Теги XMUL 1/2 (стики) и 3/4 (LT/RT): X/Y 0–255, два конца и до двух промежуточных узлов. График отражает сохранённые узлы, а не аппаратную калибровку или измеренный ответ. X не убывает; X начала строго меньше X конца. Флаги Invert X/Y/Clamp меняются только у стиков (биты 0/1/2 записи). Неизвестные биты, зарезервированные байты, оставшиеся неактивные узлы, другие секции и макросы сохраняются побайтно. Пустые или отсутствующие записи не синтезируются.
- Черновик ограничен одним разделом и активным снимком. Добавление/изменение точек не пишет устройство. Сначала разрешите экспериментальную запись, затем подтвердите применение. Перед записью общий A4-транспорт проверяет доступ, активный слот, идентичность, LSTA, CRC, исходный полный XMUL и резервную копию. После A4 и A7 повторно сверяется полный RAM-блок. A7 — запрос общего сохранения, не чтение Flash. Не переключайте профиль во время передачи; после любой ошибки считайте заново. Гонка переключения слота на текущей прошивке не устраняется одним хостом. Реальные записи этим коммитом не тестировались.

#### Основной редактор стиков GPA6

- Основной режим: проценты мёртвой зоны (`start_x`), компенсации (`start_y`), начала максимума (`end_x`) и максимума выхода (`end_y`); у изменения одного поля не двигаются соседние точки. Границы вычисляются по оставшимся узлам; повторный выбор отображаемого округлённого процента не изменяет исходный байт. Для точной правки 0–255 переключитесь в расширенный режим. «Круг»/«Квадрат» — установленный/снятый бит 4 (`is_round`), остальные флаги без изменений.
- Пять чувствительностей соответствуют координатам публичного web Space Station (basic stick asset `StickBody-ZDYt1HRc.js`, сверено 2026-12-22). Стандартная: (85,85),(170,170); Плавная: (85,50),(170,200); Быстрая: (60,160),(160,235); Динамическая: (80,50),(175,210); Мягкая: (85,70),(170,185). Выбор заменяет кривую, сохраняя исходный `start_x`, устанавливает `start_y=0`, конец (255,255) и две точки. Флаги сохранены. Если имеющаяся мёртвая зона несовместима с первой точкой, выбор недоступен. Всё остаётся черновиком до явного применения.
- Переключение между legacy 7.1.5.4 и GPA6 7.2.2.8 сбрасывает временные черновики редактора и экспериментальное разрешение записи. Legacy UI, форматы и команды не изменены.

### GPA6: общие параметры устройства

- Один блок «Общие настройки» в существующем Обзоре появляется автоматически после чтения квалифицированного GPA6 7.2.2.8 с расширенной LSTA и A3 kind 1 длины 82. Старые прошивки продолжают показывать прежний legacy UI/аппаратные параметры в разделе стиков; при неподтверждённом формате сохраняется прежний путь Allow third party, без дублирующих страниц.
- Проверенные ключи A0 (raw offset от начала CURRENT_SETTINGS): 0x14 quick profile switch (6), 0x17 Turbo/local mapping (42), 0x19 stick center auto-adjust (41), 0x20 sleep (5), 0x22 stick resolution 8–12 (45), 0x25 third party (49), 0x26 Logo as Xbox (54). Остальные параметры, включая частоту опроса, не редактируются; неизвестные значения неподдерживаемых полей не нормализуются. Факты сверены по `main/profile/global_config.h`, `main/protocol/option_commands.c`, `main/protocol/profiles.c`, публичному web Space Station `index-CXAWvzQ0.js`.
- Правила сна соответствуют **кастомной прошивке** `control/sleep_policy.c`: 0 = 15 мин по умолчанию, 1..254 = минуты, 255 = отключить idle timeout только при связи. Без связи idle timeout 60 сек. Предлагаемые варианты 0/1/5/15/60/180/255; сохранённое произвольное значение 2..254 показывается неизменным, пока явно не выбран другой вариант. Частоты опроса не добавлены. Автокалибровка сбрасывает окна отслеживания центра; изменение разрешения меняет выходные отчёты, поэтому оставьте стики неподвижными.
- Черновики привязаны к прочитанной идентичности/слоту и сбрасываются после обновления. Пакет выполняет A0 последовательно только после явного Apply и полного подтверждения, сначала делает проверяемую побайтовую копию 82-байтного блока. Перед каждым изменением сверяются A1, A3, профиль, устройство и volatile third-party claim; после каждого — весь блок и ожидаемый global CRC16 без изменения остальных A1 CRC. Пакет не атомарен. При первой ошибке не отправляются дальнейшие команды; указан счётчик подтверждённых опций, снимок становится устаревшим. Не переключайте профиль и не запускайте взаимодействующее ПО во время записи. A0 планирует SAVE_LATER, A7 не вызывается; RAM verification не является доказательством сохранения во Flash. Редактор проверен только на синтетических устройствах.

### GPA6: маппинги, макросы и аналоговые зоны (экспериментально)

- В существующем меню появляется одна вкладка «Маппинги и макросы», если включены экспериментальные настройки в разделе «Настройки». До определения прошивки вкладка доступна только для чтения; при подтверждённой старой 7.1.5.4 она скрывается. Внутри вкладки четыре режима: основные, расширенные, макросы, зоны/оси. Кнопки A/B/X/Y/LB/RB/Select/Start/LS/RS, крестовина, C/Z/M1–M6 и LT/RT — нативные источники 0–23. Выходные цифровые кнопки 0–13; LT/RT и стики симулируются отдельными действиями. Общая интерактивная векторная схема лицевой и задней сторон используется в маппингах и тестере; выбор источника не изменяет настройки. Иконки и QML независимые, vendor JS и графика не включены.
- Нативные XMUL v10: до четырёх слоёв, 32 активаторов на слой, пять событий на активатор, 16 макросов на слой, 32 шага на макрос, до четырёх зон триггера и восьми зон стика, 4096 байт суммарно. Семь событий Hold/Tap/Long/Double/Press/Release/Toggle. Повтор Tap/Long/Double одного активатора и повтор Toggle одной кнопки не создаются (ограничение текущего runtime); существующие записи не переписываются автоматически. Hold-порог фиксирован в прошивке, double-window редактируется. Типы целей: геймпад, USB HID клавиатура и модификаторы, мышь/медиа, Turbo, Shift hold/toggle, macro ID, перемещение/колесо, L/R sticks/triggers/motor simulation. Shift-сочетания поддерживаются через отдельный слой; произвольные многокнопочные источники в v10 отсутствуют. Pulse Turbo/Shift и повторные macro pulse не предлагаются как штатное действие.
- Макросы: create/delete (ссылки защищены), copy/duplicate между слоями, имя профиля и макроса в проверенной TLV32 metadata, ID с обновлением ссылок, четыре нативных режима и интервал, нативные press/release timestamp, вставка, удаление, редактирование цели, предупреждение о непарных событиях, визуальный таймлайн. Переход в режим удержания/из него требует отдельного предпросмотра до/после и явного подтверждения: при входе остаются уникальные нажатия (без симуляции стиков), при выходе каждое нажатие получает отпускание. Интервал 50 мс по умолчанию как в web, настраивается; имя, ID и нетронутые поля сохраняются. Превышение 32 шагов/65535 мс отклоняется без частичного изменения. На текущей прошивке есть известное ограничение пересечения macro owners; физический результат макросов не подтверждён. Предпросмотр никогда не отправляет выходные события. Импорт/экспорт макросов отключён и в проверенном официальном web UI; собственный файловый формат здесь не добавлен.
- Запись макроса — только по явной кнопке, CMD20 subscribe и CMD21 event notices; не более 20 секунд/32 событий, stop/cancel и disable в finally. Только сбалансированные пары добавляются атомарно в черновик, не на устройство. Закройте сторонние программы: подписка глобальная, отсутствие чужого слушателя не удостоверяется протоколом. События без номера/аппаратного времени, очередь восемь записей, возможны пропуски; время приблизительное по хосту. Записываются 14 цифровых выходов и бинарные пороги LT/RT; C/Z/M и неподдержанные источники не превращаются в выдуманные выходы. Аналоговая амплитуда не записывается, глобального keyboard hook нет. Физическая запись не тестировалась. «Прослушать кнопку» использует тот же ограниченный CMD20/21 канал не более 10 секунд: выбирает только первое новое нажатие из 24 источников, включая C/Z/M1–M6, не изменяя маппинги или макросы; начальные отпускания игнорируются, отмена/таймаут не выбирают кнопку. Режим удержания при записи сохраняет только уникальные нажатия; другие режимы — полные пары.
- Зоны: LT/RT и LS/RS, нативные границы 0–255, действия, 4/8/4-wide направления; маска TLV35 включает/подавляет родные аналоговые оси слоя. TLV34 stick-to-mouse: выбор стика, exclusive и точная кривая скорости. Нативный digital Disable из web UI кодирует button ID255, который текущая строгая прошивка отвергает; UI чётко отличает удаление назначения (возвращает native) от неподдержанного Disable. TLV33 tilt-to-stick сохраняется и проверяется core; отдельный gyro/tilt редактор пока не выставлен в этом UI. Неизвестные TLV, flags, неактивные записи/байты сохраняются; неопознанная TLV32 помечается read-only, структурные изменения с риском наследования имени отклоняются.
- Запись требует нового снимка, чистой LSTA, свободного разрешённого стороннего доступа, явного opt-in и отдельного подтверждения. Проверяются точный исходный XMUL, A1/A3, идентичность, слот, резервная копия, A4 до и после, весь результат после A7. **Не переключайте профиль во время записи**: в установленной прошивке остаётся гонка A4, хост только обнаруживает несогласованность. A7 запрашивает сохранение всех ожидающих настроек, не удостоверяет Flash; не повторять и не откатывать вслепую. Проверено на синтетическом транспорте и core validator Main, не на реальном контроллере.

### Нативный Go-план прошивки

- Выберите или перетащите локальные `.bin` и `.ufw` в отдельные секции Main, RF и SI. Обновление USB-приёмника вынесено в отдельное окно. Для SI выберите только целевой заводской образ 3.5.1.8 или 3.6.0.5; программа проверяет ожидаемый исходный физический payload по закреплённому SHA-256 и сохраняет полный дамп перед записью. Если служебный RAM-загрузчик ещё не сохранён локально, одноразовая кнопка подготовки получает его с закреплённого GitHub URL либо импортирует локальный файл; SHA-256 проверяется до применения. Добавление только классифицирует файлы; программа не запускает inspect или запись сама. Backend закреплён за v0.5.0 с поддержкой NOR 0x856013 и guarded Main на Windows, Linux `73922bf`, Windows `6ec0da9`, проверяется SHA-256. Исходный Git bundle прошивальщика поставляется отдельно. Нет автоматических скачиваний, только явная подготовка SI. В сборке `qt/native-flasher/` ожидаются соответствующие проверенные исполняемые файлы и уведомления о лицензии; иначе выберите подходящий локальный бинарник.
- Для известной заводской или текущей проверенной сборки роль определяется точным отпечатком, а новые кастомные образы требуют явного локального metadata-файла рядом с образом (`<binary>.json`). Пример структуры, замените хеш, размер и commit реальными значениями:

```json
{
  "schema": "vader5-native-image-v1",
  "model": "Flydigi Vader 5 Pro",
  "target": "main",
  "version": "7.2.2.8",
  "sha256": "64 hex characters",
  "size": 123456,
  "source_commit": "40 hex git commit"
}
```

- Поддерживаемые объявленные версии новых образов: `main` 7.2.2.8, `rf` 1.0.4.8, `dongle` 0.4.8.5. Декларация версии в sidecar не аутентифицируется CLI; перед записью нативный `verify` проверяет фактическую совместимость цели/образа. Неподтверждённый или неоднозначный файл не считается готовым к записи.
- Порядок нативного перехода: RF 1.0.4.8 → SI 3.6.0.5 → Main 7.2.2.8; приёмник отдельно. Если свежий inspect подтверждает уже совместимую SI, дополнительный образ не нужен (версия не доказательство побайтного совпадения); для RF/приёмника проверяется и CRC, для Main равная версия не означает равный образ. При несовместимых SI/RF Main блокируется, даже если его файл выбран. Для SI нужен только целевой заводской UFW и проверенный локальный кеш RAM-загрузчика; исходная память проверяется по закреплённому SHA-256, полный бэкап автоматически сохраняется до записи. Для обратного перехода порядок Main 7.1.5.4 → SI 3.5.1.8, RF и приёмник не меняются.
- Сначала inspect, затем verify + dry run только для следующего компонента. Запись — отдельное подтверждение с SHA-256 и видимый терминал, где CLI сам проверяет устройство и запрашивает ввод. Не вводим пароли или подтверждения и не запускаем следующий этап автоматически. После записи пройдите новый inspect. Ручной режим/старый заводской инструмент остаётся отдельно свёрнутым; не смешивайте сценарии. На одном реальном Windows-контроллере проверены считывание версий, RF dry-run и отдельно полное чтение SI; запись Main через GUI проверена на одном геймпаде (запасной слот сверён, исходный контроллер вернулся; активный Main CRC не выдаётся). На одном геймпаде под Windows проверено восстановление заводской SI 3.6.0.5 из совместимого образа с изменениями только палитры: полный бэкап, побайтовая сверка результата и неизменившегося хвоста, нормальный возврат. Один откат SI 3.6.0.5 → 3.5.1.8 под Windows подтверждён после записи 1d13370 отдельной сверкой чтением в 3fc721e и возвратом геймпада. Непрерывный откат с новым бинарником, обратный переход SI, запись RF и приёмника пока не проверены. Запуск SI требует прав администратора. Восстановление после сбоя не обещано. Если BR23 не получил SCSI-интерфейс и журнал однозначно подтверждает, что запись не началась, после полного завершения терминала отключите USB, удерживайте Start 8 секунд, оставьте устройство выключенным минимум 20 секунд, затем включите и подключите кабель. Этот порядок наблюдался на одном аппарате и не гарантирует восстановление; заново считайте версии. Если геймпад не выключается, не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте запись до восстановления штатной связи. При неопределённой записи не отключайте питание и не повторяйте прошивку вслепую.
- `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python -B qt/tests/native_firmware_ui_smoke.py /tmp/vader-native-ui` — fake-план, реальное синтетическое drag/drop событие, покомпонентное подтверждение в UI без запуска CLI или доступа к устройству.

### Optional firmware download catalog

The catalog is a separate, download-only module (`vader5qt/firmware_catalog.py`,
`vader5qt/firmware_catalog_qt.py`, `qml/FirmwareCatalogPanel.qml`). The old local-file
flasher and pinned native executable are unchanged. Set
`VADER5_FIRMWARE_CATALOG=0` when launching to disable the catalog; packagers can
omit all three module files and the existing app will still start in legacy mode.

The catalog lists two complete, unmodified factory kits (Main 7.1.5.4 and 7.2.2.8) from the dedicated [AltMugen stock firmware mirror](https://github.com/AltMugen/flydigi-vader-5-pro-stock-firmware), plus individual `.bin`/`.ufw` assets from the two GitHub release repositories. Each factory file has an exact pinned URL, size and SHA-256. No archives or executable files are downloaded. The older kit exposes only Main 7.1.5.4 and factory SI 3.5.1.8 to the automatic rollback workflow; historical RF 1.0.2.4 and USB 0.4.6.7 are reference-only. The supported rollback leaves RF and receiver unchanged, restores Main first, then SI, and is not a full factory restoration. The existing native transition and backup gates remain unchanged.

For an upstream kit lacking SI, the explicitly selected, default-off factory mirror option downloads only the exact 355104-byte factory SI 3.6.0.5 image from the same dedicated mirror, SHA-256 `4634d9594dbea7ed1bd981a791489e8c4352279842f86e84f60c336662eccb53`. It is not a custom SI and does not substitute other components. Firmware compatibility still depends on the existing device plan.

Downloads require a user click; individual requests retry temporary connection/TLS failures at most twice (three attempts total), with a visible retry count and Cancel. Certificate/trust, HTTP status, redirect, digest, size and schema failures are not retried. Cancellation prevents adding a kit; partially received data cannot enter the plan. GitHub transport SHA-256 digests and pinned stock
hashes are checked before saving. Unknown/no-digest images cannot be added to the
plan. A verified transport digest alone is not proof of hardware compatibility.
Fork images use separately downloaded, digest-checked published metadata where
available. For precisely pinned upstream v0.1.0 and v0.2.0 images only, the catalog creates
an explicit local planner declaration based on the release's documented factory
versions and tagged commit; it is not a publisher signature. Unknown future
upstream images remain download-only until separately reviewed. The existing
native verifier, per-component confirmation, compatibility and backup rules are
not bypassed. A normal separate click adds a recognized download to the existing
plan; the catalog never inspects devices or calls the flashing CLI.

Offline verification: `PYTHONPATH=qt python -m unittest discover -s qt/tests -p test_firmware_catalog.py` and `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONPATH=qt python qt/tests/firmware_catalog_ui_smoke.py` (mocked network and
 fake flasher, both enabled/disabled states). On one physical Windows controller the stock catalog downloaded and verified Main/RF/receiver, and native inspect plus RF dry-run passed without writing.

#### Fork feature audit (2026-12-25)

Compared actual upstream `master` (`504e6c50eee78ee6baf84338b31bdc5ac3a97fdf`)
with the published [preview 3 tag](https://github.com/AltMugen/flydigi-vader-5-pro-fw/releases/tag/altmugen-0.1.0-lighting.3)
(`9deae97f4a47c43dbeb6408e27cdd4e0da7eaf3b`, 19 commits, 83 changed files).
[PR #3](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw/pull/3) was open at that commit;
[PR #5](https://github.com/savely-krasovsky/flydigi-vader-5-pro-fw/pull/5) was separate source-only
SI research and not a flashable release. Fork default `master` is a different branch tip,
`4ba98f3aa455371343d1a9b0776379dc019aa4bb`; the published release is not built from it.
The app shows an expandable Russian/English matrix only for exact reviewed tag/digest/role
combinations. It does not interpret mutable branch heads as release contents.

| Preview | Main | Controller RF / USB receiver | SI |
| --- | --- | --- | --- |
| 1 (`d99a60b`) | EF axes, separate grip-linked LT/RT; custom lighting layers, settings persistence, SPI/renderer and profile-list improvements | stop/backpressure/retry and stale-link rumble fixes | unchanged stock 3.6.0.5 |
| 2 (`60b7c6c`) | preview 1 + bounded IMU recovery, changed SPI order, busy USB XInput retry | full packet comparison, accurate overflow/repeat handling | unchanged stock 3.6.0.5 |
| 3 (`9deae97`) | preview 2 + independent four-channel V2, stock trigger scaling/start boost, per-profile HCFG source policy | four-channel V2 delivery, latest-state retries, balanced control scheduling, 2250 ms guard | unchanged stock 3.6.0.5 |

Reported factory version numbers remain Main 7.2.2.8, RF 1.0.4.8, USB 0.4.8.5.
The release tag and commit, not the version reported by the controller, identify the
actual custom artifact. Future/unknown fork builds show an explicit unaudited warning.
No claim is made of complete validation in Steam games, on Windows hardware, or with
Bluetooth/Switch. Detailed figures and tests are in the individual release notes and PR.

#### Firmware page workflows

The firmware page has three independent entry points. Automatic selects one
source, release and optional component checkboxes; arbitrary cross-release/source
mixing is refused, unavailable components are displayed explicitly, and the only optional exception is the digest-pinned factory SI mirror described above. The
entire group must classify before it enters the native plan. Digest-verified
future fork assets with valid adjacent sidecars may establish their version
on download. The same bounded transient retry and explicit cancellation apply to the pinned SI service loader download; hash/size/redirect failures remain terminal. A user-initiated "Download and prepare kit" downloads the group,
then reads device versions, prepares SI's verified service loader if needed,
and runs the existing native verify/dry-run on the next stage. "Prepare next
stage" repeats those read-only checks after the user reconnects. A matching verified successful native terminal completion automatically starts a fresh read-only inspect and preparation for the next component on Automatic itself; errors/cancellations stop the sequence. Each new component still needs its own click and confirmation in the visible terminal. Receiver transition explicitly waits for the user to unplug the controller, connect and pair the receiver, then click check. **It never initiates a write.** Existing explicit
confirmation and device re-verification before each component write apply.
Manual installation keeps local drag/drop and the bundled pinned native tool;
legacy mode keeps manual tool/image selection and old journal/terminal actions.
With `VADER5_FIRMWARE_CATALOG=0` the manual and legacy tabs remain enabled.

Offline UI: `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONPATH=qt
python qt/tests/firmware_catalog_ui_smoke.py /tmp/vader-tabs-smoke` exercises all
three tabs, complete synthetic kit, read-only inspect/loader/dry-run sequence,
release details, enabled/disabled catalog mode and RU/EN screenshots. It never
runs a physical command. Both factory kits use the dedicated pinned mirror. Incomplete upstream kits can explicitly select only the verified factory SI option; partial groups require compatible installed components. `qt/tests/catalog_retry_ui_smoke.py` checks bounded retries and cancellation with simulated TLS interruption and no device call.

### Application update notifications

Vader5 Control checks the public stable GitHub Releases endpoint in the
background once at startup (unless disabled in **Settings → App updates**).
The same page allows manual checks and opening the release page. Only the
numeric stable release version is compared with the installed version.
Pre-releases, drafts, network errors and ignored versions do not show a
startup notification. This feature never downloads update packages,
runs executables, writes firmware or reads a controller.

The current version is recorded in `qt/APP-VERSION` and stamped with
`VERSION` by `packaging/bundle.sh` on both supported platforms.

### Game vibration response: full strength at…

On a qualified custom GPA6 firmware the Vibration page can set each of
its four XMUL feedback curves independently. **Strength** controls the
selected output peak; **Full strength at…** controls the input point at
which that peak is reached (100% uses the full game-input range, 50%
reaches the same peak at half input). The latter does not raise an
electrical output ceiling or enable a disabled motor. It can increase
average motor load; compare 75% or 60% first. A trigger's native game
feedback still requires its selected source and appropriate HAPT mode.

The optional threshold slider appears only for compatible monotone
zero-intercept curves, with a minimum 25% input range and room for active
points. Only the selected curve's end X and active interior X values
are adjusted; peak Y, deadzone, flags and every unselected byte remain
unchanged. Interior points are scaled with 8-bit rounding, so two saved
inverse edits of a complex curve need not recreate its exact original
bytes; the pre-write backup includes the exact initial mapping. An
unsaved draft can be reverted exactly. Raising a zero-strength curve
creates a linear response on its final input coordinates. These edits
reuse the existing scoped backup, guarded A4, RAM readback and A7 flush
request. The A7 reply does not certify Flash. Stock/legacy and HCFG/HAPT
formats and modes are unchanged.

Offline checks: `python -m unittest discover -s qt/tests -p
test_feedback_saturation.py`; `QT_QPA_PLATFORM=offscreen
QT_QUICK_BACKEND=software python qt/tests/saturation_ui_smoke.py
/tmp/feedback-ui` exercises real QML sliders and modal cancellation and
confirmation against synthetic transport only. Physical game response
is not inferred from these tests.

### Optional HCFG v1 vibration source (firmware extension)

The existing Vibration page exposes the selector only after reading an exact
8-byte `HCFG` v1 record (A3 kind 12) on qualified custom GPA6 firmware, e.g. [AltMugen `altmugen-0.1.0-lighting.3`](https://github.com/AltMugen/flydigi-vader-5-pro-fw/releases/tag/altmugen-0.1.0-lighting.3). The Main version alone is not a capability check. Stock
7.1/7.2 and older custom firmware retain their existing controls. The source
selection is a separate active-profile draft, with explicit confirmation,
backup and A4 full readback; HCFG firmware acknowledges its own synchronous
storage on A4, so the app does not issue A7 for this record. An error requires
fresh reading, not automatic retry or rollback. The backup can be restored
by deliberately selecting the prior policy after a fresh scoped read.

Source policies:
- Auto: standard XInput mirrors grip vibration at pressed triggers; independent V2 Flydigi HID trigger signals take priority.
- Game only: independent V2 trigger channels only. Standard two-channel game rumble does not drive trigger motors.
- Linked to grip vibration: the corresponding grip signal drives a pressed trigger, without using independent LT/RT data.
- Off: trigger motors suppressed, grip vibration and trigger input retained.

Four-channel test: L grip, R grip, LT, RT, 250 ms nominal (five 50 ms pulses),
three attempts to send all-zero data in finally. It does not change policy,
HAPT or curves, and the protocol has no ACK for measured motor motion. Linked
policy mirrors grips; Off suppresses triggers. Existing two-channel test is
unchanged when HCFG is absent. All four independent Auto-mode channel requests were physically checked on one Linux controller using the corresponding custom firmware, over wired USB and 2.4 GHz. Game only, Linked and Off were physically checked over 2.4 GHz only. These checks used GUI vibration requests, not actual Steam games. This is not a measurement of motor strength or a guarantee for other hardware. Windows validation is limited to Wine with USB disabled.

Offline verification: `python -m unittest discover -s qt/tests -p
test_hcfg_vibration.py` and `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
python qt/tests/hcfg_ui_smoke.py /tmp/hcfg-preview`. No real controller or
firmware writes are performed by these tests.

### Read-only SI backup

The separate SI backup action uses the pinned v0.5.0 with Windows guarded Main recovery (Linux `73922bf`, Windows `6ec0da9`) tool. Inspect a single wired F5 first; legacy Main 7.1.5.4 requires RF 1.0.4.8 and SI 3.5.1.7/3.5.1.8/3.6.0.5. A known custom Main 7.2.2.8 + SI 3.6.0.5 requires separate explicit opt-in; firmware version alone cannot certify the custom binary. Main 7.2.2.8 + SI 3.5.1.8 is incompatible and blocked. Choose/import the hash-verified BR23 service loader, or explicitly prepare it, and choose a new filename under the private application's `si-backups` directory. Two complete reads are compared and published as one 512 KiB file without overwriting; the CLI then verifies the original board returned to normal mode. No erase/program or automatic retries. On Linux sudo may leave the resulting backup root-owned; retain it privately. On Windows use the contextual Restart as administrator action in the SI step or backup page. It opens Windows UAC for the exact bundled local launcher; cancelling leaves the existing app and selections untouched. The new elevated instance waits at most 15 seconds for the old Python PID before taking the application lock. Only local image selections are reclassified; fresh inspect/verify/dry-run and explicit confirmation are still required. An unpackaged development build can be started by right-clicking its trusted launcher. No general privilege bypass or background elevation is used. Two matching complete reads and unchanged normal return were verified on one custom Main 7.2.2.8 / SI 3.6.0.5 / RF 1.0.4.8 physical Windows controller using an elevated process. Same-version restoration of factory SI 3.6.0.5 from a verified palette-only source succeeded on one physical Windows controller, with a full 512 KiB backup, byte-for-byte target and unchanged 290816-byte tail verification and normal return. One stock 3.6.0.5 → 3.5.1.8 Windows downgrade was programmed using 1d13370; its interrupted post-read was recovered through the separate read-only verifier in 3fc721e, confirming the full 512 KiB and normal controller return. The uninterrupted downgrade path with 3fc721e and the reverse SI upgrade, RF and receiver writes remain untested. A prior unelevated attempt entered BR23 but was denied opening its disk interface. The new native preflight refuses before switching modes when unelevated.

The optional palette-only SI restore checkbox is exposed only for the fresh supported Main 7.1.5.4 / SI 3.6.0.5 / RF 1.0.4.8 identity and exact factory SI target. It reuses the factory 3.6.0.5 target as reference or fetches the exact factory reference from the stock mirror. The option is off by default, invalidates the preflight, and is cleared by regrouping or elevation. The native tool validates boot/layout, CRCs, marker and every byte outside the documented color fields. No generic custom SI allowance. Dry-run checks the exact reference and normal device identity only; it cannot prove the physical SI payload is compatible. Physical verification, backup and confirmation remain mandatory.

An explicitly cancelled or recognized pre-write firmware stage can be retried
without selecting its kit again. The retry first reads the original attachment
identity and requires a fresh verify/dry-run and a new explicit write
confirmation. Uncertain post-write results never enable a retry-write path.
