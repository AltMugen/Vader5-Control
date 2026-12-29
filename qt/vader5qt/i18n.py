"""Small RU -> EN translation table used by the Qt Quick UI.

The UI keeps Russian strings as the source language.  Choosing English in
About passes every literal through ``I18n.tr(text, language)``; unknown
strings fall back to the Russian source so the interface never crashes.
"""
try:
    from PySide6.QtCore import QObject, Property, Signal, Slot
except ImportError:  # pragma: no cover - offline tests may only have PyQt6
    from PyQt6.QtCore import (QObject, pyqtProperty as Property,
                              pyqtSignal as Signal, pyqtSlot as Slot)


_RAW = r'''
Экспериментальный AppImage|||Experimental AppImage
Прошивка через AppImage пока не проверялась на устройстве. Для прошивки используйте обычную установленную версию.|||Firmware flashing via AppImage has not yet been tested on hardware. Use the regular installed version for flashing.
Заводская Flydigi (сток)|||Factory Flydigi (stock)
AltMugen — кастом|||AltMugen — custom
savely-krasovsky — кастом|||savely-krasovsky — custom
Заводская Flydigi|||Factory Flydigi
AltMugen · Кастомная прошивка|||AltMugen · Custom firmware
savely-krasovsky · Кастомная прошивка|||savely-krasovsky · Custom firmware
Комплект изменён вручную|||Kit changed manually
Оригинальные образы без изменений. Зеркало AltMugen.|||Unmodified original images. AltMugen mirror.
Неофициальная сборка: исправления, оптимизации и дополнительные функции (подсветка, вибрация и др.). SI — штатная.|||Unofficial build: fixes, optimizations and extra features (lighting, vibration and more). SI is stock.
Неофициальная сборка savely-krasovsky: исправления и оптимизации с поведением, близким к заводскому. SI выбирается отдельно.|||Unofficial savely-krasovsky build: fixes and optimizations, with behavior closer to stock. SI is selected separately.
Источник текущего комплекта не подтверждён каталогом. Проверьте происхождение каждого файла.|||The catalog has not confirmed the current kit's origin. Check where each file came from.
Старые инструменты недоступны в AppImage. Используйте встроенную автоматическую или ручную установку.|||Legacy tools are unavailable in AppImage. Use built-in automatic or manual firmware installation.
Исправление Steam SDL|||Steam SDL fix
Версия патча|||Patch version
Не удалось проверить канал патчей.|||Patch channel check failed.
Исправление снято с распространения. Можно восстановить штатную SDL.|||The fix is retired. You can restore stock SDL.
Доступно обновление патча Steam SDL. Нажмите «Проверить» для загрузки.|||A Steam SDL patch update is available. Click Check to download.
Временное исправление для Steam Input.|||Temporary Steam Input fix.
Закройте Steam для изменений.|||Close Steam to make changes.
Временное исправление до обновления Steam от Valve. Системные файлы не изменяются.|||Temporary fix until Valve updates Steam. System files are not changed.
Обновить фикс|||Update fix
Установить фикс|||Install fix
Вернуть штатную SDL|||Restore stock SDL
Временное исправление до обновления Steam от Valve. SDL заменяется с резервной копией.|||Temporary fix until Valve updates Steam. SDL is replaced with a verified backup.
SDL Steam несовместима с этим исправлением.|||Steam SDL is incompatible with this fix.
Совместимые экспорты SDL; доступен экспериментальный фикс.|||SDL exports are compatible; an experimental fix is available.
Для обновления сначала верните штатную SDL.|||Restore stock SDL before updating the fix.
Не удалось изменить SDL Steam. Ничего не повторяйте вслепую.|||Could not change Steam SDL. Do not retry blindly.
Штатная SDL Steam восстановлена.|||Stock Steam SDL restored.
Неожиданный формат файла Steam SDL.|||Unexpected Steam SDL file format.
Пользовательский ярлык Steam изменён; ничего не перезаписано.|||The custom Steam launcher has changed; nothing was overwritten.
Пользовательский ярлык Steam не поддерживается; ничего не перезаписано.|||The custom Steam launcher is unsupported; nothing was overwritten.
Не найден обычный ярлык запуска Steam.|||No standard Steam launcher was found.
Каталог пользовательских данных Steam не поддерживается.|||The Steam user data directory is unsupported.
Не удалось проверить запуск Steam.|||Could not determine whether Steam is running.
Flatpak Steam не поддерживается этой кнопкой.|||Flatpak Steam is not supported by this button.
Обычная установка Steam не найдена.|||Native Steam installation not found.
Найдено несколько установок Steam; автоматический выбор отключён.|||Multiple Steam installations found; automatic selection disabled.
Пакет исправления Steam SDL недоступен.|||The Steam SDL fix package is unavailable.
Пакет исправления Steam SDL не прошёл проверку.|||The Steam SDL fix package failed verification.
Запись установки Steam SDL повреждена; изменения отключены.|||The Steam SDL installation record is damaged; changes are disabled.
Обычная установка Steam не найдена. Можно восстановить ярлык.|||Native Steam installation not found. The launcher can be restored.
Незавершённая установка. Можно восстановить ярлык.|||Incomplete installation. The launcher can be restored.
Steam обновил SDL. При следующем полном запуске фикс не загрузится.|||Steam updated SDL. The fix will not load on the next fresh launch.
Исправление установлено.|||The fix is installed.
Доступно обновление исправления Steam SDL.|||A Steam SDL fix update is available.
Настроен предыдущий фикс Vader5.|||An earlier Vader5 fix is configured.
Для этой версии доступно временное исправление.|||A temporary fix is available for this version.
Эта версия SDL не проверена; исправление не предлагается.|||This SDL version has not been verified; no fix is offered.
Эта сборка SDL уже совместима; исправление не требуется.|||This SDL build is already compatible; no fix is needed.
Не удалось прочитать данные Steam SDL.|||Could not read Steam SDL information.
Исправление Steam SDL уже изменяется.|||The Steam SDL fix is already being changed.
Резервная копия ярлыка Steam слишком велика.|||The Steam launcher backup is too large.
Сначала полностью закройте Steam.|||Exit Steam completely first.
Исправление Steam SDL не установлено этой программой.|||The Steam SDL fix was not installed by this application.
Состояние Steam изменилось; проверьте его заново.|||Steam state has changed; check it again.
Не удалось изменить ярлык Steam.|||Could not change the Steam launcher.
Фикс Vader5 отключён; его SDL больше не загружается.|||The Vader5 fix is disabled; its SDL will no longer be loaded.
Что нового|||What's new
Непрочитанные новости|||Unread news
Релизы приложения и прошивок|||Application and firmware releases
Новости и изменения из GitHub. Обновления не устанавливаются автоматически.|||News and changes from GitHub. Updates are not installed automatically.
Обновить новости|||Refresh news
Отметить всё прочитанным|||Mark all as read
Новости приложения|||Application news
Новости прошивок|||Firmware news
Проверено|||Checked
Загрузка новостей…|||Loading news…
Последняя информация из кэша|||Last cached information
Новости недоступны|||News unavailable
Пока нет новостей|||No news yet
Обновите новости вручную, если проверка при запуске отключена или нет сохранённых данных.|||Refresh news manually if startup checking is disabled or no cached news is available.
Приложение|||Application
Прошивка AltMugen|||AltMugen firmware
Предварительный релиз|||Pre-release
Читать|||Read
Свернуть|||Collapse
Открыть на GitHub|||Open on GitHub
Текст релиза отсутствует.|||No release notes provided.
Язык оригинала|||Original language
Текст сокращён. Полная запись доступна на GitHub.|||Text shortened. Read the full release on GitHub.
Фоновая проверка релизов приложения, новостей прошивок и канала патчей Steam SDL. Файлы обновления не скачиваются и не устанавливаются автоматически.|||Background check for application releases, firmware news and the Steam SDL patch channel. Update files are not downloaded or installed automatically.

Редактор кривых не поддерживает эту структуру XMUL v8. Не преобразовывайте профиль вручную.|||The curve editor does not support this XMUL v8 layout. Do not convert the profile manually.
Подробности|||Details
Бэкап SI сохранён и проверен. Возврат геймпада не подтверждён. Сохраните журнал и проверьте режим устройства. Не повторяйте операцию автоматически.|||SI backup saved and verified. Controller return is unconfirmed. Keep the log and check the device mode. Do not retry automatically.
Файл уже существует. Выберите другое имя для резервной копии SI. Исходный файл не изменён.|||File already exists. Choose a different SI backup name. The original file is unchanged.
Файл бэкапа SI уже существует или недоступен для проверки. Проверьте права и выберите новое имя. BR23 не включался.|||The SI backup file already exists or could not be checked. Check permissions and choose a new name. BR23 was not entered.
Не удалось создать жёсткую ссылку для бэкапа SI. Проверьте права и используйте файловую систему с поддержкой жёстких ссылок. BR23 не включался.|||Could not create a hard link for the SI backup. Check permissions and use a file system that supports hard links. BR23 was not entered.
Не удалось удалить тестовую ссылку для бэкапа SI. Проверьте права и блокировку файлов в каталоге бэкапов. BR23 не включался.|||Could not remove the test link for the SI backup. Check permissions and file locks in the backup directory. BR23 was not entered.
Состояние SI после начала записи неизвестно. Не отключайте питание или USB, не перезапускайте устройство и не повторяйте прошивку. Сохраните бэкап и журнал.|||SI state is unknown after writing started. Keep power and USB connected. Do not restart the device or repeat the update. Keep the backup and log.
Для чтения SI попробуйте другой USB-порт на отдельном USB-контроллере. Режим BR23 не включался.|||For SI backup, try another port on a separate USB host controller. BR23 mode was not entered.
В upstream v0.2.0 от savely-krasovsky проверены Main, RF и приёмник. Версия Main 7.2.2.8 совпадает у разных сборок и не определяет установленный образ. SI в комплект не входит.|||Main, RF and receiver images were checked for savely-krasovsky v0.2.0. Several builds report Main 7.2.2.8, so the version cannot identify the installed image. SI is separate.
Геймпад F5 не найден. Проверьте подключение и повторите считывание версий.|||F5 controller not found. Check the connection and read the versions again.
Не удалось подтвердить единственное USB-устройство F5. Оставьте только кабель или приёмник и повторите проверку.|||Could not confirm a single F5 USB device. Connect only the cable or the receiver and check again.
Встроенный инструмент недоступен. Проверьте подключение и повторите подготовку здесь.|||The bundled tool is unavailable. Check the connection and prepare again here.
Все выбранные компоненты проверены. Дополнительная запись не требуется.|||All selected components are verified. No additional write is required.
Все выбранные компоненты проверены|||All selected components verified
Геймпад готов. Отключите кабель, подключите только USB-приёмник, включите и спарьте геймпад, затем нажмите кнопку проверки.|||The controller is ready. Unplug its cable, connect only the USB receiver, turn on and pair the controller, then click Check.
Проверьте план ниже. Если комплект неполный, очистите его и выберите нужные файлы здесь.|||Review the plan below. If the kit is incomplete, clear it and choose the necessary files here.
Запись не подтверждена. Автоматическое продолжение остановлено; проверьте журнал и состояние устройства.|||The write is not verified. Automatic continuation stopped; check the log and device state.
Компонент завершён. Повторно считываем версии…|||Component completed. Reading versions again…
Комплект подготовлен|||Kit prepared
Файлы готовы к проверке.|||Files are ready for inspection.
Выбрать другой комплект|||Choose a different kit
Приёмник подключён — проверить|||Receiver connected — check
Подтвердите следующий компонент ниже|||Confirm the next component below
Ход установки|||Installation progress
Следующий компонент проверен. Нажмите кнопку записи и отдельно подтвердите действие в терминале.|||The next component is verified. Click Flash and confirm it separately in the terminal.
Загрузка служебного компонента SI отменена.|||SI service loader download cancelled.
Добавить штатную SI 3.6.0.5 из проверенного зеркала AltMugen (не кастомная SI)|||Include stock SI 3.6.0.5 from the verified AltMugen mirror (not custom SI)
Для перехода с SI 3.5.1.7/3.5.1.8 нужен совместимый образ. При выборе пункта выше будет скачана только штатная SI 3.6.0.5 из отдельного зеркала заводских прошивок AltMugen (355104 байта, закреплённый SHA-256). Остальные компоненты остаются из выбранного комплекта.|||Upgrading from SI 3.5.1.7/3.5.1.8 requires a compatible image. Selecting this option downloads only stock SI 3.6.0.5 from AltMugen’s dedicated factory firmware mirror (355104 bytes, pinned SHA-256). All other components remain from the selected kit.
штатная SI из закреплённого зеркала|||stock SI from pinned mirror
Factory SI mirror is not available for this kit|||Factory SI mirror is not available for this kit
Отменить загрузку|||Cancel download
Отмена сетевой операции…|||Cancelling network operation…
Временный сбой сети. Повтор запроса|||Temporary network interruption. Retrying request
Загрузка отменена. Комплект не добавлен в план.|||Download cancelled. No kit was added to the plan.
Резервная копия SI|||SI backup
Вернуться к установке|||Back to installation
Чтение SI без записи прошивки. Не отключайте USB и питание.|||Reading SI without writing firmware. Keep USB and power connected.
Выбрать служебный компонент SI|||Choose SI service loader
Скачать или проверить загрузчик|||Download or verify loader
Подтвердить только чтение SI|||Confirm read-only SI backup
Геймпад временно перейдёт в BR23. Будут считаны две полные копии SI, без стирания и записи. После успешной сверки прошивальщик проверит возвращение исходного устройства. Не отключайте USB и питание.|||The controller temporarily enters BR23. Two complete SI reads are compared without erasing or programming. After verification, the tool checks that the original controller returned. Keep USB and power connected.
Только чтение · 512 КиБ · не прошивка. Поддерживается проводной F5 с RF 1.0.4.8, Main 7.1.5.4 и SI 3.5.1.7/3.5.1.8/3.6.0.5. Кастомный Main 7.2.2.8 + SI 3.6.0.5 — экспериментальный режим. На одном таком геймпаде под Windows подтверждены два полных чтения и возврат в обычный режим; восстановление штатной SI 3.6.0.5 из совместимой палитровой модификации проверено на одном Windows-контроллере; откат 3.6.0.5 → 3.5.1.8 подтверждён отдельной сверкой; обратный переход пока не проверен.|||Read only · 512 KiB · not flashing. Supports wired F5, RF 1.0.4.8, Main 7.1.5.4 and SI 3.5.1.7/3.5.1.8/3.6.0.5. Custom Main 7.2.2.8 + SI 3.6.0.5 is experimental. Two complete reads and normal return were verified on one such Windows controller; Same-version restoration of factory SI 3.6.0.5 from a compatible palette modification was verified on one Windows controller; Downgrade 3.6.0.5 → 3.5.1.8 was verified using a separate read-only check; the reverse transition remains untested.
Отключите приёмник, закройте Steam и игры. На Linux требуется sudo и изолированная USB-шина. Для SI на Windows требуется запуск от администратора.|||Unplug the receiver and close Steam and games. Linux requires sudo and an isolated USB bus. Windows SI requires administrator privileges.
Не прошла повторная сверка SI после подтверждения. Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.|||SI recheck after confirmation failed. Programming did not begin; BR23 may still be active. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.
Запись SI завершилась, но итоговая сверка не подтверждена. Не отключайте питание или USB, не перезапускайте и не повторяйте прошивку. Сохраните бэкап и журнал; нужна отдельная проверка чтением.|||SI programming finished, but final verification is unconfirmed. Keep power and USB connected; do not reset or retry flashing. Keep the backup and log; separate read-only verification is required.
Не удалось открыть SI. Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.|||Could not open SI. Programming did not begin; BR23 may still be active. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.
Не удалось подготовить загрузчик SI. Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.|||Could not prepare the SI loader. Programming did not begin; BR23 may still be active. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.
Не удалось подтвердить чтение SI. Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.|||Could not verify the SI read. Programming did not begin; BR23 may still be active. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.
Исходная SI не распознана. Запись не началась; бэкап сохранён. Геймпад вернулся в обычный режим. Считайте версии и заново выберите совместимый Main; не повторяйте SI вслепую.|||The source SI image was not recognized. No programming began; backup saved. The controller returned to normal mode. Read versions and select a compatible Main again; do not retry SI blindly.
Запись SI не началась; бэкап не подтверждён. Геймпад вернулся в обычный режим. Считайте версии и проверьте журнал.|||SI programming did not begin; backup unconfirmed. The controller returned to normal mode. Read versions and check the log.
Запись SI отменена до её начала; бэкап сохранён. Геймпад вернулся в обычный режим. Считайте версии заново.|||SI programming was cancelled before it began; backup saved. The controller returned to normal mode. Read versions again.
Запись SI не началась; бэкап сохранён. Возврат геймпада не подтверждён. После завершения терминала проверьте режим устройства; если остался BR23, выполните ручное восстановление. Не повторяйте запись.|||SI programming did not begin; backup saved. Controller return is unconfirmed. Once the terminal closes, check the device mode; if still in BR23, recover it manually. Do not retry flashing.
Запись SI не началась; бэкап и возврат геймпада не подтверждены. После завершения терминала проверьте режим устройства; если остался BR23, выполните ручное восстановление. Не повторяйте запись.|||SI programming did not begin; backup and controller return are unconfirmed. Once the terminal closes, check the device mode; if still in BR23, recover it manually. Do not retry flashing.
Разрешить восстановление SI, если изменена только палитра подсветки|||Allow SI restoration if only the lighting palette was modified
Только заводской эталон SI 3.6.0.5 и известные изменения цветов. Другие модификации заблокированы.|||Only the factory SI 3.6.0.5 reference and known color changes are accepted. Other modifications are blocked.
Заводской эталон SI 3.6.0.5 проверен.|||Factory SI 3.6.0.5 reference verified.
Загрузка заводского эталона SI 3.6.0.5…|||Downloading the factory SI 3.6.0.5 reference…
Загрузка заводского эталона SI отменена.|||Factory SI reference download cancelled.
Вы разрешили только проверяемые изменения палитры SI. Заводской эталон проверен; остальные байты должны совпасть. При несоответствии запись будет заблокирована.|||Only verifiable SI palette changes are authorized. The factory reference is verified; all other bytes must match. Any mismatch blocks programming.
SI уже соответствует заводскому образу. Запись не требовалась; считайте версии снова.|||SI already matches the factory image. No programming was required; read versions again.
Для SI нужны права администратора.|||SI requires administrator privileges.
Перезапустить от имени администратора|||Restart as administrator
Откройте Vader5-Control.exe от имени администратора в папке программы.|||Open Vader5-Control.exe as administrator from the application folder.
SI требует прав администратора. Устройство не переключено в BR23.|||SI requires administrator privileges. The controller has not entered BR23.
Перезапуск отменён. Устройство и выбранные файлы не изменены.|||Restart cancelled. Device and selected files are unchanged.
Отключите приёмник, закройте Steam и игры. На Linux требуется sudo и изолированная USB-шина.|||Unplug the receiver and close Steam and games. Linux requires sudo and an isolated USB bus.
В проверенном upstream v0.1.0 нет расширенной подсветки AltMugen, отдельных режимов триггерной вибрации HCFG и исправлений очереди остановки вибрации из preview 3. Эти изменения пока не входят в данный релиз savely-krasovsky.|||The reviewed upstream v0.1.0 lacks AltMugen's advanced lighting, HCFG trigger rumble modes and preview 3 rumble stop-queue fixes. These changes are not included in this savely-krasovsky release.
Набор функций и исправлений upstream может отличаться от форка AltMugen; для этого релиза сравнение не проверено.|||Upstream features and fixes may differ from the AltMugen fork; this release has not been compared.
Закройте приложение, запустите Vader5-Control.exe через «Запуск от имени администратора» и подтвердите UAC. Отмена UAC не запускает операцию. Затем заново считайте устройство.|||Close the app, right-click Vader5-Control.exe, choose Run as administrator, and accept UAC. Cancelling UAC does not start the operation. Then inspect the controller again.
Сначала считайте устройство.|||Inspect the device first.
Несовместимое сочетание версий. Чтение заблокировано.|||Incompatible firmware combination. Read blocked.
Нужен проверенный BR23 loader.|||Verified BR23 loader required.
Новое имя резервной копии|||New backup filename
Подтверждаю известный кастомный Main 7.2.2.8 (экспериментально)|||I confirm the known custom Main 7.2.2.8 (experimental)
Создать резервную копию SI|||Create SI backup
Служебный компонент SI проверен.|||SI service loader verified.
SI требует прав администратора Windows. Устройство НЕ переключено в BR23. Закройте приложение, запустите Vader5-Control.exe через «Запуск от имени администратора», подтвердите UAC и повторно выполните inspect. Если отмените UAC, операция не начнётся.|||SI requires administrator privileges on Windows. The controller has NOT entered BR23. Close the app, right-click Vader5-Control.exe, choose Run as administrator, accept UAC, and inspect again. Cancelling UAC does not start the operation.
Укажите новое имя файла .bin (латинские буквы, цифры, дефис).|||Enter a new .bin filename using Latin letters, digits and hyphens.
Резервная копия уже существует или путь небезопасен.|||Backup already exists or path is unsafe.
Каталог резервных копий должен быть приватным (0700).|||Backup directory must be private (0700).
Для SI необходим sudo и видимый терминал.|||SI requires sudo and a visible terminal.
Чтение SI в видимом терминале. Прошивка не записывается. Не отключайте USB и питание.|||Reading SI in a visible terminal. No firmware write. Keep USB and power connected.
Резервная копия SI сохранена и проверена; обычный режим восстановлен. Прошивка не записывалась.|||SI backup saved and verified; normal mode restored. No firmware was written.
Чтение SI не подтверждено полностью. Прошивка не записывалась; режим устройства может быть неизвестен. Сохраните журнал, выполните inspect. Не повторяйте автоматически.|||SI read was not fully verified. No firmware was written; device mode may be unknown. Save the log and inspect. Do not retry automatically.
Загрузка прошивок|||Firmware downloads
Автоматическая|||Automatic
Ручная установка|||Manual installation
Старый режим|||Legacy mode
Выберите способ обновления. Перед каждой записью нужно отдельное подтверждение; не отключайте USB и питание.|||Choose an update method. Each write requires separate confirmation; keep USB and power connected.
1. Выберите комплект|||1. Choose a kit
Скачайте совместимые образы одного источника и версии. Программа проверит SHA-256, подготовит план и выполнит проверку без записи.|||Download compatible images from one source and release. The app checks SHA-256, prepares the plan and verifies without writing.
Выберите версию|||Choose a version
После проверки|||After validation
Заводская|||Factory
Неполный комплект:|||Incomplete kit:
Недоступные компоненты не будут скачаны из другого источника. Если установленные версии несовместимы, запись будет заблокирована.|||Missing components will not be downloaded from another source. If installed versions are incompatible, writing remains blocked.
Описание релиза|||Release notes
2. Подготовьте устройство|||2. Prepare the device
Подключите геймпад кабелем и отключите приёмник. Для обновления только приёмника оставьте приёмник и включите спаренный геймпад. Закройте Steam и игры.|||Connect the controller by cable and unplug the receiver. For receiver-only updates, connect the receiver and turn on the paired controller. Close Steam and games.
Загрузка комплекта…|||Downloading kit…
Скачать и подготовить комплект|||Download and prepare kit
Подготовить следующий этап|||Prepare next stage
Повторить шаг|||Retry step
USB-шина занята другими устройствами. Запись SI не началась, режим загрузчика не включался. Попробуйте другой USB-порт или отдельный контроллер, затем нажмите «Повторить шаг».|||The USB bus is shared with other devices. SI programming did not begin and bootloader mode was not entered. Try another USB port or a separate controller, then select Retry step.
Считать версии без записи|||Read versions without writing
Устройство изменилось после отменённого шага. Проверьте подключение и версии, затем повторите проверку.|||Controller changed after the cancelled stage. Check the connection and versions, then retry the check.
Подготовленный комплект|||Prepared kit
В плане уже есть файлы. Очистите его перед загрузкой нового комплекта.|||The plan already contains files. Clear it before downloading another kit.
3. Подтвердите запись компонента ниже|||3. Confirm each component write below
Встроенный инструмент недоступен. Проверьте подключение и перейдите в ручную установку при необходимости.|||The bundled tool is unavailable. Check the connection and use manual installation if necessary.
Считывание версий устройства…|||Reading device versions…
Автоподготовка остановлена: проверьте сообщение ниже.|||Automatic preparation stopped: review the message below.
Не удалось подтвердить версии устройства. Проверьте подключение и повторите подготовку.|||Device versions could not be confirmed. Check the connection and prepare again.
Подготовка служебного компонента SI…|||Preparing SI service component…
Проверка следующего компонента без записи…|||Checking the next component without writing…
Проверьте план ниже. При необходимости добавьте недостающий файл в ручной установке или переподключите устройство.|||Review the plan below. If needed, add the missing file in manual installation or reconnect the device.
Проверки пройдены. Запись запускается только отдельным подтверждением ниже.|||Checks passed. Writing is started only via separate confirmation below.
Комплект скачан. Очистите предыдущий план и повторите подготовку.|||Kit downloaded. Clear the previous plan and repeat preparation.
Экспериментальный форк, не основной релиз. Неудачная запись может вывести устройство из строя. Прошивка на ваш риск.|||Experimental fork, not an upstream release. A failed write can brick the device. Flash at your own risk.
Выбранный SI 3.6.0.5 — неизменённый заводской образ, не кастом. SI research (PR #5) опубликован только как исходный код, не как готовая прошивка.|||Selected SI 3.6.0.5 is unchanged factory firmware, not custom. SI research (PR #5) was published as source code only, not a flashable release.
Проверенные отличия выбранного релиза от upstream master на 25.12.2026 (504e6c5). PR #3 тогда ещё не был влит. Версии компонентов не менялись.|||Audited differences from upstream master as of December 25, 2026 (504e6c5). PR #3 had not yet been merged. Reported component versions are unchanged.
Коммит релиза:|||Release commit:
Для выбранного образа подробный перечень отличий не проверен. Не переносите возможности из другой версии или ветки; прочитайте описание этого релиза.|||Detailed changes for this image have not been audited. Do not assume features from other builds or branches; read this release's notes.
Подробнее: отличия Main, RF, приёмника и SI|||Details: Main, RF, receiver and SI differences
Main · Preview 1+: для проприетарного канала Flydigi применён принцип надёжной повторной отправки stop из штатного Xbox-канала: при занятой очереди повтор не расходуется и ждёт готовности UART, чтобы не потерять остановку вибрации; раздельная grip-linked вибрация LT/RT; исправление осей EF; автономные анимации, 10 RGB-каналов, реакции на кнопки, триггеры, наклон и заряд; два проверяемых банка настроек; меньше работы в RGB и быстрые подтверждаемые SPI-передачи; кэш заголовков профилей. Штатные режимы подсветки сохранены.|||Main · Preview 1+: applies the stock Xbox channel’s reliable stop-retry principle to the proprietary Flydigi channel: a pending stop retry is not consumed while the queue is busy, but waits until UART is ready to avoid losing the rumble stop; separate grip-linked LT/RT rumble; EF gyro axis correction; autonomous animations, 10 RGB channels, button, trigger, tilt and battery effects; two validated settings banks; faster RGB rendering and acknowledged SPI transfers; profile header cache. Stock lighting modes remain available.
RF / USB · Preview 1+: сохраняет команды остановки вибрации при заполнении очередей, исключает устаревшие эффекты после смены связи, повторяет остановки при занятом UART.|||RF / USB · Preview 1+: preserves rumble stop commands under queue pressure; clears stale effects after link changes; retries stops when UART is busy.
Main · Preview 2+: ограниченное восстановление IMU при выбросах, изменение порядка чтения SPI без дополнительной задержки, повтор XInput-отчёта при занятом USB.|||Main · Preview 2+: bounded IMU outlier recovery, changed SPI sampling order without an added delay, retry busy USB XInput reports.
RF / USB · Preview 2+: полное сравнение пакетов, корректное сообщение переполнения и учёт повторов только после успешной постановки в очередь.|||RF / USB · Preview 2+: full packet comparisons, accurate queue backpressure, repeats consumed only after successful enqueue.
Main · Preview 3: восстановлены четыре независимых канала V2 (0x12) с исходным масштабированием и 30 мс стартовым усилением триггеров; отдельный HCFG на профиль: Auto / Game only / Grip-linked / Off. Обычная XInput/BA и штатные настройки остаются.|||Main · Preview 3: restores four independent V2 (0x12) motor channels with factory scaling and 30 ms trigger startup boost; per-profile HCFG: Auto / Game only / Grip-linked / Off. Standard XInput/BA and stock settings remain available.
RF / USB · Preview 3: передаёт все четыре канала V2, повторяет только актуальное состояние, чередует вибрацию с управляющими пакетами. Неудерживаемый бесконечно эффект: защитный таймер 2250 мс.|||RF / USB · Preview 3: carries all four V2 channels, retries only the latest state, alternates rumble with control packets. A 2250 ms watchdog prevents indefinitely held effects.
SI · Во всех трёх preview: заводская 3.6.0.5 без изменений; исследовательские исходники SI не являются релизом для прошивки.|||SI · All three previews: unchanged factory 3.6.0.5; the SI research sources are not a flashable release.
Ограничения: тесты на одном физическом геймпаде под Linux; Windows-прошивка, длительные нагрузки, Steam в реальной игре, Bluetooth и Switch не проверены полностью. Для независимой V2-вибрации используйте согласованный комплект Preview 3.|||Limits: tested on one physical controller on Linux; Windows flashing, prolonged load, Steam in real games, Bluetooth and Switch have not been fully validated. Use the matched Preview 3 set for independent V2 rumble.
Открыть описание выбранного релиза|||Open selected release notes
Загрузки не прошивают устройство. Перед записью обязательны обычные проверки совместимости и отдельное подтверждение.|||Downloads never flash the device. Standard compatibility checks and separate confirmation remain required.
Заводские Flydigi (зеркало)|||Factory Flydigi (mirror)
Откат 7.1.5.4: сначала Main, затем штатная SI 3.5.1.8. RF и USB-приёмник остаются без изменений; это не полный заводской откат. Исторические RF и приёмник доступны в зеркале только для справки, их автоматический откат не поддерживается.|||7.1.5.4 rollback: first Main, then factory SI 3.5.1.8. RF and USB receiver remain unchanged; this is not a full factory rollback. Historical RF and receiver firmware are available in the mirror for reference only; automatic downgrade is unsupported.
Только для справки; запись недоступна|||Reference only; flashing unavailable
Выбран откат Main и SI. RF и USB-приёмник остаются без изменений.|||Main and SI rollback selected. RF and USB receiver remain unchanged.
Заводские образы без изменений. Загрузка из зеркала AltMugen, SHA-256 закреплён для каждого файла.|||Unmodified factory images. Downloaded from AltMugen’s mirror with a pinned SHA-256 for each file.
Официальные Flydigi|||Official Flydigi
Проект savely-krasovsky|||savely-krasovsky upstream project
Форк AltMugen|||AltMugen fork
Обновить список|||Refresh releases
Проверенные прямые ссылки: комплект Main 7.2.2.8, RF 1.0.4.8, USB 0.4.8.5. Официальный прямой SI и старые версии недоступны; используйте локальные файлы. SI 3.6.0.5 имеется в релизе форка.|||Verified direct links: Main 7.2.2.8, RF 1.0.4.8, USB 0.4.8.5. No direct official SI or older versions; use local files. SI 3.6.0.5 is available in the fork release.
Версии компонентов определяются по проверенному образу. Релизы могут быть экспериментальными. Без поддерживаемых метаданных файл доступен только для ручной проверки.|||Component versions are determined from a verified image. Releases may be experimental. Without supported metadata a file is available for manual review only.
Для Main 7.2.2.8 нужны совместимые SI 3.6.0.5 и RF 1.0.4.8; приёмник обновляется отдельно. Перед записью проверьте версии и сохраните резервную копию.|||Main 7.2.2.8 requires compatible SI 3.6.0.5 and RF 1.0.4.8; update the receiver separately. Check versions and back up before writing.
Выберите компонент|||Select a component
Предварительный релиз|||Pre-release
SHA-256 указан источником|||SHA-256 supplied by source
Нет доверенного SHA-256|||No trusted SHA-256
Скачать выбранный файл|||Download selected file
Ошибка загрузки или списка:|||Catalog or download error:
SHA-256 и классификация подтверждены. Требуется обычная проверка устройства.|||SHA-256 and classification verified. Standard device checks remain required.
SHA-256 подтверждён, но совместимость не установлена. Нельзя добавить в план записи.|||SHA-256 verified, but compatibility is unknown. Cannot add to flashing plan.
Непроверенный файл. Нельзя добавить в план записи.|||Unverified file. Cannot add to flashing plan.
Добавить проверенный файл в план|||Add verified file to plan
Доступно на совместимой кастомной прошивке с HCFG v1. На штатной прошивке настройка скрыта.|||Available on compatible custom firmware with HCFG v1. Hidden on stock firmware.
Сохраните или отмените изменение источника перед тестом.|||Save or discard changes to the trigger vibration source before testing.
Активный источник: связь с рукоятками. Ползунки LT/RT не управляют триггерными моторами независимо.|||Active source: linked to grips. The LT/RT sliders do not drive the trigger motors independently.
Активный источник: выключен. Триггерные моторы не сработают; вибрацию рукояток можно тестировать.|||Active source: off. Trigger motors will not run, but you can still test grip vibration.
Авто|||Auto
Сохранить источник триггерной вибрации?|||Save trigger vibration source?
Изменится только источник триггерной вибрации активного профиля. Будут сделаны резервная копия и проверка обратным чтением. Не переключайте профиль до завершения. При ошибке перечитайте настройки, не повторяйте запись вслепую.|||Only the active profile’s trigger vibration source will change. A backup will be made and the setting will be read back for verification. Do not switch profiles until the operation completes. If it fails, read the settings again rather than retrying blindly.
Источник триггерной вибрации|||Trigger vibration source
Только из игры|||Game only
Связана с рукоятками|||Linked to grip vibration
Выключена|||Off
При обычном XInput триггерные моторы повторяют вибрацию рукояток при нажатии; при четырёхканальном сигнале Flydigi HID получают независимую вибрацию.|||With standard XInput rumble, trigger motors follow grip vibration while the triggers are pressed. With four-channel Flydigi HID rumble, they receive independent trigger signals.
Триггерные моторы реагируют только на отдельные каналы вибрации игры. При обычном XInput они не срабатывают.|||Trigger motors respond only to dedicated trigger vibration channels. They remain silent with standard XInput rumble.
Триггерные моторы повторяют вибрацию соответствующих рукояток при нажатии, игнорируя отдельные сигналы для триггеров.|||When pressed, the trigger motors follow the corresponding grip motors, ignoring dedicated trigger vibration signals.
Триггерные моторы выключены. Вибрация рукояток и работа самих триггеров сохраняются.|||Trigger motors are off. Grip vibration and trigger input continue to work.
Сначала примените или отмените несохранённые изменения силы вибрации.|||Apply or discard unsaved vibration strength changes first.
Отменить изменение|||Discard change
Сохранить источник|||Save source
Короткий тест четырёх каналов|||Short four-channel test
Запрос вибрации длительностью 250 мс. Отклик моторов зависит от выбранного источника, HAPT и кривых. Тест не измеряет движение моторов; после него отправляется нулевой сигнал.|||A 250 ms vibration request. Motor response depends on the selected source, HAPT settings and curves. This test does not measure motor movement; an all-zero stop signal is sent afterwards.
Левый триггер|||Left trigger
Правый триггер|||Right trigger
Тест четырёх каналов|||Four-channel test
Источник вибрации сохранён прошивкой; активный профиль проверен. Flash отдельно не проверена.|||Firmware acknowledged saving the vibration source, and the active profile matched on readback. Flash memory was not independently verified.
Запись источника вибрации с резервной копией…|||Saving vibration source and creating a backup…
Команда четырёх каналов отправлена, нулевой сигнал отправлен; фактическое движение не проверено.|||Four-channel request and stop signal sent. Physical motor movement was not measured.
Короткий тест четырёх каналов…|||Running a short four-channel test…
Linux не видит все HID-интерфейсы геймпада. Если терминал завершён, переподключите USB, затем считайте версии. Не прошивайте при неполном подключении.|||Linux cannot see all controller HID interfaces. Once the terminal has exited, reconnect USB and read versions. Do not flash with incomplete connectivity.
Результат записи не подтверждён. Не отключайте питание или USB, сохраните вывод терминала и не повторяйте запись вслепую.|||Writing result is unconfirmed. Keep power and USB connected, save terminal output, and do not retry blindly.

Выполняется операция|||Operation in progress
сек|||s
Подготовка и проверка|||Preparing and checking
Проводится проверка устройства; открытие терминала может занять время.|||The controller is being checked; opening the terminal may take a moment.
SI: переход в загрузчик, чтение памяти и резервная копия до подтверждения. Не отключайте USB и питание.|||SI: enter loader, read memory and back up before confirmation. Keep USB and power connected.
Операция запущена в видимом терминале. Подтвердите её там. Не отключайте USB и питание.|||The operation was launched in the visible terminal. Confirm there. Keep USB and power connected.
Если терминал пропал, не продолжайте запись: после подтверждённого перезапуска ПК можно снять блокировку и заново считать версии устройства.|||If the terminal disappears, do not continue writing. After a confirmed PC restart, clear the lock and read device versions.

Выберите целевой образ SI (3.5.1.8 или 3.6.0.5). Текущая версия проверяется, резервная копия создаётся автоматически.|||Select the target SI image (3.5.1.8 or 3.6.0.5). The installed version is checked and a backup is created automatically.
SI · целевая прошивка|||SI · target firmware

Выберите только новую прошивку SI. Текущая версия проверяется, резервная копия создаётся автоматически. Если SI уже совместима, обновление не требуется.|||Select only the new SI firmware. The installed version is checked and a backup is created automatically. No update is needed if SI is already compatible.
SI · новая прошивка|||SI · new firmware
Подготовка SI|||SI setup
Подготовить SI|||Prepare SI
Подготовка…|||Preparing…
Выбрать локальный файл…|||Choose local file…
Выбрать локальный служебный компонент SI|||Choose local SI service component
Для чтения резервной копии нужен служебный компонент. Его можно один раз загрузить с GitHub; программа проверит SHA-256 и сохранит локально.|||A service component is needed to read the backup. Download it once from GitHub; the app checks SHA-256 and caches it locally.
SI будет считана и сверена с эталоном; полная резервная копия проверяется перед записью. Подтверждения и возможные права администратора — только в терминале.|||SI is read and compared with the reference; the full backup is verified before writing. Confirmations and administrator access stay in the terminal.
Select target SI 3.6.0.5|||Select the SI 3.6.0.5 image
Prepare the verified SI service loader|||Prepare the verified SI service component

Используйте актуальный совместимый инструмент обновления. Перед записью считайте версии, проверьте образ и план без записи.|||Use a current compatible update tool. Before writing, read the versions and check the image and plan without writing.
Образ должен соответствовать чипу: F5-Main.bin → Main, F5-RF.bin → RF, F5-Dongle.bin → приёмник. Telink-чипы не проверяют образ во время записи, поэтому обязательны проверка образа и плана без записи.|||The image must match its chip: F5-Main.bin → Main, F5-RF.bin → RF, F5-Dongle.bin → receiver. Telink chips do not check images during writing; the image and plan checks without writing are mandatory.
Будет открыт терминал только для выбранного компонента. Перед записью инструмент повторно проверит устройство и запросит подтверждение. Приложение не вводит пароль или подтверждение и не пишет в фоне.|||A terminal will open only for this component. Before writing, the tool checks the device again and asks for confirmation. The app never enters passwords or confirmations or writes in the background.
Сначала успешно проверьте образ для выбранной цели.|||First successfully check the image for the selected target.
Сначала успешно проверьте план без записи для выбранного инструмента, образа и цели.|||First successfully check the plan without writing for the selected tool, image and target.
Считывание версий завершено.|||Version reading completed.
Образ прошёл проверку без связи с устройством. Теперь проверьте план без записи.|||The image passed its offline check. Now check the plan without writing.
План проверен без записи. Реальная запись возможна только через видимый терминал с отдельным подтверждением.|||The plan passed its check without writing. Actual writing requires separate confirmation in a visible terminal.
План проверен без записи. Реальная запись возможна только через видимый терминал с отдельным подтверждением. Также сначала успешно проверьте образ.|||The plan passed its check without writing. Actual writing requires separate confirmation in a visible terminal. Also successfully check the image first.
Текущие версии|||Current versions
Если образ приёмника добавлен после завершения обновления геймпада, уберите с главной страницы уже прошитые файлы геймпада. Перед продолжением считайте версии снова.|||If you added the receiver image after the controller update completed, remove the already written controller files from the main page. Read versions again before continuing.
Main · основная прошивка|||Main · main firmware
RF · радиомодуль|||RF · radio module
SI · вспомогательный контроллер|||SI · auxiliary controller
Беспроводная связь геймпада|||Wireless communication
Версия из metadata заявлена автором, не удостоверена CLI. Перед обновлением обязательна проверка без записи. Поддерживаемые цели и версии: Main 7.2.2.8, RF 1.0.4.8, приёмник 0.4.8.5.|||The metadata version is declared by its author, not authenticated by the update tool. Checks without writing are required. Supported targets/versions: Main 7.2.2.8, RF 1.0.4.8, receiver 0.4.8.5.
Выберите или перетащите файлы в соответствующий раздел. Программа определяет компоненты по содержимому, а не имени файла.|||Choose or drop files into the corresponding section. Components are identified by their contents, not by filename.
Выбрать файл…|||Choose file…
Главный процессор геймпада|||Main controller processor
Для обновления SI нужны исходная прошивка, новый образ и загрузчик. Если SI уже совместима, обновление не требуется.|||Updating SI requires the original firmware, new image and loader. If SI is already compatible, no update is needed.
Для продолжения откройте окно обновления USB-приёмника.|||Open the USB receiver update window to continue.
Закрыть|||Close
Здесь появится результат проверок.|||Check results will appear here.
Инструмент обновления недоступен. Восстановите встроенный инструмент.|||The update tool is unavailable. Restore the bundled tool.
На этой платформе запись не подтверждена. Используйте ручной режим только при подтверждённой совместимости.|||Writing is unconfirmed on this platform. Only use manual mode with verified compatibility.
Не отключайте USB и питание. Закройте Steam, Space Station и другие программы управления. После окончания нужно снова считать версии; следующий компонент не запускается автоматически.|||Keep USB and power connected. Close Steam, Space Station and other controller apps. Read versions again afterwards; the next component never starts automatically.
Нужно считать версии|||Read versions first
Обновление USB-приёмника|||USB receiver update
Обновление USB-приёмника…|||Update USB receiver…
Обновление прошивки|||Firmware update
Ожидает проверки|||Awaiting checks
Ожидается завершение внешней команды. Не отключайте устройство. Если терминал пропал, не продолжайте запись: после подтверждённого перезапуска ПК можно снять блокировку и заново считать версии устройства.|||Waiting for the external command. Do not disconnect the device. If the terminal disappears, do not continue writing: after a confirmed PC restart, you may clear the lock and read device versions again.
Очистить все|||Clear all
Переход на 7.2: совместимые RF и SI до Main. Приёмник — отдельно. Каждый запуск подтверждается вручную, после записи нужно снова считать версии.|||For 7.2, compatible RF and SI must precede Main. The receiver is separate. Confirm each update manually and read versions again after writing.
Подключите геймпад кабелем, проверьте его и выберите нужные образы. Выбор файлов не запускает запись.|||Connect the controller by cable, check it and select the required images. Selecting files does not start writing.
Проверить без записи|||Check without writing
Проверить образ|||Check image
Проверка без записи пройдена|||Check without writing passed
Проверка…|||Checking…
Проверка и запись|||Checks and update
Реальная запись запускается только этой отдельной командой после успешной проверки образа и плана без записи для текущих бинарника, образа и цели. Откроется видимый интерактивный терминал; CLI сам запросит родное подтверждение вводом точной фразы. Приложение не перехватывает подтверждение, не передаёт stdin и не пишет в фоне. Для Linux main используется sudo в терминале.|||Real writing can only start through this separate action after both the image and the plan checks pass for the selected binary, image and target. The interactive terminal asks you to type the exact confirmation phrase. The app does not intercept confirmation, pass stdin or write in the background. Linux Main uses sudo in the terminal.
Сейчас считан геймпад, а не приёмник. Переподключите устройства и считайте версии снова.|||The controller has been read, not the receiver. Reconnect as instructed and read versions again.
Сначала завершите обновление геймпада. Затем отсоедините кабель, оставьте подключённым только USB-приёмник, включите геймпад в режиме 2.4 ГГц и убедитесь, что он спарен. Обновление выполняется отдельно.|||Finish updating the controller first. Then unplug the cable, leave only the USB receiver connected, turn on the controller in 2.4 GHz mode and ensure it is paired. The receiver is updated separately.
Сначала проверьте образ, затем план без записи; после смены файла или цели проверки сбрасываются.|||Check the image, then check the plan without writing. Changing the file or target resets the checks.
Спасибо|||Thanks to
Считайте версии и добавьте нужные образы. Проверки не изменяют устройство.|||Read the versions and add the required images. Checks do not modify the device.
Считать версии|||Read versions
Считывание версий показывает подключённое устройство, проверка образа выполняется без связи с геймпадом, а проверка плана показывает готовность к обновлению без записи. Все действия запускаются вручную, без автоматического повтора.|||Reading versions shows the connected device. The image check runs offline, and the plan check confirms readiness without writing. All actions run manually without automatic retry.
Считывание…|||Reading…
Текущая → новая версия|||Current → new version
Технические подробности|||Technical details
Файл не выбран|||No file selected
Файлы прошивки геймпада|||Controller firmware files
Файлы распознаны. Считайте версии устройства.|||Files identified. Read device versions.
Требуется проверенный встроенный инструмент обновления.|||The verified bundled update tool is required.
Выполняется проверка…|||Checking…
Проверка не пройдена.|||Check failed.
Версии устройства считаны.|||Device versions read.
Проверки пройдены. Запись только после отдельного подтверждения в терминале.|||Checks passed. Writing requires separate confirmation in the terminal.
Подтвердите обновление в терминале. После его завершения считайте версии снова.|||Confirm the update in the terminal. Read versions again afterwards.
После завершения терминала считайте версии снова. Автоматического повтора нет.|||Read versions again after the terminal finishes. No automatic retry.
После завершения терминала считайте версии снова.|||Read versions again after the terminal finishes.
Повторно считайте версии.|||Read versions again.
Добавьте образы и считайте версии.|||Add images and read versions.
Результат предыдущей записи неизвестен. Не повторяйте запись вслепую; считайте версии и заново выберите файлы.|||The result of the previous update is unknown. Do not retry blindly; read versions and select files again.
Устройство изменилось во время проверки; считайте версии снова.|||The device changed during checks; read versions again.
План изменился после проверки без записи.|||The plan changed after the check without writing.
Устройство изменилось перед записью. Считайте версии снова.|||The device changed before writing. Read versions again.
Встроенный инструмент обновления доступен только для Linux/Windows x86-64.|||The bundled update tool is available only for Linux/Windows x86-64.
Подключите геймпад и считайте настройки устройства, чтобы проверить поддержку маппингов и макросов.|||Connect the controller and read its settings to check mapping and macro support.
Текущая прошивка не подтвердила поддержку маппингов и макросов GPA6.|||The current firmware has not confirmed GPA6 mapping and macro support.
Маппинги и макросы GPA6 недоступны на текущей прошивке.|||GPA6 mappings and macros are unavailable on the current firmware.
Встроенный|||Bundled
Переход 3.5.1.7/3.5.1.8 → 3.6.0.5 на Windows пока не проверен.|||The 3.5.1.7/3.5.1.8 → 3.6.0.5 transition has not been tested on Windows.
Если контроллер не переходит в режим прошивки, попробуйте другой USB-порт.|||If the controller does not enter firmware update mode, try another USB port.
Запись SI на Windows пока не проверена. Запустите приложение от имени администратора.|||Windows SI writing has not been tested. Run the application as administrator.
Для SI требуется sudo и свободная USB-шина. Если контроллер не переходит в режим прошивки, попробуйте другой USB-порт.|||SI requires sudo and an isolated USB bus. If the controller does not enter firmware update mode, try another USB port.
Перед записью SI проверяется полная резервная копия.|||A full SI backup is verified before writing.
Следующий компонент проверен.|||The next component has been verified.
Встроенный native Go CLI доступен только для Linux/Windows x86-64.|||The bundled native Go CLI supports Linux/Windows x86-64 only.
Предыдущая операция завершилась неоднозначно. Не повторяйте запись вслепую; inspect и новая осознанная группировка обязательны.|||The previous operation ended ambiguously. Do not retry blindly; inspect and explicitly regroup files first.
После терминала требуется повторный inspect до следующего этапа.|||Inspect again after the terminal before the next stage.
Повторно выполните inspect.|||Inspect again.
Файлы распознаны по SHA-256. Выполните inspect.|||Files identified by SHA-256. Inspect the device.
Встроенный бинарник не совпадает с закреплённым SHA-256.|||The bundled binary does not match the pinned SHA-256.
Нужен встроенный закреплённый native Go CLI.|||The pinned native Go CLI is required.
Бинарник изменился после выбора.|||The binary changed after selection.
Операция недоступна.|||Operation unavailable.
Native CLI проверка не пройдена.|||Native CLI check failed.
Состояние считано native CLI.|||Device state read by native CLI.
Verify и dry run пройдены. Запись только через отдельный терминал.|||Verify and dry run passed. Flashing only through a separate terminal.
Не подтверждено состояние после прошивки. Не повторяйте запись.|||Post-flash state not confirmed. Do not retry.
Ввод подтверждения только в native CLI. После его выхода обязательно inspect.|||Confirm only in the native CLI. Inspect again after it exits.
Требуется inspect после терминала; автоматического повтора нет.|||Inspect is required after the terminal; no automatic retry.
SI требует запуска приложения с правами администратора.|||SI requires running the app as administrator.
Не удалось проверить права администратора.|||Could not verify administrator privileges.
Для Main/SI необходим sudo.|||Main/SI requires sudo.
Видимый терминал не найден.|||No visible terminal found.

Своя сборка?|||Custom build?
Своя сборка прошивки|||Custom firmware build
Для новой кастомной сборки положите рядом с образом файл <имя образа>.json. Укажите модель, компонент, заявленную версию, SHA-256, размер и исходный commit. Затем выберите только образ.|||For a new custom build, put a <image name>.json file next to the image. Include model, target, declared version, SHA-256, size and source commit. Then select only the image.
Версия из metadata заявлена автором, не удостоверена CLI. Перед записью обязательны verify и dry run. Поддерживаемые цели и версии: Main 7.2.2.8, RF 1.0.4.8, приёмник 0.4.8.5.|||The metadata version is declared by its author, not authenticated by the CLI. Verify and dry run are required before writing. Supported targets/versions: Main 7.2.2.8, RF 1.0.4.8, receiver 0.4.8.5.
Нужен verify|||Verify required

Проверки SI пройдены; следующий компонент не запускается автоматически.|||SI checks passed; the next component is not automatic.

Требуется перед SI и Main.|||Required before SI and Main.
Нужны исходный и новый образ, загрузчик.|||Source, target and loader required.
Сначала совместимые RF и SI.|||RF and SI must be compatible first.
Подключение отдельного приёмника.|||Separate receiver connection.
Проверки RF пройдены; следующий компонент не запускается автоматически.|||RF checks passed; the next component is not automatic.
Добавьте образы и выполните inspect.|||Add images and inspect.
SI 3.5.1.8 и RF 1.0.3.2 несовместимы с Main 7.2.2.8.|||SI 3.5.1.8 and RF 1.0.3.2 are incompatible with Main 7.2.2.8.

Нативный Go-прошивальщик|||Native Go flasher
Проверенный backend|||Verified backend
Нужен проверенный Go|||Verified Go required
Выбрать…|||Choose…
Проверьте локальный бинарник PR. Автоматического скачивания и обращения к серверу прошивок нет.|||Select the verified local PR binary. No automatic download or firmware-server requests.
На этой платформе нативный план или запись не подтверждены. Используйте ручной режим только при подтверждённой совместимости.|||Native planning or writing is not confirmed on this platform. Use manual mode only with verified compatibility.
Перетащите файлы прошивки сюда|||Drop firmware files here
Main / RF / SI / загрузчик / приёмник · несколько файлов .bin и .ufw. Выбор файлов не запускает запись.|||Main / RF / SI / loader / receiver · multiple .bin and .ufw files. Selecting files does not start writing.
Выбрать файлы…|||Choose files…
Выбрать образы прошивки|||Select firmware images
Образы и загрузчики (*.bin *.ufw)|||Images and loaders (*.bin *.ufw)
Выбранные файлы|||Selected files
Очистить|||Clear
Добавьте хотя бы один локальный образ. Неподтверждённые или конфликтующие файлы не попадут в план записи.|||Add at least one local image. Unverified or conflicting files will not enter the flash plan.
SI · исходный образ|||SI · source image
SI · новый образ|||SI · target image
SI · загрузчик|||SI · loader
Не определён|||Unknown
Убрать из плана|||Remove from plan
USB-приёмник|||USB receiver
План по компонентам|||Component plan
Устройство считано|||Device inspected
Нужен inspect|||Inspect required
Переход на 7.2: совместимые RF и SI до Main. Приёмник — отдельно. Каждый запуск подтверждается вручную, после записи нужен повторный inspect.|||For 7.2, compatible RF and SI must precede Main. Receiver is separate. Confirm each launch manually and inspect again after writing.
План появится после считывания устройства и сопоставления образов.|||The plan appears after device inspection and image matching.
Нет файла|||Missing file
Заблокирован|||Blocked
Нужен образ|||Image required
К проверке|||Ready for checks
Проверки пройдены|||Checks passed
Уже совместим|||Already compatible
Уже установлен|||Already installed
Не требуется|||Not required
Ожидает|||Pending
Не проверен|||Unverified
Несовместим|||Incompatible
Переподключите|||Reconnect
Проверен|||Verified
Dry run пройден|||Dry run passed
Проверка подключения и плана|||Connection and plan checks
verify + dry run|||verify + dry run
Прошить|||Flash
Прошить…|||Flash…
Выполните inspect и добавьте нужные образы. Проверки не изменяют устройство.|||Inspect the device and add the required images. Checks do not modify the device.
Не хватает файлов:|||Missing files:
Подтверждение записи компонента|||Confirm component flash
Будет открыт терминал только для выбранного компонента. CLI повторно проверит устройство и попросит родное подтверждение; приложение не вводит пароль или подтверждение и не пишет в фоне.|||A terminal will open only for this component. The CLI rechecks the device and asks for its native confirmation; the app never enters passwords or confirmations or flashes in the background.
Не отключайте USB и питание. Закройте Steam, Space Station и другие программы управления. После окончания требуется новое inspect; следующий компонент не запускается автоматически.|||Keep USB and power connected. Close Steam, Space Station and other controller apps. Inspect again afterwards; the next component never starts automatically.
SI использует исходный образ, новый образ, загрузчик и резервную копию. Подтверждения и возможные права администратора — только в терминале.|||SI uses a source image, target image, loader and backup. Confirmations and administrator access are handled only in the terminal.
Я понимаю риск и хочу открыть терминал|||I understand the risk and want to open the terminal
Ход проверки|||Check progress
Ручной режим, старые инструменты и ссылки|||Manual mode, legacy tools and links
Свернуть ручной режим|||Collapse manual mode
Ручная операция|||Manual operation
Старый заводской инструмент (Wine/DLL)|||Legacy factory tool (Wine/DLL)
Резервный заводской инструмент использует Wine/DLL для SI на Linux. Предпочтителен нативный план выше; не смешивайте операции. Откат Main не меняет SI и RF.|||The fallback factory tool uses Wine/DLL for SI on Linux. Prefer the native plan above; do not mix operations. Main rollback does not change SI or RF.
Для перехода на 7.2 сначала проверьте совместимость SI и RF нативным планом. На Linux команда запускается через sudo в терминале.|||For a 7.2 transition, first check SI and RF compatibility with the native plan. On Linux the command runs with sudo in the terminal.

Прослушать кнопку|||Listen for button
Остановить прослушивание|||Stop listening
Нажмите одну кнопку в течение 10 секунд. Закройте другие программы управления; назначение не изменяется.|||Press one button within 10 seconds. Close other controller apps; the binding does not change.
Нажмите кнопку геймпада в течение 10 секунд…|||Press a controller button within 10 seconds…
Кнопка выбрана; маппинги не изменены.|||Button selected; mappings unchanged.
Прослушивание завершено без выбора.|||Listening ended without a selection.
Остановка прослушивания…|||Stopping listen…
Преобразовать последовательность?|||Convert sequence?
Удержание сохраняет только уникальные нажатия и убирает отпускания. Симуляция стиков недоступна.|||Hold retains unique presses and removes releases. Stick simulation is unavailable.
При выходе из удержания каждое нажатие станет парой нажатие/отпускание. Имена и ID сохраняются.|||Leaving Hold turns each press into a press/release pair. Names and IDs remain.
Шаг преобразования, мс|||Conversion spacing, ms
После|||After
Подтверждение меняет только черновик. До записи можно отменить изменения.|||Confirmation changes only the draft; discard it before writing if needed.
Смена режима удержания требует подтверждения преобразования.|||Changing Hold mode requires conversion confirmation.
Режим удержания допускает только нажатия без симуляции стиков.|||Hold mode permits presses only, without stick simulation.
Интервал преобразования должен быть от 1 до 65535 мс.|||Conversion interval must be 1–65535 ms.
Режим удержания не поддерживает симуляцию стиков.|||Hold mode does not support stick simulation.
Преобразование превышает лимит 32 шагов или 65535 мс.|||Conversion exceeds 32 steps or 65535 ms.
Некорректный макрос.|||Invalid macro.
Преобразование не требуется.|||No conversion is needed.
Черновик изменился. Откройте предпросмотр заново.|||The draft changed. Reopen the preview.
Режим и последовательность изменены в черновике.|||Mode and sequence changed in the draft.
Запись до 20 секунд. В удержании сохраняются уникальные нажатия, в других режимах — полные пары. Закройте другие программы управления. Время приблизительное, возможны пропуски; LT/RT — полный ход, C/Z/M не являются выходами. Только черновик.|||Record up to 20 seconds. Hold retains unique presses; other modes append complete pairs. Close other controller apps. Timing is approximate; events may be lost. LT/RT are full threshold only, C/Z/M are not outputs. Draft only.

Слой|||Layer
Выключено|||Disabled
Изменить|||Edit
По умолчанию|||Default
Удалить|||Delete

Запись до 20 секунд, добавляет полные пары в конец макроса. Закройте другие программы управления. Время приблизительное, возможны пропуски; LT/RT — полный ход, C/Z/M не являются выходами. Только черновик.|||Record up to 20 seconds, append complete pairs. Close other controller apps. Timing is approximate; events may be lost. LT/RT are full threshold only, C/Z/M are not outputs. Draft only.
Неизвестный формат имён сохранён без изменений; смена ID и удаление слоёв могут быть недоступны.|||Unknown name metadata is preserved; changing IDs or removing layers may be unavailable.

Имя профиля|||Profile name
Имя макроса|||Macro name
Для кнопки уже есть активатор; добавьте событие к нему.|||This button already has an activator; add an event to it.
Повтор этого события на одной кнопке не поддерживается текущей прошивкой.|||Current firmware does not support repeating this event on one button.
В таймлайне есть непарные или повторные события нажатия. Проверьте отпускания перед записью.|||Timeline contains unmatched or repeated press events. Check releases before writing.
До 32 активаторов на слой, до 5 событий на активатор. Shift выбирается как цель основной кнопки. Долгое нажатие использует фиксированный порог прошивки. Повтор одного жеста или Toggle на кнопке не поддерживается.|||Up to 32 activators per layer and 5 events each. Set Shift as a main-layer target. Long press uses a fixed threshold. Repeating a gesture or Toggle on one button is unsupported.
Запись до 20 секунд, добавляет полные пары в конец макроса. Время приблизительное, возможны пропуски; LT/RT — только полный ход, C/Z/M не являются выходами. Только черновик.|||Record up to 20 seconds, append complete pairs. Timing is approximate; events may be lost. LT/RT are full threshold only, C/Z/M are not outputs. Draft only.

Маппинги|||Mappings
Маппинги и макросы|||Mappings and macros
Макросы|||Macros
Макрос|||Macro
Макросы слоя|||Layer macros
Основной|||Main
Расширенные|||Advanced
Зоны и оси|||Zones and axes
Выберите кнопку контроллера|||Choose a controller button
Передняя сторона|||Front controls
Задние кнопки|||Rear buttons
Лицевые кнопки, крестовина, LT/RT и C/Z/M1–M6 — источники. Снятие назначения возвращает родное поведение; дополнительные кнопки не являются выходными кнопками XInput. Отключение цифровой кнопки текущая прошивка не поддерживает.|||Face buttons, D-pad, LT/RT and C/Z/M1–M6 are sources. Removing a binding restores native behavior; extra buttons are not XInput output buttons. This firmware does not support digital button disable.
Назначение кнопки|||Button binding
Добавить назначение|||Add binding
Восстановить штатное назначение / удалить событие|||Restore native assignment / remove event
Нет назначения — родной вывод сохраняется.|||No binding — native output remains.
У кнопки расширенные события. Изменяйте их в режиме «Расширенные».|||This button has advanced events. Edit them in Advanced.
До 32 активаторов на слой, до 5 событий на активатор. Shift выбирается как цель основной кнопки. Долгое нажатие использует фиксированный порог прошивки.|||Up to 32 activators per layer and 5 events per activator. Set Shift as a main-layer target. Long press uses a fixed firmware threshold.
Окно двойного нажатия, мс|||Double-press window, ms
Событие|||Event
Цель|||Target
Выбор цели|||Select target
Недоступная текущая цель|||Current target unavailable
Удержание|||Hold
Короткое нажатие|||Tap
Долгое нажатие|||Long press
Двойное нажатие|||Double press
Нажатие (импульс)|||Press pulse
Отпускание (импульс)|||Release pulse
Переключение|||Toggle
Кнопка геймпада|||Gamepad button
Клавиатура|||Keyboard
Кнопка мыши|||Mouse button
Медиа|||Media
Shift (удержание)|||Shift (hold)
Shift (переключение)|||Shift (toggle)
Движение мыши|||Mouse move
Колесо мыши|||Mouse wheel
Левый стик (симуляция)|||Left stick (simulate)
Правый стик (симуляция)|||Right stick (simulate)
LT (симуляция)|||LT (simulate)
RT (симуляция)|||RT (simulate)
Моторы (симуляция)|||Motors (simulate)
USB HID код клавиши|||USB HID key code
Только модификаторы|||Modifiers only
Левая кнопка|||Left button
Правая кнопка|||Right button
Средняя кнопка|||Middle button
Назад|||Back
Вперёд|||Forward
Громкость +|||Volume +
Громкость −|||Volume −
Воспроизведение / пауза|||Play / pause
Следующий трек|||Next track
Предыдущий трек|||Previous track
Стоп|||Stop
Без звука|||Mute
Сон|||Sleep
Пробуждение|||Wake
Интервал Turbo (×10 мс)|||Turbo interval (×10 ms)
Прокрутка|||Scroll
Сила, 0–255|||Strength, 0–255
Изменяется только черновик. Цели и события ограничены поддерживаемым форматом прошивки.|||Only the draft changes. Targets and events are limited by the firmware format.
Создать|||Create
В этом слое пока нет макросов.|||No macros in this layer yet.
Дублировать|||Duplicate
Копировать|||Copy
Копировать в слой|||Copy to layer
Удалить макрос?|||Delete macro?
Макрос с назначениями удалить нельзя. Сначала удалите ссылки на него.|||A referenced macro cannot be deleted. Remove its bindings first.
Режим|||Mode
Один раз|||Once
Повтор (остановить сразу)|||Repeat (stop immediately)
Повтор (закончить цикл)|||Repeat (finish cycle)
Удержание последнего состояния|||Hold final state
Интервал цикла, мс|||Loop interval, ms
ID используется ссылками в текущем слое. Изменение ID обновляет ссылки, удаление связанного макроса блокируется.|||ID is referenced in this layer. Changing ID updates references; deleting a referenced macro is blocked.
Последовательность|||Sequence
шагов|||steps
Добавить шаг|||Add step
Вставить перед|||Insert before
Добавьте действия нажатия и отпускания.|||Add press and release actions.
Действие макроса|||Macro action
Край события|||Event edge
Время, мс|||Time, ms
Нажать|||Press
Отпустить|||Release
Предпросмотр|||Preview
Записать с геймпада|||Record from controller
Остановить запись|||Stop recording
Запись до 20 секунд, добавляет полные пары в конец макроса. Время приблизительное, возможны пропуски; LT/RT — только полный ход. Только черновик.|||Record up to 20 seconds, append complete pairs to the macro. Timing is approximate; events may be lost. LT/RT are full threshold only. Draft only.
Предпросмотр воспроизводит только временную шкалу на экране. Ни кнопки, ни моторы, ни клавиатура устройства не активируются. Пересечение макросов в текущей прошивке экспериментально.|||Preview plays the timeline on screen only. It never activates the controller, motors or keyboard. Overlapping macros are experimental on current firmware.
Импорт и экспорт файлов макросов недоступны и в проверенном web-интерфейсе. Копирование между слоями доступно.|||Macro file import/export is also unavailable in the verified web UI. Copy between layers is available.
Аналоговые зоны|||Analog zones
Добавить зону|||Add zone
Зоны не заданы — родной вывод сохраняется, если не подавлен маской.|||No zones — native output remains unless suppressed by the mask.
4 направления|||4 directions
8 направлений|||8 directions
4 направления с перекрытием|||4 overlapping directions
Действие зоны|||Zone action
От|||From
До|||To
Границы 0–255. Зона активирует цель, пока ось находится в её диапазоне. Смена слоёв из зоны не поддерживается.|||Bounds are 0–255. A zone activates its target while the axis remains in range. Zone layer switching is unsupported.
Родной вывод осей|||Native axis output
Разрешить|||Allow
Подавить|||Suppress
Маска относится только к четырём аналоговым осям в выбранном слое.|||The mask applies only to the four analog axes in the selected layer.
Стик как мышь|||Stick as mouse
Подавить родной стик|||Suppress native stick
Нативная кривая скорости, 9 байт:|||Native speed curve, 9 bytes:
Настройка мыши общая для маппинга профиля. Остальные непроверенные записи XMUL сохраняются без изменений.|||Mouse mapping applies to the whole profile. Other unverified XMUL records are preserved.
Экспериментально: текущая прошивка может неправильно обрабатывать пересекающиеся макросы. Предпросмотр не проверяет фактический отклик устройства.|||Experimental: current firmware may mishandle overlapping macros. Preview does not verify physical behavior.
Редактор доступен только на поддерживаемой GPA6 прошивке.|||Editor is available only on supported GPA6 firmware.
Сначала считайте актуальный снимок поддерживаемой GPA6 прошивки.|||Read a current snapshot of supported GPA6 firmware first.
Считайте маппинги активного профиля.|||Read mappings from the active profile.
Только чтение: требуется подтверждённая прошивка, чистая LSTA и свободный сторонний доступ.|||Read-only: qualified firmware, clean LSTA and unclaimed third-party access are required.
Черновик XMUL v10 • активный профиль •|||XMUL v10 draft • active profile •
Применить маппинги и макросы?|||Apply mappings and macros?
Полный XMUL активного профиля будет проверен, сохранена резервная копия. НЕ переключайте профиль и не нажимайте кнопки смены профиля во время записи: в текущей прошивке возможна гонка A4. При ошибке перечитайте устройство, не повторяйте запись вслепую. A7 запрашивает сохранение; Flash не проверяется.|||The entire active-profile XMUL will be verified and backed up. DO NOT switch profiles or press profile-switching buttons during write: current firmware has an A4 race. Read again on error and do not retry blindly. A7 requests a save; flash is not verified.
Маппинги и макросы считаны.|||Mappings and macros read.
Чтение маппингов активного профиля…|||Reading active-profile mappings…
Черновик изменён; запись на устройство не выполнялась.|||Draft changed; no controller write occurred.
Эта цель недоступна с выбранным событием.|||This target is unavailable with the selected event.
Маппинги записаны и проверены в RAM. Запрошено сохранение; Flash не проверена.|||Mappings written and verified in RAM. Save requested; flash not verified.
Запись маппингов с резервной копией и проверкой…|||Writing mappings with backup and verification…
Запись завершена: нет полных событий.|||Recording ended: no complete events.
Запись не добавлена: превышен лимит 32 шагов.|||Recording not added: the 32-step limit was exceeded.
Запись добавлена в черновик; время приблизительное. Ничего не прошито.|||Recording added to the draft; timing is approximate. No controller write occurred.
Запись кнопок макроса…|||Recording macro button events…
Остановка записи событий…|||Stopping event recording…

Яркость|||Brightness
Скорость|||Speed
Цвета|||Colors
Не применено|||Not applied
Настройки вступают в силу после нажатия «Применить».|||Settings take effect after clicking Apply.
Фоновая подсветка не подтверждена текущей прошивкой. Применение недоступно.|||Background lighting is not confirmed by the current firmware. Apply is unavailable.
Текущая прошивка не подтвердила поддержку покадровой анимации. Кадры можно редактировать и сохранять локально.|||Frame animation is not confirmed by the current firmware. Frames can be edited and saved locally.
Покадровая анимация — отдельный режим подсветки. Выберите кадр и канал в таблице; добавьте кадры для расширения анимации.|||Frame animation is a separate lighting mode. Select a frame and channel in the table; add frames to extend the animation.
Эффект|||Effect
Каналы и кадры|||Channels and frames
Компоненты проверены|||Components checked
Состояние устройства|||Device status
Следующий компонент|||Next component
Фон и яркость|||Background and brightness
Кадры анимации|||Animation frames
Настройки подсветки|||Lighting settings
Файлы и восстановление|||Files and recovery
Применить реакции|||Apply reactions
Цвета каналов|||Channel colors
Перенести в расширенную подсветку?|||Move to advanced lighting?
Это заменит настройки соответствующего расширенного эффекта. Исходный эффект останется без изменений.|||This replaces the corresponding advanced effect settings. The original effect stays unchanged.
Перенести в расширенную подсветку…|||Move to advanced lighting…
Общие настройки|||Global settings
Применить общие настройки?|||Apply global settings?
Настройки общие для всех профилей. Изменения вступают в силу только после применения.|||Settings apply to all profiles. Changes take effect only after Apply.
Быстрая смена профилей (Fn + ABXY)|||Quick profile switching (Fn + ABXY)
Turbo / локальные переназначения|||Turbo / local mapping
Автокалибровка центра стиков|||Stick center auto-calibration
Логотип как кнопка Xbox|||Logo as Xbox button
Разрешение стиков|||Stick resolution
Переход в сон|||Sleep timeout
По умолчанию (15 мин)|||Default (15 min)
Без тайм-аута при связи|||No timeout while linked
мин|||min
Сон: при потере связи — через 60 сек. Нулевое значение означает 15 мин по умолчанию. Отключение тайм-аута действует только при связи. При отключении стороннего доступа внешнее управление отзывается.|||Sleep: 60 sec when disconnected. Zero means the 15-min default. Disabling timeout applies only while linked. Disabling third-party access revokes external control.
Разрешение меняет выходные отчёты; автокалибровка влияет на отслеживание центра. Дайте стикам покой при изменении этих параметров. Постоянное сохранение во Flash не подтверждается этим редактором.|||Resolution changes output reports; auto-calibration affects center tracking. Leave the sticks at rest when changing these. This editor does not verify flash persistence.
Изменения действуют на все профили. Разрешение стиков меняет выходные отчёты, автокалибровка меняет отслеживание центра. Оставьте стики в покое и не переключайте профиль. Опции записываются по одной с резервной копией и проверкой RAM; сохраняются прошивкой позже. При ошибке перечитайте устройство, не повторяйте запись вслепую.|||Changes apply to all profiles. Stick resolution changes output reports; auto-calibration affects center tracking. Leave the sticks at rest and do not switch profiles. Options are written individually with backup and RAM verification; firmware saves them later. Read the controller again on error; do not retry blindly.
Общие настройки проверены в RAM. Запись во флеш отложена; постоянное сохранение не подтверждено.|||Global settings verified in RAM. Flash save is deferred; persistence is not confirmed.
Запись общих настроек и проверка каждой опции…|||Writing global settings and verifying each option…
Формат общих настроек не поддерживается.|||Global settings format is unsupported.
Общие настройки не прошли проверку обратным чтением.|||Global settings failed readback verification.
Общие аппаратные настройки доступны в разделе «Обзор».|||Global hardware settings are available in Overview.
Операция остановлена, возможна частичная запись.|||Operation stopped; partial write is possible.
Считайте устройство заново; не повторяйте запись вслепую.|||Read the controller again; do not retry blindly.

Основные|||Basic
Расширенные (0–255)|||Advanced (0–255)
Проценты изменяют только выбранный параметр. Пресет заменяет кривую, сохраняя мёртвую зону и форму стика.|||Percentages edit only the chosen parameter. A preset replaces the curve, preserving the dead zone and stick shape.
Мёртвая зона центра|||Center dead zone
Компенсация|||Compensation
Начало максимума|||Maximum output start
Максимум выхода|||Maximum output
Чувствительность|||Sensitivity
Пользовательская|||Custom
Стандартная|||Standard
Плавная|||Smooth
Быстрая|||Fast
Динамическая|||Dynamic
Мягкая|||Gentle
Некоторые пресеты требуют меньшей мёртвой зоны.|||Some presets require a smaller dead zone.
Форма стика|||Stick shape
Круг|||Circle
Квадрат|||Square
Значение выходит за границы существующих точек.|||Value is outside existing point bounds.
Уменьшите мёртвую зону для этого пресета.|||Reduce the dead zone for this preset.

Применить кривые активного профиля?|||Apply active-profile curves?
Нативные значения 0–255. X — вход, Y — выход; две крайние и до двух промежуточных точек. График показывает узлы, а не измеренный отклик геймпада.|||Native values 0–255. X is input, Y is output; two endpoints and up to two intermediate points. The graph shows nodes, not measured controller response.
Завершите или сбросьте черновик другого раздела.|||Apply or discard the draft in the other section first.
Добавить точку|||Add point
Удалить точку|||Remove point
GPA6: кривые XMUL v10. Запись только после явного подтверждения.|||GPA6: XMUL v10 curves. Writing requires explicit confirmation.
Недопустимые точки кривой.|||Invalid curve nodes.
Кривые записаны и проверены. A7 запрошен; Flash не проверена.|||Curves written and read back. A7 requested; flash persistence not verified.
Запись кривых с резервной копией и проверкой…|||Writing curves with backup and verification…
Кривые XMUL считаны.|||XMUL curves read.

Левый триггер (local)|||Left trigger (local)
Правый триггер (local)|||Right trigger (local)
Левая рукоятка (grip)|||Left grip
Правая рукоятка (grip)|||Right grip
Применить кривые вибрации?|||Apply vibration curves?
Будут изменены только выбранные кривые с резервной копией и проверкой. НЕ переключайте профиль во время записи: прошивка допускает смену между последней проверкой и A4. При ошибке не повторяйте запись вслепую. A7 запрашивает сохранение всех ожидающих изменений; Flash отдельно не проверена.|||Only selected curves will change, with backup and verification. DO NOT switch profiles during the write: firmware can switch between the last check and A4. Do not retry blindly on error. A7 requests all pending saves; flash persistence is not independently verified.
Разрешить экспериментальную запись (не переключать профиль)|||Enable experimental write (do not switch profiles)
Кривые игрового отклика|||Game feedback curves
Сила задаёт пик кривой отклика от игры. Форма кривой сохраняется; при увеличении из нуля создаётся линейный отклик. Режимы HAPT и предустановки триггеров не изменяются.|||Strength is the peak game feedback response. The curve shape is preserved; increasing from zero creates a linear response. HAPT modes and trigger presets are unchanged.
Полная сила при…|||Full strength at…
Полная сила при… недоступна для этой формы кривой.|||Full-strength threshold is unavailable for this curve shape.
Полная сила при…: 100% — выбранная сила при максимальном сигнале игры, 50% — уже при половине сигнала. Максимальная мощность не повышается, но нагрузка может возрасти. Настройка не включает выключенные моторы и не меняет режимы HAPT.|||Full strength at…: 100% reaches the selected strength at maximum game input, 50% at half input. The output cap is unchanged, but load may increase. This does not enable disabled motors or change HAPT modes.
Промежуточные точки кривой округляются; перед записью сохраняется точная резервная копия.|||Intermediate curve points are rounded; an exact backup is saved before writing.
Считайте активный профиль для просмотра кривых.|||Read the active profile to view its curves.
Включено|||Enabled
Запись отсутствует или пуста; редактирование отключено.|||Record absent or empty; editing disabled.
Сила|||Strength
Режим HAPT:|||HAPT mode:
Пресет:|||Preset:
Override:|||Override:
только чтение|||read-only
Режим HAPT не считан.|||HAPT mode not read.
Сбросить черновик|||Discard draft
Применить и запросить сохранение|||Apply and request save
Короткий тест L/R|||Short L/R test
250 мс игрового отклика. Физические моторы зависят от активных режимов и кривых. Независимый тест четырёх моторов пока недоступен.|||250 ms game feedback. Physical motors depend on active modes and curves. Independent four-motor testing is not supported yet.
Левый канал|||Left channel
Правый канал|||Right channel
Тест игрового отклика L/R|||Test L/R game feedback
GPA6: только чтение. Для записи нужна подтверждённая кастомная прошивка и чистая LSTA.|||GPA6: read-only. Writing requires qualified custom firmware and clean LSTA.
Проверка доступа после тестера…|||Checking access after the tester…
Не удалось проверить доступ после тестера. Считайте устройство заново.|||Could not verify access after the tester. Read the device again.
Устройство ещё занято внешней программой. После освобождения обновите доступ.|||The controller is still in use by another application. Refresh after it releases access.
Тестер остановлен. Настройки снова доступны.|||Tester stopped. Settings are available again.
Сторонний доступ выключен.|||Third-party access is disabled.
GPA6: для изменений разрешите сторонний доступ и освободите устройство.|||GPA6: enable third-party access and release other controller owners before changes.
GPA6: кривые XMUL и режимы триггерной вибрации HAPT.|||GPA6: XMUL feedback curves and HAPT trigger modes.
Неизвестный режим|||Unknown mode
Изменить режим триггера?|||Change trigger mode?
Изменится режим только выбранного триггера. Не переключайте профиль и не отключайте геймпад в течение 30 секунд: прошивка сохраняет профиль с задержкой. Будут сделаны резервная копия и проверка RAM.|||Only the selected trigger mode changes. Do not switch profiles or disconnect for 30 seconds; firmware saves the profile after a delay. A backup and RAM verification are performed.
Режим триггера|||Trigger mode
Авто: раздельная вибрация при 4-канальной команде, иначе зеркалирование рукояток.|||Auto: separate feedback for four-channel commands, otherwise mirrors the grip motors.
Режим профиля:|||Stored mode:
Действующий режим:|||Selected effective mode:
Режим доступен только для чтения: требуется совместимая прошивка, свежий профиль без предустановки или override и доступ к устройству.|||Read-only mode: requires compatible firmware, a fresh profile without a preset or override, and device access.
Режим триггера проверен в RAM. Прошивка сохраняет его через 30 секунд; Flash не проверена.|||Trigger mode verified in RAM. Firmware saves it after 30 seconds; flash was not verified.
Запись режима триггера с резервной копией…|||Writing trigger mode with a backup…
Кривые вибрации записаны и проверены. A7 запрошен; Flash не проверена.|||Vibration curves written and read back. A7 requested; flash persistence not verified.
Запись кривых вибрации с резервной копией и проверкой…|||Writing vibration curves with backup and verification…
Кривые вибрации XMUL считаны.|||XMUL vibration curves read.
Чтение кривых вибрации XMUL…|||Reading XMUL vibration curves…
GPA6: независимая проверка четырёх моторов пока не поддерживается.|||GPA6: independent four-motor testing is not supported yet.
Команда L/R отправлена и остановлена; фактическое движение не проверено.|||L/R command sent and stopped; actual movement not verified.
Короткий тест игрового отклика L/R…|||Short L/R game feedback test…
▶ Демонстрация|||▶ Demo
Демонстрация: условный наклон, заряд и реакции. Устройство не изменяется.|||Demo: simulated tilt, charge and reactions; controller unchanged.
Покой: кнопки отпущены, наклон условный. Устройство не изменяется.|||Idle: buttons released, estimated pose; controller unchanged.
Демо:|||Demo:
Покой:|||Idle:
Внешняя программа|||Third-party application
Управление занято внешней программой. Закройте её и обновите снимок.|||A third-party application controls the device. Close it and refresh the snapshot.
Настройка доступа сторонних программ. Изменение только по кнопке «Применить».|||Third-party access setting. Changes are applied only with the Apply button.
Доступ изменён и проверен обратным чтением.|||Access changed and verified by reading it back.
Общая настройка всех профилей. Запрет отзывает управление внешних программ. Изменение только по кнопке «Применить».|||Global setting for all profiles. Disabling revokes third-party control. Changes require Apply.
Изменение доступа и проверка обратным чтением…|||Changing access and verifying readback…
Доступ проверен в RAM. Запись во флеш отложена прошивкой; постоянное сохранение не подтверждено.|||Access verified in RAM. Firmware defers flash writes; persistence is not confirmed.
Актуальный снимок|||Current snapshot
Стики и настройки|||Sticks and settings
Снимок устарел|||Snapshot is stale
Внешняя операция|||External operation
Внешняя операция завершена. Считайте устройство для обновления снимка.|||External operation ended. Read the controller to refresh the snapshot.
Последний снимок|||Last snapshot
Обновить|||Refresh
Обновлено в|||Updated at
Не поддерживается|||Unsupported
Есть черновик другого профиля:|||Unapplied draft from profile:
Копировать в активный профиль…|||Copy to active profile…
Копирование черновика|||Copy draft
Копировать изменения из другого профиля в текущий черновик? Его изменённые слои будут заменены. Запись произойдёт только по кнопке применения.|||Copy changes from another profile to this draft? Its changed layers will be replaced. Nothing is written until Apply is pressed.
Черновик скопирован в активный профиль. Запись не выполнялась.|||Draft copied to the active profile. Nothing was written.
Снимок устарел. Считайте устройство перед записью.|||Snapshot is stale. Read the controller before writing.
Снимок активного профиля обновлён; черновики привязаны к этому профилю.|||Active profile snapshot refreshed; drafts are bound to this profile.
Снимок активного профиля обновлён; изменения этого профиля сохранены в черновике.|||Active profile snapshot refreshed; its unapplied changes were retained.
Запись и сохранение подтверждены LSTA.|||Write and persistence confirmed by LSTA.
Запись подтверждена обратным чтением; постоянное сохранение не подтверждено.|||Write verified by readback; persistence is not confirmed.
Запись не подтверждена. Считайте устройство заново.|||Write was not confirmed. Read the controller again.
Сначала считайте актуальное состояние устройства.|||First read the current controller state.
GPA6: считайте актуальный снимок поддерживаемой прошивки.|||GPA6: read a current snapshot of supported firmware.
GPA6: только чтение XMUL v10. Запись настроек пока отключена.|||GPA6: XMUL v10 read-only. Writing settings is disabled for now.
Кривые XMUL считаны. Запись отключена.|||XMUL curves read. Writing is disabled.
Запись отсутствует или пуста.|||Record absent or empty.
Аппаратные настройки GPA6 пока не поддерживаются.|||GPA6 hardware settings are not supported yet.
GPA6: этот редактор пока использует формат 7.1. Запись отключена.|||GPA6: this editor still uses the 7.1 format. Writing is disabled.
Формат этой прошивки пока не поддерживается редактором.|||This firmware format is not supported by the editor yet.
Дождитесь завершения операции перед закрытием окна.|||Wait for the operation to finish before closing the window.
Откат профиля 1 доступен только на этом устройстве при активном профиле 1 и свежем снимке.|||Profile 1 can only be restored on the same controller with profile 1 active and a fresh snapshot.
Нет черновика другого профиля этого устройства.|||No draft from another profile of this controller.
Используйте актуальный совместимый Go-прошивальщик. Перед записью выполните inspect, verify и dry run.|||Use a current compatible Go flasher. Run inspect, verify and dry run before writing.
Переход использует прежний заводской инструмент (SI на Linux — Wine/DLL). Нативная SI ещё не интегрирована. Для отката Main выберите официальный образ 7.1.5.4; SI и RF сохранятся.|||The transition uses the previous factory tool (SI on Linux uses Wine/DLL). Native SI has not yet been integrated. To roll back Main, choose the official 7.1.5.4 image; SI and RF are unchanged.
Ожидается завершение внешней команды. Не отключайте устройство. Если терминал пропал, не продолжайте запись: после подтверждённого перезапуска ПК можно снять блокировку и заново выполнить inspect.|||Waiting for the external command to finish. Do not disconnect the device. If the terminal disappears, do not continue writing: after a verified PC restart, clear the lock and perform inspect again.
Снять блокировку после перезапуска|||Clear lock after restart
Внешняя операция ещё не подтверждена. Настройки заблокированы.|||External completion is not confirmed yet. Settings are locked.
Продолжите в терминале. Настройки заблокированы до его завершения.|||Continue in the terminal. Settings are locked until completion.
Перезапуск подтверждён. Состояние прошивки неизвестно; сначала выполните inspect.|||Restart confirmed. Firmware state is unknown; run inspect first.
Не удалось снять блокировку внешней операции.|||Could not clear the external operation lock.
Предыдущая внешняя операция не завершена.|||The previous external action has not completed.
Приложение не вводит подтверждение за вас и не пишет прошивку в фоне. В терминале CLI сам проверит устройство и попросит ввести родную фразу подтверждения. На Linux для main sudo запросит пароль в терминале. Не закрывайте терминал после подтверждения записи.|||The app does not enter confirmation for you or flash in the background. The CLI checks the controller and requests its native confirmation phrase. On Linux sudo requests a password for Main. Do not close the terminal after confirming the write.
Сохранить пресет|||Save preset
Название пресета|||Preset name
Пресет с таким именем уже есть. Заменить его?|||A preset with this name already exists. Replace it?
Пресет появится в разделе «Локальные». Настройки на геймпаде останутся прежними.|||The preset will appear under Local. Controller settings will stay unchanged.
Пресет сохранён на компьютере. Геймпад не изменён.|||Preset saved locally. Controller settings unchanged.
Заменить|||Replace
Сохранить|||Save
Применить пресет|||Apply preset
Режим Linux|||Linux mode
Проверить|||Check
Native для прямого доступа. Padctl для виртуального контроллера. Переключение откроет терминал.|||Native for direct access. Padctl for a virtual controller. Switching opens a terminal.
Службы выключены|||Services stopped
Перед переключением закройте Steam.|||Close Steam before switching modes.
Установите Linux-драйвер через install.sh.|||Install the Linux driver using install.sh.
Padctl не установлен.|||Padctl is not installed.
После переключения переподключите геймпад и проверьте режим.|||Reconnect the controller after switching and check the mode.
Переход 7.1.5.4 ↔ 7.2.2.8|||Switch 7.1.5.4 ↔ 7.2.2.8
Профиль подсветки записан и проверен.|||Lighting profile saved and verified.
Заряд от центра|||Battery from center
Шкала заряда от центра к краям|||Battery gauge from the center to the edges
Ледяной наклон|||Ice tilt
Синяя точка на голубом фоне|||Blue dot on a cyan background
База пресета|||Preset base
Изменения остаются в черновике до сохранения.|||Edits remain in the draft until you save.
Повторное чтение обновляет настройки без изменений. Несохранённые правки остаются в черновике.|||Reading again refreshes unmodified settings and preserves unsaved edits.
Считайте геймпад с поддержкой реакций, чтобы сохранить настройки.|||Read a controller with reaction support to save these settings.
Оценка по снимку|||Snapshot estimate
Тестовый заряд|||Test charge
Сбросить тест|||Reset preview
Пороги и цвета заряда|||Battery thresholds and colors
Реакции на кнопки|||Button reactions
Сохранить реакции|||Save reactions
Предпросмотр показывает выбранный слот. Для разных цветов LT и RT настройте два слота.|||Preview shows the selected slot. Use separate slots for different LT and RT colors.
Шкала заполняется от края к центру по мере нажатия.|||The bar fills from the edge toward the center as pressure increases.
Сила нажатия определяет насыщенность цвета на своей половине.|||Pressure controls the tint on that side.
Заряд по кнопке использует общую палитру заряда. Цвета и назначение кнопки сохраняются отдельно.|||Battery on press uses the shared battery palette. Save colors and button assignments separately.
Все уровни|||All levels
Красный → зелёный|||Red → green
Сохранить LTCF|||Save LTCF
Низкий заряд|||Low charge
От |||From
 мВ|||mV
«Сохранить LTCF» запишет палитру и все изменения базовой подсветки. Пороги и направление меняются на вкладке «Заряд».|||Save LTCF writes the palette and all base lighting edits. Change thresholds and direction in Battery.
Кнопки для запуска эффекта|||Trigger buttons
Клавиша |||Key
W/A/S/D — дополнительные сигналы прошивки|||W/A/S/D are extra firmware signals
Скрыть W/A/S/D|||Hide W/A/S/D
Показать W/A/S/D|||Show W/A/S/D
Проекты savely-krasovsky|||savely-krasovsky projects
Скачать прошивальщик|||Download flasher
Код прошивальщика|||Flasher source
Репозиторий прошивки|||Firmware repository
Релизы прошивки|||Firmware releases
Сборка .bin|||Build .bin
Распакуйте архив для своей ОС. Если релизов прошивки нет, соберите .bin по инструкции автора.|||Extract the archive for your OS. If there are no firmware releases, follow the author’s build instructions.
В Linux прошивальщик v0.2.0 может не обнаружить OTA. Перед записью проверьте устройство через inspect.|||On Linux, flasher v0.2.0 may miss the OTA interface. Run inspect before flashing.
Выберите цвет|||Choose color
Исходный цвет|||Original color
Расширенная подсветка|||Advanced lighting
Обновление и откат|||Update and rollback
Выберите локальный прошивальщик и образ .bin. Проверки не изменяют устройство. Для записи потребуется подтверждение в терминале. Восстановление после сбоя не поддерживается.|||Select a local flasher and a .bin file. Checks leave the device unchanged. Confirm the write in the terminal. Recovery after a failed flash is unsupported.
1 · Прошивальщик|||1 · Flasher
Укажите доверенный файл flydigi-vader-5-pro-flasher (.exe для Windows). Приложение не скачивает его автоматически.|||Choose a trusted flydigi-vader-5-pro-flasher executable (.exe on Windows). The app does not download it automatically.
Путь к прошивальщику|||Path to flasher
Выбрать программу…|||Choose program…
2 · Образ и компонент|||2 · Image and target
3 · Проверки без записи|||3 · Read-only checks
Есть изменения|||Unsaved changes
Без изменений|||No changes
Нет данных|||No data
Язык|||Language
Данные получены|||Data received
Обновлено в |||Updated at
Подключите геймпад и считайте настройки. Пресеты можно посмотреть без подключения.|||Connect your controller and read its settings. You can browse presets offline.
Обновить данные|||Refresh data
Быстрый доступ|||Quick access
Цвета и анимация|||Colors and animation
Кнопки и датчики|||Buttons and sensors
Диагностика устройства|||Device diagnostics
Проверять расширенные эффекты при чтении|||Check for extended effects when reading
10 каналов|||10 channels
Реакции|||Reactions
Анимация|||Animation
Штатный режим|||Stock mode
Предпросмотр|||Preview
Предпросмотр не меняет подсветку геймпада.|||Preview leaves the controller lighting unchanged.
Подробнее|||Details
После записи приложение проверит сохранённые настройки.|||The app will verify saved settings after writing.
Чтобы применить пресет, сначала считайте настройки геймпада.|||Read controller settings before applying a preset.
Библиотека пресетов|||Preset library
Расширенные|||Advanced
Импорт пресетов|||Import presets
Файл пресетов (.json)|||Preset file (.json)
Здесь пока нет пресетов.|||No presets here yet.
AltMugen  ·  Linux и Windows|||AltMugen  ·  Linux and Windows
Экспериментальные настройки|||Experimental settings
Включить экспериментальные настройки|||Enable experimental settings
Стики, триггеры, вибрация, маппинги и макросы. Включайте только если понимаете, что меняете параметры в памяти геймпада.|||Sticks, triggers, vibration, mappings and macros. Enable only if you understand that controller memory settings will be changed.
Благодарности|||Thanks
Спасибо <a href="https://github.com/savely-krasovsky">savely-krasovsky</a> за восстановление прошивки Vader 5 Pro, описание протокола и открытый прошивальщик.|||Thanks to <a href="https://github.com/savely-krasovsky">savely-krasovsky</a> for the Vader 5 Pro firmware reconstruction, protocol documentation and the open-source flasher.
Прошивальщик|||Flasher
Прошивка|||Firmware
Язык интерфейса|||Interface language
Эффекты|||Effects
Каналы RGB|||RGB channels
Черновик|||Draft
Цвет фона выбранного канала.|||Background color of the selected channel.
Цвет канала текущего кадра.|||Channel color of the current frame.
Каналы этого эффекта связаны. Цвет меняется параметрами эффекта.|||This effect links its channels. Set color using the effect parameters.
Свернуть|||Collapse
Развернуть|||Expand
Настройки|||Settings
Настройки приложения|||App settings
Доступна новая версия|||A new version is available
Откройте релиз, чтобы посмотреть изменения и скачать обновление. Автоматической установки нет.|||Open the release to see what changed and download the update. Nothing is installed automatically.
Открыть релиз|||Open release
Позже|||Later
Пропустить эту версию|||Skip this version
Проверка обновлений…|||Checking for updates…
Новых стабильных версий не найдено.|||No newer stable version found.
Не удалось проверить обновления. Попробуйте позже.|||Could not check for updates. Please try again later.
Версия этой сборки неизвестна.|||This build’s version is unknown.
Обновления проверяются через GitHub Releases.|||Updates are checked via GitHub Releases.
Версия приложения|||App version
Обновления приложения|||App updates
Проверить обновления|||Check for updates
Уведомление пропущено|||Notification skipped
Проверять обновления при запуске|||Check for updates at startup
Запрос к GitHub Releases в фоне. Файлы обновления не скачиваются и не устанавливаются автоматически.|||Checks GitHub Releases in the background. Update packages are not downloaded or installed automatically.
Внешний вид|||Appearance
Меньше анимаций|||Reduce motion
Отключает переходы и декоративную анимацию, не влияет на ввод.|||Disables decorative motion and transitions; input values remain immediate.
Дополнительные возможности|||Advanced features
УСТРОЙСТВО|||DEVICE
НАСТРОЙКА|||CUSTOMIZE
СИСТЕМА|||SYSTEM
Состояние устройства|||Device status
Фронт · задняя часть · верх|||Front · rear · top
Русский|||Russian
Бета|||Beta
LGHT v2 / стандартный черновик|||LGHT v2 / standard draft
Открыть локальный расширенный черновик|||Open local advanced draft
JSON файлы (*.json)|||JSON files (*.json)
Все файлы (*)|||All files (*)
Сохранить расширенный черновик локально|||Save advanced draft locally
Превью: |||Preview: 
Кисть включена|||Brush enabled
Кисть|||Brush
Цвет кисти|||Brush color
Кликните или проведите с зажатой кнопкой по каналам/ячейкам, чтобы закрасить их цветом кисти.|||Click or drag with the mouse button held over channels/cells to paint them with the brush color.
Включите кисть и выберите цвет, чтобы быстро закрашивать каналы и ячейки.|||Enable the brush and choose a color to quickly paint channels and cells.
Пошаговый редактор всех параметров LTCF/LTRX и матрицы LANT. Применение — только явной кнопкой выбранной группы, с проверкой и обратным чтением.|||Step-by-step editor for all LTCF/LTRX parameters and the LANT matrix. Applying happens only via the explicit button of the selected group, with verification and readback.
Чтение и черновик|||Reading and draft
Профиль |||Profile 
Снимок ещё не получен|||Snapshot not received yet
Владелец (LSTA): |||Owner (LSTA): 
пресет 1 сохранён|||preset 1 saved
Перечитывание обновляет только снимок: черновики (LGHT, LTCF, LTRX, LANT) и исходный снимок профиля 1 сохраняются. Применение kind 9 активирует LTCF; kind 10 — отдельный режим LANT.|||Re-reading updates only the snapshot: drafts (LGHT, LTCF, LTRX, LANT) and the original profile 1 snapshot are preserved. Applying kind 9 activates LTCF; kind 10 is the separate LANT mode.
Чтение…|||Reading…
Считать с устройства|||Read from controller
Опрос kind 8/9/10/11|||Probe kind 8/9/10/11
Вернуть пресет 1 в черновик|||Restore preset 1 into draft
Черновики по группам|||Drafts by group
Штатный LGHT v2|||Stock LGHT v2
Из снимка|||From snapshot
Из снимка LTCF|||From snapshot LTCF
Из снимка LTRX|||From snapshot LTRX
Из снимка LANT|||From snapshot LANT
изменён|||modified
чистый|||clean
Локальное сохранение расширенного черновика|||Local advanced draft storage
JSON · raw hex через реальные кодеки|||JSON · raw hex via the real codecs
Путь к локальному JSON расширенного черновика|||Path to local advanced draft JSON
Открыть…|||Open…
Загрузить|||Load
Сохранить|||Save
Сохранение и загрузка локального файла не трогают снимок устройства; загрузка меняет только черновики.|||Saving and loading a local file does not touch the device snapshot; loading changes drafts only.
LTCF · база и поканальный фон|||LTCF · base and per-channel background
Применить LTCF|||Apply LTCF
Запись LTCF v2 (kind 8, 137 байт) недоступна в снимке — применение отключено.|||LTCF v2 record (kind 8, 137 bytes) is unavailable in the snapshot — applying is disabled.
Фон: 10 независимых каналов RGB|||Background: 10 independent RGB channels
Канал |||Channel 
Цвет точки|||Dot color
Яркость точки, %|||Dot brightness, %
Яркость всех каналов|||All-channel brightness
Яркость |||Brightness
Ползунок выше задаёт яркость всех каналов сразу. Здесь можно задать точные значения по каналам.|||The slider above sets brightness for all channels at once. Use this section for exact per-channel values.
Свернуть маску каналов|||Hide channel mask
Свернуть маску каналов LANT|||Hide LANT channel mask
Только поканальная статика|||Per-channel static only
Сброс LTCF|||Reset LTCF
Маска каналов 0–255|||Channel mask 0–255
LTCF · наклон и точка|||LTCF · tilt and dot
Ось наклона|||Tilt axis
Направление|||Direction
Центр, отсчёты (4096 = 1g)|||Center, counts (4096 = 1g)
Диапазон, отсчёты|||Range, counts
Сглаживание, мс|||Smoothing, ms
Интервал refresh, мс|||Refresh interval, ms
Ширина точки, Q8 (256 = 1 LED)|||Dot width, Q8 (256 = 1 LED)
Хвост, Q8|||Tail, Q8
Точка видна при яркости > 0 и маске канала > 0; режим заряда «Всегда при заряде» может перекрывать её в предпросмотре.|||The dot is visible when brightness > 0 and channel mask > 0; the “Always while charging” mode may override it in the preview.
LTCF · заряд и комбинации|||LTCF · charge and combinations
Режим заряда|||Charge mode
Вид заряда|||Charge layout
Длительность события, мс|||Event duration, ms
Яркость заряда, %|||Charge brightness, %
Пустой заряд, мВ|||Empty battery, mV
Полный заряд, мВ|||Full battery, mV
Направление заполнения|||Fill direction
Число порогов (1–4)|||Number of thresholds (1–4)
Пороги и цвета полос (4 записи)|||Thresholds and band colors (4 entries)
Порог |||Threshold 
Свой фон незажжённых каналов|||Custom background for unlit channels
Фон при заряде: 10 каналов|||Charge background: 10 channels
LTRX · реакции на кнопки (8 слотов)|||LTRX · button reactions (8 slots)
Применить LTRX|||Apply LTRX
Запись LTRX v1 (kind 9, 97 байт) недоступна в снимке — применение отключено.|||LTRX v1 record (kind 9, 97 bytes) is unavailable in the snapshot — applying is disabled.
Применение kind 9 активирует LTCF. Активный слот должен иметь хотя бы одну кнопку и ненулевую длительность; яркость 0% делает реакцию невидимой.|||Applying kind 9 activates LTCF. An active slot needs at least one button and a non-zero duration; 0% brightness makes the reaction invisible.
В прошивке реакции складываются с фоном и точкой аддитивно (с насыщением), поэтому яркий фон меняет оттенок огонька. Отдельного переключателя «поверх фона» в LTRX v1 нет — порядок слоёв задаёт прошивка; предпросмотр учитывает текущий фон.|||In firmware, reactions are added over the background and dot with saturation, so a bright background shifts the light color. LTRX v1 has no separate “above background” switch — the firmware defines the layer order; the preview accounts for the current background.
Слот |||Slot 
активен|||active
выключен|||off
Пример A → вспышка|||Example A → flash
Очистить слот|||Clear slot
Тип реакции|||Reaction type
Цвет|||Color
Яркость, %|||Brightness, %
Длительность, мс|||Duration, ms
Кнопки-триггеры (32 бита маски)|||Trigger buttons (32-bit mask)
Маска 0x|||Mask 0x
 · слоты хранятся в реальном кодексе LTRX v1 (97 байт)||| · slots are stored in the real LTRX v1 codec (97 bytes)
Сброс LTRX|||Reset LTRX
LANT · матрица 10 кадров × 10 LED|||LANT · 10 frames × 10 LED matrix
Применить LANT|||Apply LANT
Запись LANT (A3 kind 10, ровно 329 байт) отсутствует в текущем снимке — применение отключено. Кадры можно редактировать и сохранять локально.|||The LANT record (A3 kind 10, exactly 329 bytes) is missing from the current snapshot — applying is disabled. Frames can still be edited and saved locally.
LANT — отдельный режим подсветки (owner=2 в LSTA). Кликните ячейку матрицы, чтобы выбрать кадр и LED; неактивные строки появятся после добавления кадров.|||LANT is a separate lighting mode (owner=2 in LSTA). Click a matrix cell to select a frame and LED; inactive rows appear after frames are added.
Выбранная ячейка: кадр |||Selected cell: frame 
+ Кадр (копия)|||+ Frame (copy)
− Кадр|||− Frame
Интервал 1–255|||Interval 1–255
Цвет заливки: |||Fill color: 
Залить кадр|||Fill frame
Маска каналов LANT 0–255|||LANT channel mask 0–255
Кадров: |||Frames: 
 / 10 · яркость и интервал кадров кодируются реальным AnimationConfig (329 байт)||| / 10 · frame brightness and interval are encoded by the real AnimationConfig (329 bytes)
Сброс LANT|||Reset LANT
main — MH2113 Main внутри геймпада. Подключите только геймпад кабелем, приёмник отключите. |||main — MH2113 Main inside the controller. Connect only the controller by cable and unplug the receiver. 
Обновляйте main после rf, если переходите на актуальный набор. На Linux команда запускается через sudo в терминале.|||Update main after rf when moving to the current set. On Linux the command runs via sudo in the terminal.
rf — Telink B80 радио внутри геймпада. Подключите только геймпад кабелем, приёмник отключите.|||rf — Telink B80 radio inside the controller. Connect only the controller by cable and unplug the receiver.
dongle — Telink B80 USB-приёмник. Оставьте только приёмник; геймпад должен быть включён и спарен по 2.4 GHz.|||dongle — Telink B80 USB receiver. Leave only the receiver connected; the controller must be on and paired over 2.4 GHz.
Выбрать доверенный локальный бинарник flydigi-vader-5-pro-flasher|||Choose a trusted local flydigi-vader-5-pro-flasher binary
Исполняемые файлы (*.exe)|||Executable files (*.exe)
Выбрать локальный образ прошивки .bin|||Choose a local .bin firmware image
Образы прошивки (*.bin)|||Firmware images (*.bin)
Подтверждение запуска реальной прошивки|||Confirm starting the real firmware flash
Откроется видимый терминал с командой flydigi-vader-5-pro-flasher flash.|||A visible terminal will open with the flydigi-vader-5-pro-flasher flash command.
Прошивка экспериментальная. Неудачная или прерванная запись может сделать устройство неработоспособным; восстановление после сбоя не поддерживается. Закройте Steam, игры, Flydigi Space Station и Padctl, не отключайте питание и USB.|||Firmware flashing is experimental. A failed or interrupted write can make the device unusable; recovery after a failure is not supported. Close Steam, games, Flydigi Space Station and Padctl; keep power and USB stable.
Цель: |||Target: 
\nБинарник: |||\nBinary: 
\nОбраз: |||\nImage: 
\nSHA-256 образа: |||\nImage SHA-256: 
Приложение не вводит подтверждение за вас и не пишет прошивку в фоне. В терминале CLI сам проверит устройство и попросит ввести родную фразу подтверждения. На Linux для main sudo запросит пароль в терминале. Если закрыть терминал или не ввести точное подтверждение, запись не начнётся.|||The application does not enter confirmation for you and does not flash in the background. In the terminal the CLI rechecks the device and asks for its native confirmation phrase. On Linux sudo asks for a password for main. Closing the terminal or not entering the exact phrase starts no write.
Я понимаю риск и хочу открыть терминал для подтверждения|||I understand the risk and want to open the terminal for confirmation
Отмена|||Cancel
Открыть терминал|||Open terminal
Прошивка · экспериментально|||Firmware · experimental
Прошивальщик не входит в приложение и не скачивается автоматически. Выберите доверенный локальный бинарник flydigi-vader-5-pro-flasher и локальный образ .bin. Проверка образа, inspect и dry run только читают данные и запускаются асинхронно. Реальная запись выполняется только по отдельной явной команде в видимом интерактивном терминале с родным подтверждением CLI; восстановление после неудачной прошивки не поддерживается.|||The flasher is not bundled and is not downloaded automatically. Choose a trusted local flydigi-vader-5-pro-flasher binary and a local .bin image. Image verification, inspect and dry run are read-only and run asynchronously. A real write happens only via a separate explicit command in a visible interactive terminal with the CLI’s native confirmation; recovery after a failed flash is not supported.
1 · Доверенный локальный бинарник|||1 · Trusted local binary
Нужен официальный локальный исполняемый файл flydigi-vader-5-pro-flasher (на Windows — .exe). Приложение не ищет его в PATH и не скачивает. Путь передаётся процессу отдельным аргументом, без shell.|||Use the official local executable flydigi-vader-5-pro-flasher (on Windows — .exe). The application does not search PATH or download it. The path is passed to the process as a separate argument, without a shell.
Локальный бинарник не выбран|||Local binary not selected
Выбрать бинарник…|||Choose binary…
Сбросить|||Reset
Выбран файл: |||Selected file: 
Бинарник не выбран.|||Binary not selected.
2 · Локальный образ и цель|||2 · Local image and target
Образ должен соответствовать чипу: F5-Main.bin → main, F5-RF.bin → rf, F5-Dongle.bin → dongle. Telink-чипы не проверяют образ при записи, поэтому verify и dry run обязательны до реальной прошивки.|||The image must match the chip: F5-Main.bin → main, F5-RF.bin → rf, F5-Dongle.bin → dongle. Telink chips do not check which image they receive, so verify and dry run are required before a real flash.
Локальный образ .bin не выбран|||Local .bin image not selected
Выбрать образ…|||Choose image…
Выбран образ: |||Selected image: 
 байт\nSHA-256: ||| bytes\nSHA-256: 
Образ не выбран.|||Image not selected.
Цель прошивки|||Firmware target
3 · Проверки без записи (асинхронно)|||3 · Read-only checks (asynchronous)
inspect читает подключённое устройство, verify проверяет образ офлайн, dry run читает устройство и показывает план без входа в режим обновления. Команды запускаются только нажатием кнопки, без shell и без автоматического повтора.|||inspect reads the connected device, verify checks the image offline, dry run reads the device and shows the plan without entering update mode. Commands run only when a button is pressed, without a shell and without automatic retries.
Отменить|||Cancel
Последняя операция: |||Last operation: 
 · код возврата: ||| · exit code: 
Операции ещё не запускались.|||No operations have been started yet.
Здесь появится вывод inspect / verify / dry run.|||inspect / verify / dry run output will appear here.
4 · Реальная прошивка|||4 · Real firmware flash
Реальная запись запускается только этой отдельной командой после успешных verify и dry run для текущих бинарника, образа и цели. Откроется видимый интерактивный терминал; CLI сам запросит родное подтверждение вводом точной фразы. Приложение не перехватывает подтверждение, не передаёт stdin и не пишет в фоне. Для Linux main используется sudo в терминале.|||A real write is started only by this separate command after successful verify and dry run for the current binary, image and target. A visible interactive terminal opens; the CLI itself asks for native confirmation by typing an exact phrase. The application does not intercept confirmation, does not feed stdin and does not write in the background. On Linux sudo is used for main in the terminal.
Предварительные проверки пройдены. Можно открыть терминал для подтверждения.|||Preflight checks passed. You can open the terminal for confirmation.
Прошивка заблокирована: |||Flashing is blocked: 
Открыть терминал для прошивки…|||Open terminal for flashing…
Сначала verify, затем dry run; после смены файла или цели проверки сбрасываются.|||Run verify, then dry run; checks reset after changing a file or target.
Журнал|||Journal
Очистить журнал|||Clear journal
Новые записи сверху. В журнал попадают выбор локальных файлов, результаты команд, коды возврата и факт открытия терминала для реальной прошивки.|||Newest entries first. The journal records local file selection, command results, exit codes and terminal launches for a real flash.
Журнал пуст.|||Journal is empty.
код: |||code: 
Кадр|||Frame
Пресеты|||Presets
Продвинутые|||Advanced
Черновик есть|||Draft has changes
Черновик сохранён|||Draft saved
Обзор устройства|||Device overview
Подсветка|||Lighting
Прошивки|||Firmware
О программе|||About
Тестер ввода|||Input tester
Стики и аппаратные настройки|||Sticks and hardware settings
Триггеры|||Triggers
Вибрация|||Vibration
Обзор|||Overview
Снимок, LSTA и A3|||Snapshot, LSTA and A3
Пресеты и продвинутые|||Presets and advanced
Проверка и обновление|||Checks and updates
Тестер|||Tester
SDL: кнопки, оси, датчики|||SDL: buttons, axes, sensors
Стики|||Sticks
Кривые и аппаратные фильтры|||Curves and hardware filters
Кривые триггеров|||Trigger curves
Моторы, эффекты и тест|||Motors, effects and test
Авторы и GitHub|||Credits and GitHub
Пресеты · Продвинутые|||Presets · Advanced
SDL · только по команде|||SDL · on demand only
Экспериментальные · стики|||Experimental · sticks
Экспериментальные · триггеры|||Experimental · triggers
Экспериментальные · вибрация|||Experimental · vibration
Выполняется…|||Running…
Снимок получен|||Snapshot received
Устройство не читалось|||Device not read
Снимок устройства|||Device snapshot
 · профиль ||| · profile 
ещё не читался|||not read yet
прочитано |||last read 
Подключение|||Connection
Приёмник|||Receiver
Заряд|||Battery
Доступ|||Access
Опрашивать kind 8/9/10/11 (A3 digest, только чтение)|||Probe kind 8/9/10/11 (A3 digest, read-only)
Чтение выполняется только этой кнопкой, асинхронно и без автопроса. Снимок, черновики и исходный пресет 1 не смешиваются.|||Reading runs only via this button, asynchronously and without automatic polling. Snapshot, drafts and original preset 1 are kept separate.
Владелец подсветки|||Lighting owner
ошибка сохранения|||save error
kind 9 (LTRX) активирует LTCF. kind 10 (LANT) — отдельный режим.|||kind 9 (LTRX) activates LTCF. kind 10 (LANT) is a separate mode.
Возможности A3|||A3 capabilities
Только чтение; запись — по явной кнопке «Применить»|||Read-only; writing requires the explicit “Apply” button
ожидается |||expected 
 байт||| bytes
Выбран|||Selected
Открыть|||Open
LTCF · 10 каналов|||LTCF · 10 channels
LTRX · реакции|||LTRX · reactions
LANT · кадры|||LANT · frames
LGHT v2 / черновик|||LGHT v2 / draft
Выбрать локальный JSON пресетов старого GTK|||Choose a local legacy GTK presets JSON
Живой предпросмотр|||Live preview
Ⅱ Пауза|||Ⅱ Pause
▶ Предпросмотр|||▶ Preview
есть изменения|||changes present
без изменений|||no changes
Номера 1–10 — каналы протокола. Предпросмотр локальный и не синхронизирован с геймпадом; физический порядок LED пока не сопоставлен.|||Numbers 1–10 are protocol channels. The preview is local and not synced with the controller; the physical LED order is not mapped yet.
Быстрая настройка|||Quick setup
Палитра · |||Palette · 
Для дыхания и градиента можно задать до 8 цветов; для статики используется первый.|||Breathing and gradient support up to 8 colors; solid uses the first one.
Яркость |||Brightness 
Скорость |||Speed 
Применить выбранный|||Apply selected
Детально →|||Details →
Применение пишет только выбранный черновик: резервная копия, A4/A7 и обратное чтение.|||Applying writes only the selected draft: backup, A4/A7 and readback verification.
Для применения сначала считайте устройство явной кнопкой. Пресеты можно изучать и сохранять автономно.|||To apply, first read the device with the explicit button. Presets can be browsed and saved offline.
Единая сетка пресетов|||Unified preset grid
штатные · локальные · наши готовые|||stock · local · our ready modes
Все|||All
Штатные|||Stock
Локальные|||Local
Наши|||Ours
Локальный JSON старого GTK|||Legacy GTK local JSON
до 10×10 · 8 цветов · скорость 0 · автономно|||up to 10×10 · 8 colors · speed 0 · offline
загружено: |||loaded: 
файл не загружен|||file not loaded
Путь к локальному JSON пресетов старого GTK|||Path to legacy GTK local presets JSON
Обзор…|||Browse…
Пропущено: |||Skipped: 
В этой категории пока нет пресетов. Локальные появятся после загрузки JSON-файла старого GTK — файл читается автономно, без устройства.|||No presets in this category yet. Local presets appear after loading a legacy GTK JSON file — the file is read offline, without a device.
Экспериментальная настройка|||Experimental setting
Считать активный профиль|||Read active profile
Настройки записываются в память активного профиля; другие параметры профиля не меняются. Кривые встроенного профиля показаны для справки. В Linux редактирование отключено: Native SDL читает стики до применения этих кривых. Аппаратные настройки ниже доступны отдельно.|||Settings are written to active profile memory; other profile settings are not changed. Built-in profile curves are shown for reference. On Linux editing is disabled: Native SDL reads sticks before these curves are applied. Hardware settings below are available separately.
Левый стик|||Left stick
Правый стик|||Right stick
Центр из профиля (справочно)|||Profile center (reference)
Конец хода из профиля (справочно)|||Profile end (reference)
Форма края|||Edge shape
Квадрат|||Square
Круг|||Circle
Радиальная кривая: 0 — центр, 100 — полный ход. Мёртвая зона и коррекция края применяются отдельно.|||Radial curve: 0 — center, 100 — full travel. Deadzone and edge correction are applied separately.
Точки кривой (%)|||Curve points (%)
Центр %|||Center %
Полный ход %|||Full travel %
Задайте зону центра и полный ход, затем выберите шаблон. Он перестроит девять точек; границы получаются приблизительными.|||Set center zone and full travel, then choose a template. It rebuilds nine points; boundaries are approximate.
Линейная|||Linear
Точнее у центра|||More precise near center
Быстрый отклик|||Fast response
Применить настройки стиков?|||Apply stick settings?
Сначала примените или сбросьте черновик маппингов или вибрации.|||Apply or discard the mapping or vibration draft first.
Кривые относятся к активному профилю, фильтры — ко всем профилям. Будут записаны только изменения, с резервными копиями и проверкой. Не переключайте профиль до завершения.|||Curves belong to the active profile; filters apply to all profiles. Only changes will be written, with backups and verification. Do not switch profiles until completion.
Применение настроек стиков с резервными копиями…|||Applying stick settings with backups…
Кривые стиков|||Stick curves
Предварительная проверка|||Preflight
Проверка профиля|||Profile verification
Проверено:|||Verified:
Запрошено сохранение кривых; Flash не проверена.|||Curve save requested; flash not verified.
Не подтверждено:|||Unconfirmed:
Не начато:|||Not started:
Черновики сохранены. Повторите только после проверки.|||Drafts retained. Retry only after checking.
Считайте устройство заново. Не повторяйте запись вслепую.|||Read the device again. Do not retry blindly.
Фильтры стиков|||Stick filters
Общие настройки для всех профилей.|||Global settings for all profiles.
Фильтр дребезга|||Stick jitter filter
Сглаживает мелкое дрожание стика у центра.|||Reduces minor stick jitter near the center.
Фильтр отскока|||Stick rebound filter
Уменьшает отскок при резком отпускании стика от края.|||Reduces overshoot on rapid stick release from the edge.
Подавление отскока|||Stick rebound suppression
Подавлять отскок стиков|||Suppress stick rebound
Общая настройка всех профилей. Уменьшает отскок в противоположную сторону при резком отпускании стика от края. Фильтр дрожания и калибровка не изменяются.|||Global setting for all profiles. Reduces opposite-direction overshoot when a stick is released rapidly from the edge. Stick jitter filtering and calibration are unchanged.
Подавление отскока сохранено и проверено прошивкой.|||Stick rebound suppression was saved and verified by firmware.
Сохранение подавления отскока с резервной копией…|||Saving stick rebound suppression with a backup…
Применить фильтр|||Apply filter
Общая настройка всех профилей. Без фильтра возможны мелкие колебания. Автоцентрирование, подавление отскока и калибровка не изменяются.|||Global setting for all profiles. Minor stick fluctuations are possible with the filter off. Auto-centering, rebound suppression and calibration are unchanged.
Подавлять мелкое дрожание стиков|||Suppress minor stick jitter
Сохранение ещё не завершено. Считайте устройство повторно.|||Saving is not finished. Read the device again.
Последнее сохранение не подтверждено.|||The last save was not verified.
Фильтр стиков сохранён и проверен прошивкой.|||The stick filter was saved and verified by firmware.
Текущее значение фильтра проверено; запись Flash не подтверждена.|||Live filter state verified; flash persistence is unconfirmed.
Сохранение фильтра стиков с резервной копией…|||Saving the stick filter with a backup…
Применить настройки|||Apply settings
Вернуть исходные|||Restore original
В Linux кривые стиков только для чтения|||On Linux stick curves are read-only
Аппаратные настройки|||Hardware settings
Считать аппаратные настройки|||Read hardware settings
Эти настройки общие для профилей. Прошивка сохраняет их отдельно. Открытие приложения ничего не переключает.|||These settings are shared across profiles. Firmware stores them separately. Opening the application changes nothing.
Изменить таймер сна|||Change sleep timer
Сон при бездействии (минуты, 0 — отключить)|||Idle sleep (minutes, 0 — disable)
Применить|||Apply
Тестер SDL|||SDL tester
Подключение…|||Connecting…
Тестер запущен|||Tester running
Тестер остановлен|||Tester stopped
Остановить тестер|||Stop tester
Запустить тестер|||Start tester
Переподключить|||Reconnect
Нажатия кнопок, стики, триггеры и доступные датчики обновляются в реальном времени. SDL открывается только явной командой и останавливается при уходе с вкладки и перед настройкой геймпада.|||Buttons, sticks, triggers and available sensors update in real time. SDL opens only on explicit command and stops when leaving the tab and before controller configuration.
Батарея: |||Battery: 
Прошивка: |||Firmware: 
Кнопки|||Buttons
Нажато: |||Pressed: 
Стики и триггеры|||Sticks and triggers
Триггер |||Trigger 
Датчики движения|||Motion sensors
Гироскоп · рад/с|||Gyroscope · rad/s
Этот режим не предоставляет датчик через SDL.|||This mode does not expose the sensor via SDL.
Акселерометр · м/с²|||Accelerometer · m/s²
Zero (параметр прошивки)|||Zero (firmware parameter)
End (параметр прошивки)|||End (firmware parameter)
Настройки записываются в память активного профиля; другие параметры профиля не меняются. Кривые триггеров попадают в общий обработанный буфер, включая расширенный ввод Native SDL.|||Settings are written to active profile memory; other profile settings are not changed. Trigger curves reach the shared processed buffer, including extended Native SDL input.
Левый триггер · LT|||Left trigger · LT
Правый триггер · RT|||Right trigger · RT
Центр шаблона %|||Template center %
Шкала профиля 0–255. Начальный порог должен быть меньше конечного; точки X — внутри диапазона, X и Y — по возрастанию. Изменённая кривая становится пользовательской.|||Profile scale 0–255. Start threshold must be less than end; X points inside the range, X and Y ascending. A changed curve becomes custom.
Ненулевой Zero может давать скачок выходного значения в этой прошивке. Для обычной мёртвой зоны используй шаблон выше.|||Non-zero Zero may cause an output jump in this firmware. For a regular deadzone use the template above.
Запись в память активного профиля · формат 7.1|||Write to active profile memory · 7.1 format
Левая рукоятка|||Left grip
Правая рукоятка|||Right grip
Минимальный уровень (0–255)|||Minimum level (0–255)
Максимальный уровень (0–255)|||Maximum level (0–255)
Порог входной вибрации (0–255)|||Input vibration threshold (0–255)
Порог нажатия триггера (0–255)|||Trigger press threshold (0–255)
Считать параметры моторов|||Read motor settings
Параметры активного профиля: настройки игровых эффектов. Применение меняет память геймпада; сохранение после выключения пока не гарантируется. Микроход триггеров не изменяется.|||Active profile settings for game effects. Applying changes controller memory; persistence after power-off is not guaranteed yet. Trigger microtravel is unchanged.
Параметры активного профиля|||Active profile settings
Основная вибрация|||Main vibration
Вибрация триггеров|||Trigger vibration
Источник эффекта|||Effect source
Триггеры при нажатии + основной вибрации|||Triggers on press + main vibration
Применить игровые настройки|||Apply game settings
Для длинного хода: включает триггеры, выбирает основные моторы как источник и задаёт минимальные пороги. Силу настрой ползунками, затем нажми «Применить».|||For long travel: enables triggers, selects main motors as source and sets minimum thresholds. Adjust strength with sliders, then press “Apply”.
Короткий тест моторов|||Short motor test
Короткий импульс выбранных моторов. Ползунки задают силу проверки, а не настройки игровых эффектов.|||A short pulse of the selected motors. Sliders set test strength, not game effect settings.
Проверить вибрацию|||Test vibration
Проверить четыре мотора|||Test all four motors
Для отдельной проверки триггеров нужен донгл и закрытые Steam/Padctl. Вибрация длится 0,3 с.|||A dongle and closed Steam/Padctl are required to test trigger motors separately. Vibration lasts 0.3 s.
'''


