from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.models.schemas import MeResponse, UserSettingsUpdate
from app.services.profile_service import get_me, update_settings

router = APIRouter(tags=["me"])


@router.get("/me", response_model=MeResponse)
def read_me(user: AuthenticatedUser = Depends(get_current_user)) -> MeResponse:
    return get_me(user)


@router.patch("/me/settings", response_model=MeResponse)
def patch_settings(
    payload: UserSettingsUpdate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> MeResponse:
    return update_settings(user, payload)
