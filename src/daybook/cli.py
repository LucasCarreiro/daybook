from __future__ import annotations

import os
import sys

from daybook import __version__
from daybook.config import ConfigError


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "daybook.settings")
    if args in (["--version"], ["-V"]):
        import django

        print(f"daybook {__version__} (Django {django.get_version()})")
        return 0
    from django.core.management import execute_from_command_line

    try:
        execute_from_command_line(["daybook", *args])
    except ConfigError as error:
        print(f"daybook: configuration error: {error}", file=sys.stderr)
        return 2
    return 0
