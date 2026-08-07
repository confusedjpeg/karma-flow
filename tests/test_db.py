import pytest

from karma_flow.db import bootstrap, connect


def test_ensure_indexes_creates_unique_and_text(db):
    info = db.projects.index_information()
    assert any(ix.get("unique") and ix["key"] == [("projectId", 1)] for ix in info.values())
    worklog_indexes = db.worklogs.index_information()
    assert any(
        "text" in ", ".join(str(k) for k in ix.get("key", [])) for ix in worklog_indexes.values()
    )


def test_bootstrap_creates_config_doc(db):
    bootstrap(db)
    cfg = db.config.find_one({"_id": "config"})
    assert cfg["schemaVersion"] == 1
    assert cfg["defaults"]["searchLimit"] == 20


def test_bootstrap_is_idempotent(db):
    bootstrap(db)
    bootstrap(db)
    assert db.config.count_documents({"_id": "config"}) == 1


def test_connect_fails_fast_on_unreachable():
    from karma_flow.config import Config

    with pytest.raises(ConnectionError):
        connect(Config("mongodb://127.0.0.1:1/nope"))
