import argparse
import getpass
import time

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import password_hash
from app.database.connection import make_engine
from app.database.models import User


DEMO_EMAIL = "demo@moneytrace-demo.org"
DEMO_PASSWORD = "MoneyTrace-Demo-2026"


def main():
    parser = argparse.ArgumentParser(description="Create a local MoneyTrace AI user.")
    parser.add_argument("--admin-email", type=TypeAdapter(EmailStr).validate_python)
    args = parser.parse_args()
    email = (args.admin_email or DEMO_EMAIL).casefold()
    engine = make_engine(Settings().database_url)
    try:
        with Session(engine) as session:
            if session.scalar(select(User.id).where(User.email == email)) is not None:
                print(f"An account for {email} already exists.")
                return
            secret = getpass.getpass("Administrator password: ") if args.admin_email else DEMO_PASSWORD
            if not 12 <= len(secret) <= 128:
                parser.error("Password must be between 12 and 128 characters.")
            session.add(User(
                name="Local Administrator" if args.admin_email else "Demo Investigator",
                email=email,
                password_hash=password_hash.hash(secret),
                role="administrator" if args.admin_email else "demo",
                created_at=int(time.time()),
            ))
            session.commit()
            print(f"Created {email}.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
