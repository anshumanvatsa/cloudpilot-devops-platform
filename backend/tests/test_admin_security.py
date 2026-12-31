import os

os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from core.config import get_settings
from core.security import get_password_hash, verify_password
from db.base import Base
from models.user import User
from schemas.auth import RegisterRequest
from services.auth_service import AuthService
from utils.seed import seed_admin_user

EMAIL = "admin@cloudpilot.io"
STRONG = "a-long-test-only-password"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        yield session


@pytest.fixture
def configure(monkeypatch):
    def _set(password, email=EMAIL):
        monkeypatch.setattr(get_settings(), "admin_password", password)
        monkeypatch.setattr(get_settings(), "admin_email", email)

    return _set


def add_admin(db, password, email=EMAIL):
    db.add(User(email=email, password_hash=get_password_hash(password), role="admin"))
    db.commit()


def accepts(db, password, email=EMAIL):
    user = db.query(User).filter(User.email == email).one()
    return verify_password(password, user.password_hash)


@pytest.mark.parametrize("password", [None, "", "short", "admin123", "Admin@12345"])
def test_no_admin_without_a_safe_password(db, configure, password):
    configure(password)
    seed_admin_user(db)
    assert db.query(User).count() == 0


def test_creates_admin_from_environment(db, configure):
    configure(STRONG)
    seed_admin_user(db)
    assert accepts(db, STRONG)


@pytest.mark.parametrize("published", ["admin123", "Admin@12345"])
def test_published_password_is_locked_even_when_unconfigured(db, configure, published):
    add_admin(db, published)
    configure(None)
    seed_admin_user(db)
    assert not accepts(db, published)


def test_published_password_is_replaced(db, configure):
    add_admin(db, "admin123")
    configure(STRONG)
    seed_admin_user(db)
    assert accepts(db, STRONG) and not accepts(db, "admin123")


def test_old_admin_is_locked_when_email_changes(db, configure):
    add_admin(db, "admin123")
    configure(STRONG, email="owner@example.com")
    seed_admin_user(db)
    assert not accepts(db, "admin123")
    assert accepts(db, STRONG, "owner@example.com")


def test_unset_password_keeps_a_private_one(db, configure):
    add_admin(db, STRONG)
    configure(None)
    seed_admin_user(db)
    assert accepts(db, STRONG)


def test_register_cannot_choose_admin(db):
    payload = RegisterRequest.model_validate({"email": "x@example.com", "password": "pw", "role": "admin"})
    assert AuthService.register(payload, db).role == "user"
