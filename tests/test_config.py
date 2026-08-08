import pytest

from karma_flow.config import Config

DEFAULT_URI = "mongodb://localhost:27017/karma-flow"


def test_default_uri_when_env_unset(monkeypatch):
    monkeypatch.delenv("KARMA_FLOW_MONGODB_URI", raising=False)
    assert Config().mongodb_uri == DEFAULT_URI


def test_env_uri_wins(monkeypatch):
    monkeypatch.setenv("KARMA_FLOW_MONGODB_URI", "mongodb://localhost:27017/from_env")
    assert Config().mongodb_uri == "mongodb://localhost:27017/from_env"


def test_explicit_uri_wins(monkeypatch):
    monkeypatch.setenv("KARMA_FLOW_MONGODB_URI", "mongodb://localhost:27017/from_env")
    assert Config("mongodb://localhost:27017/explicit").mongodb_uri == "mongodb://localhost:27017/explicit"


def test_db_name_from_uri():
    assert Config("mongodb://localhost:27017/my_db").database_name == "my_db"


def test_db_name_default_when_absent():
    assert Config("mongodb://localhost:27017").database_name == "karma-flow"


def test_db_name_default_when_root():
    assert Config("mongodb://localhost:27017/?retryWrites=true").database_name == "karma-flow"


def test_invalid_uri_raises():
    try:
        Config("not-a-mongo-uri")
    except ValueError:
        return
    raise AssertionError("expected ValueError for invalid URI")


def test_malformed_uri_raises_value_error():
    with pytest.raises(ValueError):
        Config("mongodb://user:p%wssword@host/db")


def test_invalid_uri_error_redacts_credentials():
    try:
        Config("mongodb://user:p%wssword@host:27017/db/")
    except ValueError as exc:
        assert "*****" in str(exc)
        assert "p%wssword" not in str(exc)
        return
    raise AssertionError("expected ValueError")


def test_srv_uri_does_not_resolve_dns(monkeypatch):
    def fail_dns(*args, **kwargs):
        raise AssertionError("Config construction must not perform DNS resolution")

    monkeypatch.setattr("pymongo.synchronous.uri_parser._SrvResolver", fail_dns)
    c = Config("mongodb+srv://cluster.example.com/db?retryWrites=true")
    assert c.mongodb_uri == "mongodb+srv://cluster.example.com/db?retryWrites=true"
