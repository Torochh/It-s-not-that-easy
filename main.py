#!/usr/bin/env python3
"""Entry point for 'It's Not That Easy' — Terminal Roguelike RPG."""

import argparse
import sys


def main() -> int:
    try:
        from game.ui import COLOR_MODES, run_app
    except ModuleNotFoundError as exc:
        if "_curses" in str(exc) or "curses" in str(exc):
            print(
                "Brak modułu 'curses' (na Windowsie nie jest wbudowany w Pythona).\n"
                "Zainstaluj go jedną komendą:\n"
                "    pip install windows-curses\n"
                "albo:\n"
                "    pip install -r requirements.txt\n"
                "Następnie uruchom ponownie: python main.py",
                file=sys.stderr,
            )
            return 1
        raise

    parser = argparse.ArgumentParser(description="It's Not That Easy — Terminal Roguelike RPG")
    parser.add_argument(
        "--colors",
        choices=COLOR_MODES,
        default="theme",
        help="Tryb kolorów: theme (motyw terminala), fixed (stała paleta 256), mono (bez kolorów).",
    )
    args = parser.parse_args()
    try:
        run_app(color_mode=args.colors)
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"Błąd uruchomienia gry: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
