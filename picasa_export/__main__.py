"""Allow ``python -m picasa_export``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
