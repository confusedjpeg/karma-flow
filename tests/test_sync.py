from pathlib import Path

from karma_flow.sync import scan_tree

FIXTURES = Path(__file__).parent / "fixtures"


def test_scan_tree_web_app_excludes_env_and_node_modules():
    idx = scan_tree(FIXTURES / "web-app")
    paths = [f["path"] for f in idx.files]
    assert "src/index.js" in paths
    assert "src/auth.js" in paths
    assert not any(".env" in p for p in paths)
    assert not any("node_modules" in p for p in paths)
    assert idx.configFiles[0]["path"] == "package.json"
    assert any(d["path"] == "README.md" for d in idx.docs)


def test_scan_tree_language_detection():
    idx = scan_tree(FIXTURES / "web-app")
    langs = {f["path"]: f["language"] for f in idx.files}
    assert langs["src/auth.js"] == "javascript"


def test_scan_tree_has_checksums_and_sizes():
    idx = scan_tree(FIXTURES / "cli-tool")
    f = next(x for x in idx.files if x["path"].endswith("main.py"))
    assert len(f["sha256"]) == 64
    assert f["sizeBytes"] > 0


def test_scan_tree_rejects_missing_dir(tmp_path):
    import pytest

    from karma_flow.errors import InvalidInputError

    with pytest.raises(InvalidInputError):
        scan_tree(tmp_path / "does-not-exist")


def test_scan_tree_records_directories():
    idx = scan_tree(FIXTURES / "web-app")
    assert {"path": "src", "depth": 1} in idx.directories
