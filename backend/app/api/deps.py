from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token, verify_admin_key
from app.database.base import utc_now
from app.database.session import get_db
from app.models.core_models import Installation


def get_current_installation(
    x_install_token: str | None = Header(default=None, alias="X-Install-Token"),
    db: Session = Depends(get_db),
) -> Installation:
    """Resolve anonymous installation identity from X-Install-Token header."""
    if not x_install_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Install-Token header. Register an anonymous installation first.",
        )
    token_hash = hash_token(x_install_token.strip())
    inst = db.execute(
        select(Installation).where(
            Installation.install_token_hash == token_hash,
            Installation.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if not inst:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or deleted installation token.",
        )
    inst.last_seen_at = utc_now()
    db.commit()
    return inst


def get_optional_installation(
    x_install_token: str | None = Header(default=None, alias="X-Install-Token"),
    db: Session = Depends(get_db),
) -> Installation | None:
    if not x_install_token:
        return None
    token_hash = hash_token(x_install_token.strip())
    return db.execute(
        select(Installation).where(
            Installation.install_token_hash == token_hash,
            Installation.is_active.is_(True),
        )
    ).scalar_one_or_none()


def require_admin(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> str:
    """Guard admin-only endpoints (never exposed in the public mobile app)."""
    if not verify_admin_key(x_admin_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator authorization required.",
        )
    return "admin_api_key"
