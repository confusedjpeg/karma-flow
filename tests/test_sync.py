from pathlib import Path

from karma_flow.sync import MAX_FILES, MAX_READ_BYTES, detect_project_type, scan_tree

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


def test_scan_tree_nested_docs_are_docs():
    idx = scan_tree(FIXTURES / "data-science")
    assert any(d["path"] == "docs/api/guide.md" for d in idx.docs)
    assert not any(f["path"] == "docs/api/guide.md" for f in idx.files)


def test_scan_tree_skips_large_unknown_binaries(tmp_path):
    big = tmp_path / "huge.bin"
    big.write_bytes(b"x" * (MAX_READ_BYTES + 1000))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("print('hi')")
    idx = scan_tree(tmp_path)
    paths = [f["path"] for f in idx.files]
    assert "huge.bin" not in paths
    assert "src/a.py" in paths


def test_scan_tree_reports_truncation(tmp_path):
    for i in range(MAX_FILES + 5):
        (tmp_path / f"f{i:05d}.txt").write_text("x")
    idx = scan_tree(tmp_path)
    assert idx.truncated is True
    assert len(idx.files) == MAX_FILES


def test_detect_project_type_web_app():
    idx = scan_tree(FIXTURES / "web-app")
    assert detect_project_type(idx.files, idx.configFiles) == "web-app"


def test_detect_project_type_cli():
    idx = scan_tree(FIXTURES / "cli-tool")
    assert detect_project_type(idx.files, idx.configFiles) == "cli"


def test_detect_project_type_data_science():
    idx = scan_tree(FIXTURES / "data-science")
    assert detect_project_type(idx.files, idx.configFiles) == "data-science"


def test_detect_project_type_unknown():
    idx = scan_tree(FIXTURES / "cli-tool")
    idx.files = []
    idx.configFiles = []
    assert detect_project_type(idx.files, idx.configFiles) is None
