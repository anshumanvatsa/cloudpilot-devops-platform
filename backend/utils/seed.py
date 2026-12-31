import logging
import secrets

from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import get_password_hash, verify_password
from models.user import User

logger = logging.getLogger(__name__)

MIN_ADMIN_PASSWORD_LENGTH = 12

# Passwords that earlier versions of this repository published. They stay in the
# git history, so no admin account may ever keep one of them.
PUBLISHED_PASSWORDS = ("admin123", "Admin@12345")


def _matches(password: str, password_hash: str) -> bool:
    try:
        return verify_password(password, password_hash)
    except ValueError:
        return False


def _configured_password() -> str | None:
    password = get_settings().admin_password
    if not password:
        logger.warning("ADMIN_PASSWORD is not set, so the admin password will not be created or changed.")
        return None
    if password in PUBLISHED_PASSWORDS or len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        logger.error(
            "ADMIN_PASSWORD was ignored: use at least %d characters and not a password from the repository.",
            MIN_ADMIN_PASSWORD_LENGTH,
        )
        return None
    return password


def seed_admin_user(db: Session) -> None:
    """Make the admin account match ADMIN_EMAIL and ADMIN_PASSWORD from the environment."""
    admin_email = get_settings().admin_email
    password = _configured_password()

    # Lock every admin account that still accepts a published password.
    for user in db.query(User).filter(User.role == "admin").all():
        if any(_matches(published, user.password_hash) for published in PUBLISHED_PASSWORDS):
            user.password_hash = get_password_hash(secrets.token_urlsafe(32))
            logger.warning("Locked admin account id=%s: it used a published password.", user.id)

    if password:
        admin = db.query(User).filter(User.email == admin_email).first()
        if admin is None:
            db.add(User(email=admin_email, password_hash=get_password_hash(password), role="admin"))
        else:
            if not _matches(password, admin.password_hash):
                admin.password_hash = get_password_hash(password)
            admin.role = "admin"

    db.commit()
