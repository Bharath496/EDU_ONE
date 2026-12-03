"""One-time bootstrap for the first EDU_ONE Platform Owner.

Run only after applying migrations. No default password is created or printed.
"""
from __future__ import annotations

import getpass
import os
import sys

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from database import get_engine
from models import PlatformOwner
from security import hash_password, PASSWORD_POLICY_MESSAGE


def main() -> int:
    if os.getenv("PLATFORM_BOOTSTRAP_CONFIRM") != "YES":
        print("Set PLATFORM_BOOTSTRAP_CONFIRM=YES to confirm one-time platform owner bootstrap.", file=sys.stderr)
        return 2

    email = os.getenv("PLATFORM_OWNER_EMAIL", "k.bharath6474@gmail.com").strip().lower()
    name = os.getenv("PLATFORM_OWNER_NAME", "Bharath").strip()
    title = os.getenv("PLATFORM_OWNER_TITLE", "Authorizer").strip()
    password = os.getenv("PLATFORM_OWNER_PASSWORD", "")
    if not password:
        try:
            password = getpass.getpass("Set a new Platform Owner password (input hidden): ")
            confirmation = getpass.getpass("Confirm the Platform Owner password: ")
        except (EOFError, KeyboardInterrupt):
            print("Password entry cancelled.", file=sys.stderr)
            return 2
        if password != confirmation:
            print("The passwords do not match.", file=sys.stderr)
            return 2

    if not email or not name or not title:
        print("PLATFORM_OWNER_EMAIL, PLATFORM_OWNER_NAME and PLATFORM_OWNER_TITLE are required.", file=sys.stderr)
        return 2
    try:
        password_hash = hash_password(password)
    except ValueError:
        print(PASSWORD_POLICY_MESSAGE, file=sys.stderr)
        return 2

    with Session(get_engine()) as db:
        existing_count = db.scalar(select(func.count()).select_from(PlatformOwner)) or 0
        if existing_count:
            print("Platform owner bootstrap is disabled because a platform owner already exists.", file=sys.stderr)
            return 3
        if db.scalar(select(PlatformOwner.id).where(PlatformOwner.email == email)):
            print("A platform owner with this email already exists.", file=sys.stderr)
            return 3
        owner = PlatformOwner(
            email=email,
            full_name=name,
            display_title=title,
            password_hash=password_hash,
            is_active=True,
            is_locked=False,
        )
        db.add(owner)
        db.commit()
        print(f"Platform Owner account created for {email}. The password was not displayed.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
