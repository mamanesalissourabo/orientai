"""Relation parent-bachelier : demandes d'accès, décisions, consultation du profil."""

import uuid

from fastapi import APIRouter, status

from orientai.api.dependencies import FamilyServiceDep, ParentDep, ProfileServiceDep, StudentDep
from orientai.domain.family.schemas import (
    AccessRequest,
    AccessRequestAck,
    LinkForParent,
    LinkForStudent,
)
from orientai.domain.family.service import for_parent, for_student
from orientai.domain.profiles.schemas import StudentProfileRead
from orientai.domain.profiles.service import to_read

router = APIRouter(prefix="/family", tags=["family"])


# --- Parent -------------------------------------------------------------------


@router.post("/requests", status_code=status.HTTP_202_ACCEPTED)
async def request_access(
    data: AccessRequest, parent: ParentDep, family: FamilyServiceDep
) -> AccessRequestAck:
    await family.request_access(parent, data.student_email)
    return AccessRequestAck()


@router.get("/children")
async def list_my_children(parent: ParentDep, family: FamilyServiceDep) -> list[LinkForParent]:
    return [for_parent(link) for link in await family.links_of_parent(parent)]


@router.post("/children/{link_id}/withdraw")
async def withdraw(
    link_id: uuid.UUID, parent: ParentDep, family: FamilyServiceDep
) -> LinkForParent:
    return for_parent(await family.withdraw(parent, link_id))


@router.get("/children/{student_id}/profile")
async def read_child_profile(
    student_id: uuid.UUID,
    parent: ParentDep,
    family: FamilyServiceDep,
    profiles: ProfileServiceDep,
) -> StudentProfileRead:
    student = await family.accessible_student(parent, student_id)
    return to_read(await profiles.get_student(student.id))


# --- Bachelier ----------------------------------------------------------------


@router.get("/parents")
async def list_my_parents(student: StudentDep, family: FamilyServiceDep) -> list[LinkForStudent]:
    return [for_student(link) for link in await family.links_of_student(student)]


@router.post("/parents/{link_id}/accept")
async def accept(
    link_id: uuid.UUID, student: StudentDep, family: FamilyServiceDep
) -> LinkForStudent:
    return for_student(await family.respond(student, link_id, accept=True))


@router.post("/parents/{link_id}/refuse")
async def refuse(
    link_id: uuid.UUID, student: StudentDep, family: FamilyServiceDep
) -> LinkForStudent:
    return for_student(await family.respond(student, link_id, accept=False))


@router.post("/parents/{link_id}/revoke")
async def revoke(
    link_id: uuid.UUID, student: StudentDep, family: FamilyServiceDep
) -> LinkForStudent:
    return for_student(await family.revoke(student, link_id))
