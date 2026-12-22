from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_installation
from app.core.security import (
    generate_install_token,
    generate_recovery_code,
    hash_token,
)
from app.database.base import utc_now
from app.database.session import get_db
from app.models.core_models import (
    Installation,
    RecoveryRecord,
    Tracker,
    UserPreference,
)
from app.models.engagement_models import Reminder, SavedNotice
from app.schemas.common import (
    ApiResponse,
    InstallationRegisterRequest,
    InstallationRegisterResponse,
    PreferencesResponse,
    PreferencesUpdateRequest,
    RecoveryRestoreRequest,
)

router = APIRouter(prefix="/installations", tags=["Installations & Preferences"])


@router.post("/register", response_model=ApiResponse[InstallationRegisterResponse])
def register_installation(
    payload: InstallationRegisterRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[InstallationRegisterResponse]:
    """Create an anonymous installation without requiring login, phone, or email."""
    raw_token = generate_install_token()
    inst = Installation(
        install_token_hash=hash_token(raw_token),
        device_platform=payload.device_platform,
        app_version=payload.app_version,
        last_seen_at=utc_now(),
    )
    db.add(inst)
    db.flush()

    lang = payload.language if payload.language in {"hi", "en", "bho"} else "hi"
    pref = UserPreference(installation_id=inst.id, language=lang)
    db.add(pref)
    db.commit()

    return ApiResponse(
        message="Anonymous installation registered.",
        data=InstallationRegisterResponse(
            installation_id=inst.id,
            install_token=raw_token,
            language=lang,
            onboarding_completed=False,
        ),
    )


@router.get("/preferences", response_model=ApiResponse[PreferencesResponse])
def get_preferences(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[PreferencesResponse]:
    pref = db.execute(
        select(UserPreference).where(UserPreference.installation_id == inst.id)
    ).scalar_one_or_none()
    if not pref:
        pref = UserPreference(installation_id=inst.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return ApiResponse(data=PreferencesResponse.model_validate(pref))


@router.patch("/preferences", response_model=ApiResponse[PreferencesResponse])
def update_preferences(
    payload: PreferencesUpdateRequest,
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[PreferencesResponse]:
    pref = db.execute(
        select(UserPreference).where(UserPreference.installation_id == inst.id)
    ).scalar_one_or_none()
    if not pref:
        pref = UserPreference(installation_id=inst.id)
        db.add(pref)
        db.flush()

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if k == "language" and v not in {"hi", "en", "bho"}:
            continue
        setattr(pref, k, v)
    db.commit()
    db.refresh(pref)
    return ApiResponse(
        message="Preferences updated.",
        data=PreferencesResponse.model_validate(pref),
    )


@router.post("/recovery-code", response_model=ApiResponse[dict])
def create_recovery_code(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Generate a user-controlled recovery code (shown only once)."""
    code = generate_recovery_code()
    # Deactivate old active codes for cleaner security
    old_records = list(
        db.execute(
            select(RecoveryRecord).where(
                RecoveryRecord.installation_id == inst.id,
                RecoveryRecord.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    for rec in old_records:
        rec.is_active = False

    db.add(
        RecoveryRecord(
            installation_id=inst.id,
            recovery_code_hash=hash_token(code.upper()),
            is_active=True,
        )
    )
    db.commit()
    return ApiResponse(
        message="Save this recovery code safely. It is shown only once.",
        data={
            "recovery_code": code,
            "note": "Keep this code safe to restore your trackers if you reinstall or change phones.",
        },
    )


@router.post("/recover", response_model=ApiResponse[InstallationRegisterResponse])
def recover_installation(
    payload: RecoveryRestoreRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[InstallationRegisterResponse]:
    """Restore access to an anonymous installation using its recovery code and rotate token."""
    code_hash = hash_token(payload.recovery_code.strip().upper())
    rec = db.execute(
        select(RecoveryRecord).where(
            RecoveryRecord.recovery_code_hash == code_hash,
            RecoveryRecord.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recovery code not found or already inactive.",
        )

    inst = db.get(Installation, rec.installation_id)
    if not inst or not inst.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated installation is no longer active.",
        )

    new_token = generate_install_token()
    inst.install_token_hash = hash_token(new_token)
    inst.last_seen_at = utc_now()
    rec.last_used_at = utc_now()
    db.commit()

    pref = db.execute(
        select(UserPreference).where(UserPreference.installation_id == inst.id)
    ).scalar_one_or_none()
    return ApiResponse(
        message="Installation recovered successfully.",
        data=InstallationRegisterResponse(
            installation_id=inst.id,
            install_token=new_token,
            language=pref.language if pref else "hi",
            onboarding_completed=pref.onboarding_completed if pref else False,
        ),
    )


@router.get("/backup", response_model=ApiResponse[dict])
def export_backup(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Export user-controlled portable JSON backup (excludes secrets & internal tokens)."""
    pref = db.execute(
        select(UserPreference).where(UserPreference.installation_id == inst.id)
    ).scalar_one_or_none()
    trackers = list(
        db.execute(
            select(Tracker).where(
                Tracker.installation_id == inst.id,
                Tracker.is_deleted.is_(False),
            )
        )
        .scalars()
        .all()
    )
    saved = list(
        db.execute(select(SavedNotice).where(SavedNotice.installation_id == inst.id)).scalars().all()
    )
    reminders = list(
        db.execute(select(Reminder).where(Reminder.installation_id == inst.id)).scalars().all()
    )
    return ApiResponse(
        message="Backup exported.",
        data={
            "schema_version": "1.0",
            "exported_at": utc_now().isoformat(),
            "preferences": PreferencesResponse.model_validate(pref).model_dump() if pref else None,
            "trackers": [
                {
                    "name": t.name,
                    "source_url": t.source.url,
                    "category": t.category,
                    "keywords": t.keywords,
                    "check_interval_minutes": t.check_interval_minutes,
                    "is_paused": t.is_paused,
                }
                for t in trackers
            ],
            "saved_notice_ids": [s.notice_id for s in saved],
            "reminders": [
                {
                    "title": r.title,
                    "event_type": r.event_type,
                    "event_date": r.event_date.isoformat(),
                    "offset_days": r.offset_days,
                }
                for r in reminders
            ],
        },
    )


@router.delete("/me", response_model=ApiResponse[dict])
def delete_installation_data(
    inst: Installation = Depends(get_current_installation),
    db: Session = Depends(get_db),
) -> ApiResponse[dict]:
    """Permanently delete this anonymous installation, its trackers, reminders, and notifications."""
    inst_id = inst.id
    db.delete(inst)
    db.commit()
    return ApiResponse(
        message="All installation data, trackers, reminders, and preferences have been deleted.",
        data={"deleted_installation_id": inst_id},
    )
