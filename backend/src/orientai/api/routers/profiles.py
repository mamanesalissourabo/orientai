"""Profil de l'utilisateur connecté (bachelier ou parent)."""

from fastapi import APIRouter

from orientai.api.dependencies import ParentDep, ProfileServiceDep, StudentDep
from orientai.domain.profiles.schemas import (
    ParentProfileRead,
    ParentProfileUpdate,
    SchoolResultIn,
    StudentProfileRead,
    StudentProfileUpdate,
)
from orientai.domain.profiles.service import to_read

router = APIRouter(prefix="/profiles/me", tags=["profiles"])


@router.get("/student")
async def read_student_profile(user: StudentDep, profiles: ProfileServiceDep) -> StudentProfileRead:
    return to_read(await profiles.get_student(user.id))


@router.patch("/student")
async def update_student_profile(
    data: StudentProfileUpdate, user: StudentDep, profiles: ProfileServiceDep
) -> StudentProfileRead:
    return to_read(await profiles.update_student(user.id, data))


@router.put("/student/results")
async def replace_school_results(
    results: list[SchoolResultIn], user: StudentDep, profiles: ProfileServiceDep
) -> StudentProfileRead:
    return to_read(await profiles.replace_results(user.id, results))


@router.get("/parent")
async def read_parent_profile(user: ParentDep, profiles: ProfileServiceDep) -> ParentProfileRead:
    return ParentProfileRead.model_validate(await profiles.get_parent(user.id))


@router.patch("/parent")
async def update_parent_profile(
    data: ParentProfileUpdate, user: ParentDep, profiles: ProfileServiceDep
) -> ParentProfileRead:
    return ParentProfileRead.model_validate(await profiles.update_parent(user.id, data))
