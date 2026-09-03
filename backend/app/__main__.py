"""Allow ``python -m app`` from the backend directory."""
from app.desktop import main

if __name__ == "__main__":
    raise SystemExit(main())
