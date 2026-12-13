import sys

from app.db.session import SessionLocal
from app.services.seed_service import seed_database


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "seed"
    reset = cmd == "reset"
    with SessionLocal() as db:
        result = seed_database(db, reset=reset)
        print(f"CareLoop seed CLI ({cmd}): {result}")


if __name__ == "__main__":
    main()