def _decode(value):
    return value.replace('\\n', '\n')


RU_EN = {}
for _line in _RAW.splitlines():
    if '|||' in _line:
        _key, _value = _line.split('|||', 1)
        RU_EN[_decode(_key)] = _decode(_value)

# Common labels supplied by the Python model/bridge and shown in QML.
RU_EN.update({
    'Заряжается': 'Charging',
    'Доступ разрешён': 'Access allowed',
    'Доступ выключен': 'Access disabled',
    'Свободен': 'Free',
    'Доступ разрешён · Свободен': 'Access allowed · Free',
    'Не определён': 'Not determined',
    'Не опрошено': 'Not probed',
    'Только GPA6': 'GPA6 only',
    'Опрос отключён': 'Probe disabled',
    'Ошибка': 'Error',
    'Доступно': 'Available',
    'Отсутствует': 'Absent',
    'Размер не совпадает': 'Size mismatch',
    'Формат LSTA': 'LSTA format',
    'GPA6': 'GPA6',
    'Legacy': 'Legacy',
    'Статика по каналам': 'Per-channel static',
    'Покадровая анимация': 'Frame animation',
    'По умолчанию': 'Default',
    'Радуга': 'Rainbow',
    'Дыхание': 'Breathing',
    'Градиент': 'Gradient',
    'Статика': 'Solid',
    'Выключить': 'Off',
    'Плавный': 'Smooth',
    'Новый черновик': 'New draft',
    'Новый черновик LTCF': 'New LTCF draft',
    'Новый черновик LTRX': 'New LTRX draft',
    'Новый черновик LANT': 'New LANT draft',
    'Снимок устройства': 'Device snapshot',
    'профиль 1': 'profile 1',
    'Неоновый наклон': 'Neon tilt',
    'Закатный наклон': 'Sunset tilt',
    'Заряд · полоса': 'Charge · strip',
    'Заряд · событие': 'Charge · event',
    'Кнопки · A — вспышка': 'Buttons · A — flash',
    'Кнопки · волны': 'Buttons · waves',
    'Неоновая лента': 'Neon strip',
    'Тёплый спектр': 'Warm spectrum',
    '10 кадров · волна': '10 frames · wave',
    '10 кадров · пульс': '10 frames · pulse',
    'Штатный': 'Stock',
    'Наш режим': 'Our mode',
    'Локальный': 'Local',
    'Наклон': 'Tilt',
    'Заряд': 'Charge',
    'Кнопки': 'Buttons',
    'Кадры': 'Frames',
    'Нанято': 'Pressed',
    'LGHT v2 · штатная подсветка': 'LGHT v2 · stock lighting',
    'переменная длина': 'variable length',
    'A3 kind 4. Длина блока зависит от эффекта и числа цветов. Режим LGHT solid не определяет владельца подсветки.': 'A3 kind 4. Block length depends on the effect and number of colors. LGHT solid mode does not determine the lighting owner.',
    'XMUL · mapping': 'XMUL · mapping',
    'A3 kind 5. XMUL переменной длины: фиксированный размер не проверяется, показывается фактическая длина из A3.': 'A3 kind 5. XMUL has variable length: no fixed size is checked, the actual A3 length is shown.',
    'LTCF v2 · расширенная подсветка': 'LTCF v2 · extended lighting',
    '137 байт': '137 bytes',
    'A3 kind 8. 10-канальный фон, наклон, заряд и комбинации. Применение kind 8 активирует LTCF.': 'A3 kind 8. 10-channel background, tilt, charge and combinations. Applying kind 8 activates LTCF.',
    'LTRX v1 · реакции на кнопки': 'LTRX v1 · button reactions',
    '97 байт': '97 bytes',
    'A3 kind 9. Восемь слотов реакций. Применение kind 9 активирует LTCF.': 'A3 kind 9. Eight reaction slots. Applying kind 9 activates LTCF.',
    'LANT · покадровая анимация': 'LANT · frame animation',
    '329 байт': '329 bytes',
    'A3 kind 10. 10 кадров × 10 LED. Отдельный режим LANT; запись только при подтверждённой поддержке прошивки.': 'A3 kind 10. 10 frames × 10 LEDs. Separate LANT mode; written only when firmware support is confirmed.',
    'LSTA · владелец и статус (read-only)': 'LSTA · owner and status (read-only)',
    '8 байт': '8 bytes',
    'A3 kind 11. LSTA + version=1 + owner (0 LGHT, 1 LTCF, 2 LANT) + dirty (0/1) + flags (бит 0 — ошибка сохранения). На прошивках без kind 11 владелец не угадывается.': 'A3 kind 11. LSTA + version=1 + owner (0 LGHT, 1 LTCF, 2 LANT) + dirty (0/1) + flags (bit 0 — save error). On firmware without kind 11 the owner is not guessed.',
    'опрос расширенных записей отключён': 'extended record probing disabled',
    'нет связи с устройством': 'no device connection',
    'требуется GPA6': 'GPA6 required',
    'устройство не прошло проверку GPA6': 'device did not pass GPA6 validation',
    'прошивка не поддерживает запись': 'firmware does not support writing',
    'запись повреждена или имеет другой размер': 'record is corrupted or has a different size',
    'Владелец подсветки определяется только валидной LSTA (A3 kind 11, read-only). На прошивках без kind 11 владелец не угадывается; режим LGHT solid не определяет владельца подсветки.': 'The lighting owner is determined only by a valid LSTA (A3 kind 11, read-only). On firmware without kind 11 the owner is not guessed; LGHT solid mode does not determine the lighting owner.',
    'LSTA ещё не читалась; владелец не определяется.': 'LSTA has not been read yet; owner is not determined.',
    'Выключен': 'Off',
    'Всегда при заряде': 'Always while charging',
    'Событие': 'Event',
    'Событие + заряд': 'Event + charge',
    'Постоянный фон под точкой': 'Constant background under dot',
    'Полоса': 'Strip',
    'Вся подсветка': 'All LEDs',
    'От центра к краям': 'Center to edges',
    'Выключена': 'Off',
    'Переключение (цвет на всё время)': 'Switch (solid for duration)',
    'Плавно (появление и затухание)': 'Smooth (fade in/out)',
    'Волна от края (0→9)': 'Wave from edge (0→9)',
    'Волна от центра (край←центр)': 'Wave from center (edge←center)',
    'Аналоговая шкала LT/RT (5 LED)': 'Analog scale LT/RT (5 LEDs)',
    'Аналоговая заливка половины LT/RT': 'Analog half fill LT/RT',
    'Батарея поверх (цвета LTCF)': 'Battery overlay (LTCF colors)',
    'Триггеры': 'Triggers',
    'Фон 00ffff · точка 0000ff': 'Background 00ffff · dot 0000ff',
    'LTCF v2 · голубой фон, синяя точка, alpha blend 100%': 'LTCF v2 · cyan background, blue dot, 100% alpha blend',
    'Новый заряд · центр': 'New charge · center',
    'LTCF v2 · mode 4 фон под точкой, layout 2 центр→края': 'LTCF v2 · mode 4 background under dot, layout 2 center→edges',
    'Триггеры · шкала LT/RT': 'Triggers · scale LT/RT',
    'LTRX v1 · kind 5 шкала от края к центру по 5 LED': 'LTRX v1 · kind 5 scale from edge to center across 5 LEDs',
    'Триггеры · заливка LT/RT': 'Triggers · fill LT/RT',
    'LTRX v1 · kind 6 аналоговая заливка своей половины': 'LTRX v1 · kind 6 analog fill of own half',
    'Триггеры · батарея (Mode)': 'Triggers · battery (Mode)',
    'LTRX v1 · kind 7 батарея поверх, Mode 2 с, цвета LTCF': 'LTRX v1 · kind 7 battery overlay, Mode 2 s, LTCF colors',
    'Применение LTCF/LTRX/LANT и новых режимов отключено: прошивка не подтвердила LSTA flags & 2.': 'Applying LTCF/LTRX/LANT and new modes is disabled: firmware did not confirm LSTA flags & 2.',
    'Мини-пресет:': 'Mini preset:',
    'Новая расширенная подсветка не подтверждена прошивкой: нужен LSTA flags & 2.': 'New extended lighting is not confirmed by firmware: LSTA flags & 2 is required.',
    'Новый заряд · mode 4 / layout 2': 'New charge · mode 4 / layout 2',
    'края→центр (-1)': 'edges→center (-1)',
    'Mode 4 — постоянный фон заряда даже на батарее под точкой (режимы 0–3 прежние). Layout 2 — от центра к краям попарно с половинным последним шагом; direction -1 заполняет от краёв к центру.': 'Mode 4 is a constant charge background even on battery under the dot (modes 0–3 unchanged). Layout 2 fills center→edges in pairs with a half last step; direction -1 fills edges→center.',
    'Применение kind 9 активирует LTCF. Обычный активный слот требует кнопку и ненулевую длительность; kind 5/6 (аналоговые LT/RT) используют только маску LT 1<<12 и/или RT 1<<13, а duration для них игнорируется. kind 7 показывает батарею поверх всего на duration_ms по любой маске (по умолчанию Mode/Turbo бит 25, 2000 мс), цвета и layout берутся из LTCF и работают даже при mode 0.': 'Applying kind 9 activates LTCF. A normal active slot needs a button and non-zero duration; kind 5/6 (LT/RT analog) allow only mask LT 1<<12 and/or RT 1<<13 and ignore duration. kind 7 shows the battery on top for duration_ms on any mask (default Mode/Turbo bit 25, 2000 ms), using LTCF colors and layout even with mode 0.',
    'В прошивке обычные реакции складываются с фоном и точкой аддитивно (с насыщением); kind 7 заменяет кадр батареей поверх всего. Разные цвета LT и RT задаются двумя слотами.': 'In firmware, regular reactions add over background and dot with saturation; kind 7 replaces the frame with battery overlay. Use two slots for different LT and RT colors.',
    'Kind 5: аналоговая шкала от внешнего края к центру по 5 LED для LT и/или RT; duration игнорируется.': 'Kind 5: analog scale from outer edge to center across 5 LEDs for LT and/or RT; duration is ignored.',
    'Kind 6: аналоговая заливка своей половины (5 LED) для LT и/или RT; duration игнорируется.': 'Kind 6: analog fill of own half (5 LEDs) for LT and/or RT; duration is ignored.',
    'Kind 7: батарея поверх всего на duration_ms; цвета, яркость и layout берутся из LTCF, работает даже при mode 0.': 'Kind 7: battery overlay for duration_ms; colors, brightness and layout come from LTCF and it works even with mode 0.',
    'Цвет (из LTCF)': 'Color (from LTCF)',
    'Длительность (игнор.)': 'Duration (ignored)',
    'Точка видна при яркости > 0 и маске канала > 0; в предпросмотре точка смешивается с фоном (alpha blend) и при 100% заменяет его, хвост симметричный. Режим заряда mode 4 рисует постоянный фон заряда под точкой.': 'The dot is visible when brightness > 0 and channel mask > 0; in the preview the dot alpha-blends over the background and replaces it at 100%, with a symmetric tail. Charge mode 4 draws a constant charge background under the dot.',
    'Для аналоговых триггеров доступны только LT и RT.': 'Only LT and RT are available for analog triggers.',
    '1 · Черновик': '1 · Draft',
    '2 · LTCF база': '2 · LTCF base',
    '3 · Наклон': '3 · Tilt',
    '4 · Заряд': '4 · Charge',
    '6 · LANT кадры': '6 · LANT frames',
    'Штатный заводской эффект LGHT v2': 'Stock LGHT v2 factory effect',
    'Плавный поток цветов по 10 каналам': 'Smooth color flow across 10 channels',
    'Плавное затухание выбранной палитры': 'Smooth fade of the selected palette',
    'Переход между 2–8 цветами палитры': 'Transition between 2–8 palette colors',
    'Один цвет на все каналы': 'One color for all channels',
    'Погасить подсветку корпуса': 'Turn off body lighting',
    'LTCF v2 · точка следует за наклоном': 'LTCF v2 · dot follows tilt',
    'LTCF v2 · тёплый шарик по оси Y': 'LTCF v2 · warm dot along Y axis',
    'LTCF v2 · индикатор заряда по каналам': 'LTCF v2 · per-channel charge indicator',
    'LTCF v2 · вспышка подключения и заряд': 'LTCF v2 · connection flash and charge',
    'LTRX v1 · красная реакция на A': 'LTRX v1 · red reaction on A',
    'LTRX v1 · волна от края и плавный отклик': 'LTRX v1 · edge wave and smooth response',
    'Статика по каналам · 10 независимых LED': 'Per-channel static · 10 independent LEDs',
    'Статика по каналам · янтарь и медь': 'Per-channel static · amber and copper',
    'LANT 329 байт · 10 кадров × 10 LED': 'LANT 329 bytes · 10 frames × 10 LEDs',
    'LANT 329 байт · дыхание пятью кадрами': 'LANT 329 bytes · breathing with five frames',
    'Устройство ещё не читалось. Нажмите «Считать с устройства».': 'Device has not been read yet. Press “Read from controller”.',
    'Считайте настройки геймпада для редактирования.': 'Read controller settings to edit.',
    'Считайте аппаратные настройки.': 'Read hardware settings.',
    'Считайте активный профиль, чтобы менять игровые эффекты.': 'Read the active profile to change game effects.',
    'Подключён': 'Connected',
    'Тестер остановлен: геймпад не подключён.': 'Tester stopped: controller is not connected.',
    'Чтение с устройства (только явная команда, асинхронно)…': 'Reading from controller (explicit command only, asynchronous)…',
    'Режим выбран в черновик. Применение — только по кнопке.': 'Mode selected into draft. Applying only via button.',
    'В файле нет корректных пресетов.': 'The file has no valid presets.',
    'Локальный расширенный черновик загружен; снимок устройства не изменён.': 'Local advanced draft loaded; device snapshot unchanged.',
    'Настройки активного профиля считаны.': 'Active profile settings read.',
    'Настройки применены и проверены обратным чтением.': 'Settings applied and verified by readback.',
    'Аппаратные настройки считаны.': 'Hardware settings read.',
    'Применено и проверено обратным чтением.': 'Applied and verified by readback.',
    'Параметры моторов считаны.': 'Motor settings read.',
    'Настройки моторов применены и считаны обратно.': 'Motor settings applied and read back.',
    'Тестовый импульс моторов отправлен.': 'Motor test pulse sent.',
    'Тестовый импульс четырёх моторов отправлен.': 'Four-motor test pulse sent.',
    'Исходные настройки возвращены и проверены обратным чтением.': 'Original settings restored and verified by readback.',
    'Быстрое переключение профилей Fn + ABXY': 'Quick profile switching Fn + ABXY',
    'Переназначения в прошивке': 'Firmware remapping',
    'Подавление мелкого дрожания стиков': 'Stick jitter filtering',
    'Автокалибровка центра стиков': 'Stick center auto-calibration',
    'Подавление отскока стиков': 'Stick rebound suppression',
    'Геймпад вернул 0: этот ответ не различает выключенный сон и заводской таймер. Для явной настройки включите изменение таймера.': 'The controller returned 0: this reply cannot distinguish disabled sleep from the factory timer. Enable timer editing for an explicit setting.',
    'Таймер для обычного подключения. При потере связи прошивка может использовать отдельный таймер выключения.': 'Timer for the normal connection. On link loss the firmware may use a separate power-off timer.',
    'Канал триггера': 'Trigger channel',
    'Основные моторы: левый первым': 'Main motors: left first',
    'Основные моторы: правый первым': 'Main motors: right first',
    'Включен': 'Enabled',
    'Выключен ': 'Off ',
})


