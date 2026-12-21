"""Draft Russian/English CLI strings. Edit freely for wording changes."""
from __future__ import annotations

MESSAGES = {
    'ru': {
        'title': 'Vader 5 Pro: штатный переход на 7.2.2.8 (Main 7.2.2.8, SI/JL 3.6.0.5, RF 1.0.4.8, приёмник 0.4.8.5)',
        'warning': 'Закройте Steam, игры, Space Station и другие программы, использующие контроллер. Не отключайте USB во время обновления.',
        'kit_ok': 'Комплект проверен: все SHA-256 совпадают.',
        'kit_fail': 'Комплект не прошёл проверку:',
        'plan_controller': 'План контроллера (проводной USB): порядок SI -> RF -> Main',
        'plan_receiver': 'Отдельный план USB-приёмника (режим донгла):',
        'complete': 'Устройство уже соответствует целевым версиям; обновление не требуется.',
        'phase': 'Этап: {name} ({label})',
        'no_phases': 'Нет этапов для выполнения.',
        'confirm_controller': 'Выполнить переход контроллера? Введите YES для продолжения:',
        'confirm_receiver': 'Выполнить обновление приёмника? Введите YES для продолжения:',
        'cancelled': 'Отменено пользователем.',
        'success': 'Готово. Версии проверены после перезагрузки устройства.',
        'failed': 'Операция остановлена:',
        'dry_run': 'Пробный запуск: записи и переключения режимов не выполнялись.',
        'inspect': 'Текущее состояние устройства:',
        'receiver_separate': 'Приёмник обновляется отдельной командой update-receiver при подключённом донгле и включённом контроллере.',
    },
    'en': {
        'title': 'Vader 5 Pro factory transition to 7.2.2.8 (Main 7.2.2.8, SI/JL 3.6.0.5, RF 1.0.4.8, receiver 0.4.8.5)',
        'warning': 'Close Steam, games, Space Station and other controller software. Do not disconnect USB during an update.',
        'kit_ok': 'Kit verified: all SHA-256 hashes match.',
        'kit_fail': 'Kit verification failed:',
        'plan_controller': 'Controller plan (wired USB): SI -> RF -> Main order',
        'plan_receiver': 'Separate USB receiver plan (dongle mode):',
        'complete': 'The device already matches the target versions; no update is needed.',
        'phase': 'Phase: {name} ({label})',
        'no_phases': 'No phases to perform.',
        'confirm_controller': 'Run the controller transition? Type YES to continue:',
        'confirm_receiver': 'Run the receiver update? Type YES to continue:',
        'cancelled': 'Cancelled by user.',
        'success': 'Done. Versions verified after the restart.',
        'failed': 'Operation stopped:',
        'dry_run': 'Dry run: no writes or mode switches were performed.',
        'inspect': 'Current device state:',
        'receiver_separate': 'The receiver is updated by the separate update-receiver command with the dongle connected and the controller awake.',
    },
}


def detect_language():
    import locale
    try:
        value = locale.getlocale()[0] or ''
    except Exception:
        value = ''
    if not value:
        import os
        value = os.environ.get('LANG', '') or os.environ.get('LC_ALL', '')
    return 'ru' if str(value).lower().startswith('ru') else 'en'


def text(lang, key, **kwargs):
    value = MESSAGES.get(lang, MESSAGES['en']).get(key, key)
    return value.format(**kwargs) if kwargs else value
