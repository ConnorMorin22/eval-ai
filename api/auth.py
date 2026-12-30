"""Secret links. The token identifies both the project and the role."""

import hashlib
import secrets
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, Header
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from api.db import Project, get_session, now
from api.errors import ApiError

Role = Literal["fde", "expert"]


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class Access:
    project: Project
    role: Role


def get_access(
    session: Annotated[Session, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
) -> Access:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and token:
        digest = hash_token(token.strip())
        project = session.scalar(
            select(Project).where(
                or_(Project.fde_token_hash == digest, Project.expert_token_hash == digest),
                Project.expires_at > now(),
            )
        )
        if project:
            return Access(project, "fde" if project.fde_token_hash == digest else "expert")
    raise ApiError(401, "invalid_token", "This link is not valid or has expired.")


AnyRole = Annotated[Access, Depends(get_access)]


def require_fde(access: AnyRole) -> Access:
    if access.role != "fde":
        raise ApiError(403, "wrong_role", "This action needs the FDE link.")
    return access


FdeOnly = Annotated[Access, Depends(require_fde)]