# Labels surfaced by secondary pages, controller errors, and explicit
# operation statuses. These retain the backend wording in Russian; only the
# English presentation is changed here.
RU_EN.update({
    '  ·  Службы выключены': '  ·  Services disabled',
    '  ·  Нет данных': '  ·  No data',
    'Расширенные эффекты': 'Advanced effects',
    'Базовые эффекты': 'Basic effects',
    'Считайте активный профиль': 'Read the active profile',
    'Совместимый приёмник не найден. Подключите USB-донгл и включите геймпад в режиме донгла.': 'No compatible receiver found. Connect the USB dongle and switch the controller to dongle mode.',
    'Подключено несколько донглов. Оставьте один для настройки подсветки.': 'Multiple receivers detected. Leave just one connected to configure lighting.',
    'Нет доступа к HID. Выдайте права на hidraw (vader5 n) и переподключите донгл.': 'HID access is unavailable. Grant hidraw permissions (vader5 n) and reconnect the receiver.',
    'Подсветку уже настраивает другое приложение или экземпляр Vader5 Control.': 'Lighting is already being configured by another application or instance of Vader5 Control.',
    'Геймпад не ответил. Разбудите его и закройте Steam и Padctl.': 'The controller did not respond. Wake it and close Steam and Padctl.',
    'Не удалось отправить команду геймпаду.': 'Could not send the command to the controller.',
    'Формат конфигурации не поддерживается. Запись остановлена.': 'The configuration format is unsupported. Writing was stopped.',
    'Профиль геймпада изменился. Считайте настройки повторно.': 'The controller profile changed. Read the settings again.',
    'Настройки геймпада изменились извне. Считайте их повторно перед применением.': 'Controller settings changed externally. Read them again before applying changes.',
    'Ошибка контрольной суммы ответа геймпада.': 'Controller response checksum error.',
    'Проверьте цвета: для LGHT v2 — 1–8 (для градиента минимум 2), для legacy — 1–5.': 'Check the colors: LGHT v2 allows 1–8 (at least 2 for a gradient), legacy allows 1–5.',
    'Нужны 1–10 кадров по 10 цветов; для дыхания — не более 5 цветных кадров.': 'Use 1–10 frames of 10 colors each; breathing allows at most 5 color frames.',
    'Обратное чтение не совпало с отправленными настройками. Считайте подсветку повторно.': 'Readback did not match the settings sent. Read lighting again.',
    'Геймпад не подтвердил сохранение подсветки.': 'The controller did not confirm saving lighting settings.',
    'Операция не поддерживается этой версией прошивки.': 'This operation is not supported by the firmware version.',
    'Предпросмотр не синхронизирован с геймпадом.': 'The preview is not synchronized with the controller.',
    'Геймпад используется другим приложением. Закройте его и повторите операцию.': 'The controller is in use by another application. Close it and retry.',
    'Геймпад вернул неизвестный формат данных.': 'The controller returned an unknown data format.',
    'Запись разрешения не поддерживается этой версией прошивки.': 'Changing this permission is not supported by the firmware version.',
    'Геймпад не подтвердил изменение доступа.': 'The controller did not confirm the access change.',
    'Не поддерживается формат настроек или нарушен диапазон значений.': 'The settings format is unsupported or a value is out of range.',
    'Обратное чтение не совпало. Считайте состояние заново; резервная копия сохранена.': 'Readback did not match. Read the controller state again; the backup has been saved.',
    'Формат настроек моторов этой прошивки пока не поддерживается. Профиль не изменён.': 'This firmware motor settings format is not supported yet. The profile was not changed.',
    'Обратное чтение настроек моторов не совпало. Повторите чтение; резервная копия сохранена.': 'Motor settings readback did not match. Read them again; the backup has been saved.',
    'Переключитесь в Native для проверки физических кнопок.': 'Switch to Native mode to test the physical buttons.',
    'Закройте Steam перед запуском тестера.': 'Close Steam before starting the tester.',
    'Vader 5 Pro недоступен через SDL. Проверьте подключение и разрешение сторонним приложениям.': 'Vader 5 Pro is unavailable through SDL. Check the connection and third-party access permission.',
    'Геймпад выбран, но поток ввода не появился. Разбудите его и повторите подключение.': 'The controller was selected, but no input stream appeared. Wake it and reconnect.',
    'Не удалось настроить Bluetooth-подключение.': 'Could not set up the Bluetooth connection.',
    'Контроллер занят другим приложением; операция не начата.': 'The controller is in use by another application; the operation did not start.',
    'Не подключён координатор операций.': 'The operation coordinator is unavailable.',
    'Стандартный черновик заменён данными снимка устройства.': 'The standard draft was replaced with the device snapshot.',
    'Черновик LTCF заменён данными снимка.': 'The LTCF draft was replaced with snapshot data.',
    'Черновик LTRX заменён данными снимка.': 'The LTRX draft was replaced with snapshot data.',
    'Черновик LANT заменён данными снимка.': 'The LANT draft was replaced with snapshot data.',
    'В черновик возвращён исходный снимок профиля 1 (пресет 1).': 'The original profile 1 snapshot (preset 1) was restored to the draft.',
    'Пресет загружен в черновик. Снимок устройства не изменён.': 'Preset loaded into the draft. The device snapshot was not changed.',
    'Чтение настроек активного профиля…': 'Reading active profile settings…',
    'Ошибка: неизвестный раздел настроек.': 'Error: unknown settings section.',
    'Запись настроек и проверка обратным чтением…': 'Writing settings and verifying by readback…',
    'Возврат исходных настроек и проверка обратным чтением…': 'Restoring original settings and verifying by readback…',
    'Чтение аппаратных настроек…': 'Reading hardware settings…',
    'Запись аппаратных настроек и проверка обратным чтением…': 'Writing hardware settings and verifying by readback…',
    'Чтение параметров моторов…': 'Reading motor settings…',
    'Запись настроек моторов и проверка обратным чтением…': 'Writing motor settings and verifying by readback…',
    'Тестовый импульс моторов…': 'Sending motor test pulse…',
    'Тестовый импульс четырёх моторов…': 'Sending four-motor test pulse…',
    'Триггеры, волна и заряд': 'Triggers, wave and charge',
    'LT и RT · волна A/B/X/Y · заряд по Mode на 2 с': 'LT and RT · A/B/X/Y wave · charge shown for 2 s with Mode',
    'Цвет должен быть в формате #rrggbb.': 'Color must be in #rrggbb format.',
    'Введите название от 1 до 64 символов.': 'Enter a name between 1 and 64 characters long.',
    'Ожидается файл расширенного черновика Vader5 Qt': 'Expected a Vader5 Qt advanced draft file.',
    'Неподдерживаемая версия файла черновика': 'Unsupported draft file version.',
    'Файл локальных пресетов ещё не загружен.': 'The local preset file has not been loaded yet.',
    'Пресет не найден в загруженном файле.': 'The preset was not found in the loaded file.',
    'Укажите имя пресета.': 'Enter a preset name.',
    'Укажите путь для сохранения расширенного черновика.': 'Choose a path for saving the advanced draft.',
    'Укажите путь к файлу расширенного черновика.': 'Choose the advanced draft file path.',
    'Неизвестный режим подсветки.': 'Unknown lighting mode.',
    'Неизвестный эффект подсветки.': 'Unknown lighting effect.',
    'Яркость должна быть числом 0–100.': 'Brightness must be a number from 0 to 100.',
    'Скорость/период должна быть числом 0–255.': 'Speed/period must be a number from 0 to 255.',
    'Неизвестный тип перехода.': 'Unknown transition type.',
    'Нет такого цвета палитры.': 'Palette color not found.',
    'Для LGHT v2 доступно не более 8 цветов.': 'LGHT v2 allows at most 8 colors.',
    'Достигнут минимум цветов для выбранного эффекта.': 'The minimum number of colors for this effect has been reached.',
    'Нет такого кадра или канала.': 'Frame or channel not found.',
    'Нельзя удалить единственный кадр.': 'The only frame cannot be deleted.',
    'Пресет не найден.': 'Preset not found.',
    'Неизвестный источник предпросмотра.': 'Unknown preview source.',
    'Штатная подсветка': 'Stock lighting',
    'Поканальная анимация': 'Per-channel animation',
    'Нет исходной записи для безопасной записи.': 'The original record required for safe writing is unavailable.',
    'Сначала выполните явное чтение устройства кнопкой «Считать с устройства».': 'First read the controller using the “Read from controller” button.',
    'Сначала выполните явное чтение подсветки с устройства.': 'First read lighting from the controller.',
    'Сначала считайте базовую подсветку и реакции.': 'Read base lighting and reactions first.',
    'Неизвестная группа применения.': 'Unknown apply group.',
    'Путь к локальному файлу не указан.': 'No local file path was specified.',
    'Некорректный путь к файлу.': 'Invalid file path.',
    'Некорректная ссылка на локальный файл.': 'Invalid local file URL.',
    'Нужен обычный локальный файл, а не каталог или устройство.': 'Select a regular local file, not a directory or device.',
    'На Windows бинарник прошивальщика должен быть .exe.': 'On Windows, the flashing tool must be an .exe file.',
    'Выбранный бинарник пуст.': 'The selected executable is empty.',
    'Выбранный бинарник слишком большой.': 'The selected executable is too large.',
    'Бинарник не является исполняемым файлом (нужен chmod +x).': 'The file is not executable (chmod +x is required).',
    'Нет прав на выполнение выбранного бинарника.': 'The selected executable cannot be run due to permissions.',
    'Выбранный образ прошивки пуст.': 'The selected firmware image is empty.',
    'Цель должна быть main, rf или dongle.': 'The target must be main, rf or dongle.',
    'Не указан локальный образ прошивки.': 'No local firmware image was specified.',
    'Для прошивки Main на Linux нужен sudo, но утилита sudo не найдена.': 'Flashing Main on Linux requires sudo, but sudo was not found.',
    'Не найден видимый эмулятор терминала (x-terminal-emulator, gnome-terminal, konsole, xfce4-terminal, xterm и др.). Прошивка не запущена.': 'No visible terminal emulator was found (x-terminal-emulator, gnome-terminal, konsole, xfce4-terminal, xterm or similar). Flashing did not start.',
    'Поддерживаются только Linux и Windows.': 'Only Linux and Windows are supported.',
    'Пустая команда запуска терминала.': 'The terminal launch command is empty.',
    'Служебный компонент SI проверен. Выполните проверку без записи.': 'The SI service component was verified. Check the plan without writing.',
    'SI несовместим с выбранным Main; завершите SI первым.': 'SI is incompatible with the selected Main; complete SI first.',
    'План изменился перед записью.': 'The plan changed before writing.',
    'Дождитесь завершения текущей операции.': 'Wait for the current operation to finish.',
    'Бинарник или образ не выбран.': 'No executable or image was selected.',
    'Файл бинарника изменился после выбора. Выберите его заново.': 'The executable changed after selection. Select it again.',
    'Файл образа изменился после выбора. Выберите его заново.': 'The image file changed after selection. Select it again.',
    'Локальный бинарник не выбран.': 'No local executable was selected.',
    'Локальный образ не выбран.': 'No local image was selected.',
    'SI несовместим с Main 7.2; выберите групповой native план и завершите SI до Main.': 'SI is incompatible with Main 7.2; choose the multi-component plan and complete SI before Main.',
    'Непроверенный откат RF/приёмника заблокирован.': 'Unverified RF/receiver rollback was blocked.',
    'Не подтверждены проводное устройство и исходная версия Main.': 'The wired device and source Main version have not been verified.',
    'Нужны совместимые RF и SI. Используйте групповой native план.': 'Compatible RF and SI are required. Use the multi-component plan.',
    'Неподтверждённая версия Main: переход с 7.1 требует группового плана и локального манифеста.': 'Unconfirmed Main version: an upgrade from 7.1 requires the multi-component plan and a local manifest.',
    'Команда завершена без вывода.': 'The command finished without output.',
    'Операция отменена пользователем.': 'The operation was cancelled by the user.',
    'Не найден модуль перехода между версиями.': 'The version transition module was not found.',
    'Не найден терминал.': 'No terminal was found.',
    'Предварительные проверки не выполнены.': 'Preflight checks have not been completed.',
    'Прошивка не запущена': 'Flashing did not start',
    'Операция отменена до записи. Считайте версии снова.': 'The operation was cancelled before writing. Read versions again.',
    'Закройте Steam, игры и другие программы управления геймпадом. Считайте версии заново.': 'Close Steam, games and other controller management applications. Read versions again.',
    'Windows не обнаружила диск BR23 на исходном порту. Запись не началась; BR23 мог остаться активен. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.': 'Windows did not detect the BR23 disk on the original port. Programming did not begin; BR23 may still be active. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.',
    'SI: Linux не обнаружил интерфейс загрузчика. Запись не началась. После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.': 'SI: Linux did not detect the loader interface. Programming did not begin. After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.',
    'SI: исходная память или резервная копия не прошли проверку. Запись не началась. Не подбирайте другой образ вслепую. Сохраните журнал и проверьте состояние устройства.': 'SI: Source memory or backup verification failed. Programming did not begin. Do not choose another image blindly. Keep the log and check the device state.',
    'Операция отменена до записи. Считайте версии. Если SI осталась в BR23: После закрытия терминала отключите кабель, удерживайте Start 8 секунд. Если геймпад действительно выключился, подождите 20 секунд, затем включите, подключите USB и считайте версии. Если выключить не удаётся, устройство не определяется или SI показывает 0.0.0.1, прекратите попытки и сохраните журнал. Не повторяйте прошивку до восстановления штатной связи.': 'The operation was cancelled before writing. Read versions. If SI remains in BR23: After the terminal closes, unplug the cable and hold Start for 8 seconds. If the controller actually powers off, wait 20 seconds, then power it on, reconnect USB and read versions. If it does not power off, is not detected, or SI reports 0.0.0.1, stop and save the log. Do not retry flashing until normal communication is restored.',
})

