"""Punto de entrada del MVP de Control Parental."""

import argparse

import database as db
from enforcer import ParentalEnforcer


def main() -> None:
    parser = argparse.ArgumentParser(
        description="MVP en Python inspirado en HT Parental Controls."
    )
    parser.add_argument(
        "--monitor",
        action="store_true",
        help="Ejecuta solo el motor de vigilancia en segundo plano (sin GUI).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Modo simulación: no cierra procesos ni modifica el archivo hosts.",
    )
    args = parser.parse_args()

    db.init_db()

    if args.monitor:
        enforcer = ParentalEnforcer(dry_run=args.dry_run)
        try:
            enforcer.run_forever()
        except KeyboardInterrupt:
            enforcer.stop()
    else:
        from gui import launch_gui

        launch_gui(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
