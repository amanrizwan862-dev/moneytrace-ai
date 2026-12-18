import time

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.agents.provider import provider_state
from app.analysis.contracts import DetectionConfig
from app.api.routes.auth import current_user, database, require_same_origin
from app.database.models import AuditLog, DatasetPreference, User, UserSettings


router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def settings(request: Request, user: User = Depends(current_user), session: Session = Depends(database)):
    stored = session.get(UserSettings, user.id)
    selection = session.get(DatasetPreference, user.id)
    return {
        "profile": {"name": user.name, "email": user.email, "role": user.role},
        "provider": provider_state(request.app.state.settings),
        "selected_id": selection.dataset_id if selection else None,
        "detection": stored.detection if stored else DetectionConfig().model_dump(),
    }


@router.put("/detection", dependencies=[Depends(require_same_origin)])
def save_detection(payload: DetectionConfig, user: User = Depends(current_user), session: Session = Depends(database)):
    stored = session.get(UserSettings, user.id)
    if stored:
        stored.detection = payload.model_dump()
    else:
        session.add(UserSettings(user_id=user.id, detection=payload.model_dump()))
    session.add(AuditLog(user_id=user.id, action="update_detection_settings", timestamp=int(time.time())))
    session.commit()
    return payload