# Structured messages with a dynamic detail (path, error, count, etc.). Match
# only known prefixes; do not globally replace parts of a filename or log.
_MESSAGE_PREFIXES = {
    'Не удалось считать устройство: ': 'Could not read the controller: ',
    'Ошибка: ': 'Error: ',
    'Ошибка ввода-вывода: ': 'I/O error: ',
    'Проверьте параметры: ': 'Check the parameters: ',
    'Не удалось получить общую блокировку контроллера: ': 'Could not acquire the controller lock: ',
    'Ошибка файла пресетов: ': 'Preset file error: ',
    'Не удалось сохранить пресет: ': 'Could not save preset: ',
    'Черновик сохранён в локальный файл пресетов: ': 'Draft saved to local preset file: ',
    'Не удалось сохранить расширенный черновик: ': 'Could not save advanced draft: ',
    'Расширенный черновик сохранён локально: ': 'Advanced draft saved locally: ',
    'Не удалось загрузить расширенный черновик: ': 'Could not load advanced draft: ',
    'Применение недоступно: ': 'Apply unavailable: ',
    'Параметры активного профиля · ': 'Active profile settings · ',
    'Некорректные данные черновика: ': 'Invalid draft data: ',
    'Не удалось открыть файл: ': 'Could not open file: ',
    'Некорректный JSON: ': 'Invalid JSON: ',
    'Стандартный черновик: ': 'Standard draft: ',
    'Не удалось открыть файл пресетов: ': 'Could not open preset file: ',
    'Файл пресетов не является корректным JSON: ': 'The preset file is not valid JSON: ',
    'Не удалось подготовить заводской эталон SI: ': 'Could not prepare factory SI reference: ',
    'Не удалось подготовить служебный компонент SI: ': 'Could not prepare SI service component: ',
    'Не удалось перезапустить приложение: ': 'Could not restart the application: ',
    'Не удалось подготовить проверенные копии: ': 'Could not prepare verified copies: ',
    'Терминал не запущен: ': 'Terminal did not start: ',
    'Файл недоступен: ': 'File unavailable: ',
    'Бинарник изменился или стал недоступен: ': 'Executable changed or became unavailable: ',
    'Образ изменился или стал недоступен: ': 'Image changed or became unavailable: ',
    'Бинарник не выбран: ': 'Executable not selected: ',
    'Выбран доверенный локальный бинарник: ': 'Trusted local executable selected: ',
    'Образ не выбран: ': 'Image not selected: ',
    'Выбран локальный образ: ': 'Local image selected: ',
    'Цель прошивки: ': 'Firmware target: ',
    'Выбрана цель ': 'Target selected: ',
    'Не удалось запустить бинарник: ': 'Could not start executable: ',
    'Прошивка не запущена: ': 'Flashing did not start: ',
    'Не удалось открыть терминал для прошивки: ': 'Could not open the terminal for flashing: ',
    'Операция не поддерживается этой версией прошивки. ': 'This operation is not supported by the firmware version. ',
    'Обратное чтение не совпало с отправленными настройками. Считайте подсветку повторно. ': 'Readback did not match the settings sent. Read lighting again. ',
}


