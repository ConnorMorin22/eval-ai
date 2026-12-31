import io
import zipfile
from datetime import timedelta

import pytest
from sqlalchemy import text

from api.claims_example import load_example
from api.db import Project, SessionLocal, now


def token(url: str) -> str:
    return url.split("#")[1]


def auth(url: str) -> dict:
    return {"Authorization": f"Bearer {token(url)}"}


@pytest.fixture
def project(api):
    response = api.post("/api/projects", json={"name": "Claims", "demo": "completed"})
    assert response.status_code == 201
    return response.json()


EXPORT = "/api/framework/versions/1/export"


def test_1_1_links_differ_and_control_access(api, project):
    assert project["fde_url"] != project["expert_url"]
    assert "/f#" in project["fde_url"] and "/e#" in project["expert_url"]
    assert api.get(EXPORT, headers=auth(project["fde_url"])).status_code == 200

    expert = api.get(EXPORT, headers=auth(project["expert_url"]))
    assert (expert.status_code, expert.json()["error"]["code"]) == (403, "wrong_role")
    for headers in ({}, {"Authorization": "Bearer nope"}):
        unknown = api.get(EXPORT, headers=headers)
        assert (unknown.status_code, unknown.json()["error"]["code"]) == (401, "invalid_token")


def test_1_2_no_raw_tokens_in_database(api, project):
    with SessionLocal() as session:
        tables = session.scalars(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).all()
        dump = "".join(
            str(row) for t in tables for row in session.execute(text(f'SELECT t::text FROM "{t}" t'))
        )
    assert project["project_id"] in dump
    assert token(project["fde_url"]) not in dump
    assert token(project["expert_url"]) not in dump


def test_1_7_same_version_exports_identically(api, project):
    headers = auth(project["fde_url"])
    first, second = (api.get(EXPORT, headers=headers).content for _ in range(2))
    assert first == second
    names = zipfile.ZipFile(io.BytesIO(first)).namelist()
    for name in ("README.md", "agent/agent.py", "agent/context/guideline.md", "evalkit/cli.py"):
        assert f"eval-package/{name}" in names
    assert not any("__pycache__" in n for n in names)


def test_database_round_trip_changes_nothing(api, project):
    """jsonb reorders keys. The export must not."""
    from api.export import build_files, build_zip

    e = load_example()
    direct = build_zip(build_files(e.framework, 1, e.labels, e.policy, e.calibration))
    a, b = (
        zipfile.ZipFile(io.BytesIO(x))
        for x in (direct, api.get(EXPORT, headers=auth(project["fde_url"])).content)
    )
    assert a.read("eval-package/output_schema.json") == b.read("eval-package/output_schema.json")
    assert a.read("eval-package/criteria.yaml") == b.read("eval-package/criteria.yaml")


def test_both_roles_see_the_project_but_only_the_fde_sees_the_framework(api, project):
    fde = api.get("/api/project", headers=auth(project["fde_url"])).json()
    expert = api.get("/api/project", headers=auth(project["expert_url"])).json()
    assert (fde["role"], expert["role"], fde["state"]) == ("fde", "expert", "ready")
    assert api.get("/api/framework", headers=auth(project["expert_url"])).status_code == 403
    framework = api.get("/api/framework", headers=auth(project["fde_url"])).json()
    assert framework["number"] == 1 and len(framework["content"]["cases"]) == 24


def test_replacing_the_expert_link_stops_the_old_one(api, project):
    path = "/api/project/expert-link"
    assert api.post(path, headers=auth(project["expert_url"])).status_code == 403
    new = api.post(path, headers=auth(project["fde_url"])).json()["expert_url"]
    assert api.get("/api/project", headers=auth(project["expert_url"])).status_code == 401
    assert api.get("/api/project", headers=auth(new)).json()["role"] == "expert"


def test_expired_project_looks_like_an_unknown_token(api, project):
    with SessionLocal() as session:
        session.get(Project, project["project_id"]).expires_at = now() - timedelta(seconds=1)
        session.commit()
    assert api.get("/api/project", headers=auth(project["fde_url"])).status_code == 401


def test_empty_project_has_nothing_to_export(api):
    project = api.post("/api/projects", json={"name": "Empty"}).json()
    response = api.get(EXPORT, headers=auth(project["fde_url"]))
    assert (response.status_code, response.json()["error"]["code"]) == (404, "not_found")


@pytest.mark.parametrize("name", ["", "   ", "x" * 121])
def test_bad_names_are_rejected(api, name):
    response = api.post("/api/projects", json={"name": name})
    assert (response.status_code, response.json()["error"]["code"]) == (422, "validation_failed")
