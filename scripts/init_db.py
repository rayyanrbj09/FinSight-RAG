"""Apply the configured Alembic migrations to the database."""

from pathlib import Path

from alembic import command
from alembic.config import Config


def main() -> None:
    config_path = Path(__file__).resolve().parent.parent / "alembic.ini"
    command.upgrade(Config(str(config_path)), "head")
    print("Database migrations applied.")


if __name__ == "__main__":
    main()
