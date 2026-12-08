#!/usr/bin/env python

import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "netmap.settings.dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as error:
        raise ImportError(
            "Django не найден. Запусти start.bat"
        ) from error
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()