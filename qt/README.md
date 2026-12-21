# Vader5 Control · Qt Quick

[Запуск из исходников](../START-RU.md) · [Установка и совместимость](../README.md)

Интерфейс находится в `qml/`, модель черновиков и мост Qt в `vader5qt/`. Модуль `compat.py` подключает протоколы из `../gui/` без GTK. Именованные пресеты хранятся в каталоге `vader5-control/lighting` внутри XDG_CONFIG_HOME или APPDATA.

Для проверки из корня проекта в активированном окружении выполните

```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software PYTHONPATH=qt python -B -m unittest discover -s qt/tests
python -B -m unittest discover -s gui/tests
(cd factory && PYTHONPATH=. python -B -m unittest discover -s tests)
```