import re as _re

_REPLACEMENTS = [
    ('LTCF (расширенная)', 'LTCF (extended)'),
    ('LGHT (штатная)', 'LGHT (stock)'),
    ('LANT (кадры)', 'LANT (frames)'),
    ('LGHT v2 прочитан; владелец по solid не определяется.',
     'LGHT v2 read; solid mode does not determine the owner.'),
    (_re.compile(r'^XMUL переменной длины: (\d+) байт \(без проверки фиксированного размера\)\.$'),
     r'XMUL variable length: \1 bytes (no fixed size check).'),
    (_re.compile(r'^LTCF v2: фон (\d+)/10 каналов, точка (\d+)%, заряд (.+)$'),
     r'LTCF v2: background \1/10 channels, dot \2%, charge \3'),
    (_re.compile(r'^LTRX v1: активных слотов (\d+) из 8(.*)$'),
     r'LTRX v1: active slots \1 of 8\2'),
    ('(активирует LTCF)', '(activates LTCF)'),
    (_re.compile(r'^LSTA v1: владелец (.+); dirty (\d); flags (0x[0-9a-f]+)(.*)$'),
     r'LSTA v1: owner \1; dirty \2; flags \3\4'),
    (_re.compile(r'^Владелец: (.+) · version (\d+) · dirty: (да|нет) · ошибка сохранения: (да|нет) · расширения: (да|нет) · flags (0x[0-9a-f]+)$'),
     r'Owner: \1 · version \2 · dirty: \3 · save error: \4 · extensions: \5 · flags \6'),
    (_re.compile(r'^Владелец: (.+) · version (\d+) · dirty: (да|нет) · ошибка сохранения: (да|нет) · flags (0x[0-9a-f]+)$'),
     r'Owner: \1 · version \2 · dirty: \3 · save error: \4 · flags \5'),
    ('LSTA (kind 11) отсутствует или не прочитана; владелец не угадывается на старых прошивках.',
     'LSTA (kind 11) is absent or not read; the owner is not guessed on older firmware.'),
]
_REPLACEMENTS = [
    (_re.compile(r'^Общие настройки: проверено (\d+)/(\d+)\.'), r'Global settings: verified \1/\2.'),
    ('Запись не подтверждена. Считайте устройство заново.', 'Write was not confirmed. Read the controller again.'),
    ('LSTA не прочитана после A7; сохранение не подтверждено.', 'LSTA was not read after A7; persistence was not confirmed.'),
    ('LSTA после A7: владелец, dirty или ошибка сохранения не подтверждены.', 'LSTA after A7: owner, dirty status or save status did not verify.'),
    ('Терминал завершён (код ', 'Terminal completed (exit code '),
    ('Считайте устройство и проверьте состояние.', 'Read the controller and verify its state.'),
    *[(pattern, repl) for pattern, repl in _REPLACEMENTS],
]


