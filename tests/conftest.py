import io
import os
import zipfile

import pytest

TEST_DB = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://evalai:evalai@localhost:54329/evalai_test"
)
os.environ["DATABASE_URL"] = TEST_DB  # must be set before api.config is imported


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="run tests that call the Claude API")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--live"):
        skip = pytest.mark.skip(reason="needs --live")
        for item in items:
            if "live" in item.keywords:
                item.add_marker(skip)


@pytest.fixture(scope="session")
def database():
    from alembic import command
    from alembic.config import Config

    from api.config import ROOT

    config = Config(ROOT / "alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture
def api(database):
    from fastapi.testclient import TestClient

    from api.main import app

    return TestClient(app)


@pytest.fixture
def package(tmp_path):
    """An unzipped package, built the way the export endpoint builds it."""
    from api.claims_example import load_example
    from api.export import build_files, build_zip

    e = load_example()
    data = build_zip(build_files(e.framework, 1, e.labels, e.policy, e.calibration))
    zipfile.ZipFile(io.BytesIO(data)).extractall(tmp_path)
    return tmp_path / "eval-package"
