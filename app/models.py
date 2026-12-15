from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    progress_items = db.relationship(
        "CaseProgress",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        # Явно используем pbkdf2:sha256 — он работает на любом Python/OpenSSL.
        self.password_hash = generate_password_hash(
            password, method="pbkdf2:sha256"
        )

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class CaseProgress(db.Model):
    __tablename__ = "case_progress"
    __table_args__ = (
        db.UniqueConstraint("user_id", "case_id", name="uq_user_case"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    case_id = db.Column(db.String(32), nullable=False)

    studied = db.Column(db.JSON, default=list, nullable=False)
    checks = db.Column(db.JSON, default=list, nullable=False)
    comparisons = db.Column(db.JSON, default=list, nullable=False)
    search_done = db.Column(db.Boolean, default=False, nullable=False)
    search_found = db.Column(db.String(32), nullable=True)
    last_accusation = db.Column(db.JSON, nullable=True)
    result_data = db.Column(db.JSON, nullable=True)

    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = db.relationship("User", back_populates="progress_items")