# Presentation aliases for legacy status/log identifiers. Keep the actual
# backend actions, CLI arguments and technical journal untouched.
_FIRMWARE_STATUS_LABELS = {
    'Native Go CLI: выполняется проверка…': 'Выполняется проверка…',
    'Native CLI проверка не пройдена.': 'Проверка не пройдена.',
    'Состояние считано native CLI.': 'Версии устройства считаны.',
    'Нужен встроенный закреплённый native Go CLI.': 'Требуется проверенный встроенный инструмент обновления.',
    'Сначала успешно выполните verify для выбранного образа и цели.': 'Сначала успешно проверьте образ для выбранной цели.',
    'Сначала успешно выполните dry run для выбранного бинарника, образа и цели.': 'Сначала успешно проверьте план без записи для выбранного инструмента, образа и цели.',
    'inspect завершён успешно.': 'Считывание версий завершено.',
    'verify завершён успешно. Образ прошёл офлайн-проверку; теперь выполните dry run.': 'Образ прошёл проверку без связи с устройством. Теперь проверьте план без записи.',
    'dry run завершён успешно. Проверьте план; реальная прошивка возможна только через видимый терминал с родным подтверждением CLI.': 'План проверен без записи. Реальная запись возможна только через видимый терминал с отдельным подтверждением.',
    'dry run завершён успешно. Проверьте план; реальная прошивка возможна только через видимый терминал с родным подтверждением CLI. Сначала также успешно выполните verify.': 'План проверен без записи. Реальная запись возможна только через видимый терминал с отдельным подтверждением. Также сначала успешно проверьте образ.',
    'inspect: выполняется асинхронно…': 'Считывание…',
    'verify: выполняется асинхронно…': 'Проверка…',
    'dry run: выполняется асинхронно…': 'Проверка…',
}


