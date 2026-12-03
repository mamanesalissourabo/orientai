"""Compte de l'utilisateur connecté."""

from fastapi import APIRouter

from orientai.api.dependencies import CurrentUserDep
from orientai.domain.users.schemas import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def read_me(user: CurrentUserDep) -> UserRead:
    return UserRead.model_validate(user)
