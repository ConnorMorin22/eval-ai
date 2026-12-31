import logging
from datetime import timedelta
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from api.auth import AnyRole, FdeOnly, hash_token, new_token
from api.claims_example import load_example
from api.config import settings
from api.db import CalibrationRun, FrameworkVersion, Project, get_session, now
from api.errors import ApiError
from api.export import build_files, build_zip
from evalkit.models import Framework

log = logging.getLogger("api")
app = FastAPI(title="Eval AI")
Db = Annotated[Session, Depends(get_session)]


def error_response(status: int, code: str, message: str, details: dict | None = None):
    body = {"error": {"code": code, "message": message, "details": details or {}}}
    return JSONResponse(body, status_code=status)


@app.exception_handler(ApiError)
def on_api_error(_: Request, error: ApiError):
    return error_response(error.status, error.code, error.message, error.details)


@app.exception_handler(RequestValidationError)
def on_invalid(_: Request, error: RequestValidationError):
    fields = [{"field": ".".join(map(str, e["loc"][1:])), "problem": e["msg"]} for e in error.errors()]
    return error_response(422, "validation_failed", "Some values are not valid.", {"fields": fields})


@app.exception_handler(HTTPException)
def on_http_error(_: Request, error: HTTPException):
    code = "not_found" if error.status_code == 404 else "request_failed"
    return error_response(error.status_code, code, str(error.detail))


@app.exception_handler(Exception)
def on_crash(_: Request, error: Exception):
    log.exception("Unhandled error", exc_info=error)
    return error_response(500, "internal_error", "Something went wrong on our side.")


class NewProject(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    demo: Literal["fresh", "completed"] | None = None


@app.post("/api/projects", status_code=201)
def create_project(body: NewProject, db: Db) -> dict[str, Any]:
    if body.demo == "fresh":
        raise ApiError(422, "validation_failed", "The fresh demo is not available yet.")
    fde, expert = new_token(), new_token()
    project = Project(
        name=body.name,
        state="ready" if body.demo == "completed" else "setup",
        demo_kind=body.demo,
        fde_token_hash=hash_token(fde),
        expert_token_hash=hash_token(expert),
        expires_at=now() + timedelta(days=settings.retention_days),
    )
    db.add(project)
    db.flush()
    if body.demo == "completed":
        example = load_example()
        version = FrameworkVersion(
            project_id=project.id,
            number=1,
            status="approved",
            content=example.framework.model_dump(mode="json"),
            approved_at=now(),
        )
        db.add(version)
        db.flush()
        if example.calibration:
            db.add(CalibrationRun(version_id=version.id, results=example.calibration))
    db.commit()
    return {
        "project_id": project.id,
        "fde_url": f"{settings.web_base_url}/f#{fde}",
        "expert_url": f"{settings.web_base_url}/e#{expert}",
        "expires_at": project.expires_at,
    }


@app.get("/api/project")
def get_project(access: AnyRole) -> dict[str, Any]:
    p = access.project
    return {
        "name": p.name,
        "role": access.role,
        "state": p.state,
        "expires_at": p.expires_at,
        "progress": {"questions_asked": 0, "questions_max": 10, "judged": 0, "samples_total": 12},
        "job": None,
    }


@app.post("/api/project/expert-link")
def replace_expert_link(access: FdeOnly, db: Db) -> dict[str, str]:
    token = new_token()
    access.project.expert_token_hash = hash_token(token)
    db.commit()
    return {"expert_url": f"{settings.web_base_url}/e#{token}"}


def approved_version(db: Session, project: Project, number: int | None) -> FrameworkVersion:
    query = select(FrameworkVersion).where(
        FrameworkVersion.project_id == project.id, FrameworkVersion.status == "approved"
    )
    if number is not None:
        query = query.where(FrameworkVersion.number == number)
    version = db.scalar(query.order_by(FrameworkVersion.number.desc()).limit(1))
    if version is None:
        raise ApiError(404, "not_found", "There is no approved framework version to show.")
    return version


def latest_calibration(db: Session, version: FrameworkVersion) -> dict | None:
    return db.scalar(
        select(CalibrationRun.results)
        .where(CalibrationRun.version_id == version.id)
        .order_by(CalibrationRun.created_at.desc())
        .limit(1)
    )


@app.get("/api/framework")
def get_framework(access: FdeOnly, db: Db, version: int | None = None) -> dict[str, Any]:
    found = approved_version(db, access.project, version)
    return {
        "id": found.id,
        "number": found.number,
        "status": found.status,
        "content": found.content,
        "calibration": latest_calibration(db, found),
        "changes": [],
    }


@app.get("/api/framework/versions/{number}/export")
def export_version(number: int, access: FdeOnly, db: Db) -> Response:
    version = approved_version(db, access.project, number)
    # Until slices 3 and 5 store documents and verdicts, they come from the example.
    example = load_example()
    files = build_files(
        Framework.model_validate(version.content),
        number,
        example.labels,
        example.policy,
        latest_calibration(db, version),
    )
    return Response(
        build_zip(files),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="eval-package-v{number}.zip"'},
    )