def translate(text, language='ru'):
    if not isinstance(text, str):
        return text
    text = _FIRMWARE_STATUS_LABELS.get(text, text)
    if language != 'en':
        return text
    direct = RU_EN.get(text)
    if direct is not None:
        return direct
    for prefix, english in _MESSAGE_PREFIXES.items():
        if text.startswith(prefix):
            detail = text[len(prefix):]
            return english + translate(detail, language)
    result = text
    for pattern, repl in _REPLACEMENTS:
        if hasattr(pattern, 'sub'):
            result = pattern.sub(repl, result)
        else:
            result = result.replace(pattern, repl)
    if result != text:
        # Translate any Russian labels embedded in a composed sentence.
        for ru, en in RU_EN.items():
            if len(ru) > 3 and ru in result:
                result = result.replace(ru, en)
        result = result.replace('да', 'yes').replace('нет', 'no')
    return result


class I18n(QObject):
    languageChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = 'ru'

    @Property(str, notify=languageChanged)
    def language(self):
        return self._language

    @Slot(str)
    def setLanguage(self, language):
        value = 'en' if language == 'en' else 'ru'
        if value != self._language:
            self._language = value
            self.languageChanged.emit()

    @Slot(str, str, result=str)
    def tr(self, text, language='ru'):
        return translate(text, language)
