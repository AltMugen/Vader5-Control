"""Visible terminal for explicit factory transitions. Never runs at startup."""
import sys
from pathlib import Path
from vader5_factory_updater.cli import main


def menu(binary="", image=""):
    print("Vader 5 Pro")
    print("Переход на 7.2.2.8 требует SI 3.6.0.5 и RF 1.0.4.8.")
    print("Откат меняет только Main. Сохраните настройки заранее.")
    print("Оставьте один геймпад на кабеле и закройте Steam и тестер.")
    print("1   Проверить комплект")
    print("2   Скачать и проверить официальный комплект Flydigi")
    print("3   План обновления до 7.2.2.8 без записи")
    print("4   Обновить до 7.2.2.8 с подтверждением")
    print("5   План возврата Main 7.1.5.4 без записи")
    print("6   Вернуть Main 7.1.5.4 с подтверждением прошивальщика")
    print("Enter   Выход")
    choice = input("> ").strip()
    actions = {"1":["verify-kit"], "2":["fetch-kit"],
               "3":["update-controller","--dry-run"],"4":["update-controller"]}
    if choice in ("5","6"):
        if not binary or not image:
            print("В Qt выберите локальный прошивальщик и официальный образ Main 7.1.5.4.")
            return 1
        args = ["rollback-main","--flasher",binary,"--image",image]
        if choice == "6":
            args.append("--write")
    elif choice in actions:
        args = actions[choice]
    else:
        return 0
    return main(args)


if __name__ == "__main__":
    try:
        raise SystemExit(menu(*sys.argv[1:]))
    except Exception as exc:
        print("Операция остановлена.", exc)
        raise SystemExit(1)
    finally:
        input("Enter для закрытия ")
