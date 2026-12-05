"""Compte de l'utilisateur connecté."""

from fastapi import APIRouter

from orientai.api.dependencies import CurrentUserDep, SessionDep
from orientai.domain.users.schemas import PreferencesUpdate, UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def read_me(user: CurrentUserDep) -> UserRead:
    return UserRead.model_validate(user)


@router.patch("/me/preferences")
async def update_preferences(
    data: PreferencesUpdate, user: CurrentUserDep, session: SessionDep
) -> UserRead:
    if data.email_notifications is not None:
        user.email_notifications = data.email_notifications
    await session.commit()
    return UserRead.model_validate(user)
