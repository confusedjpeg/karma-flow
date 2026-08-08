import shutil
from pathlib import Path

from karma_flow import tools
from karma_flow.models import Worklog
from karma_flow.sync import MAX_FILES, MAX_READ_BYTES, detect_project_type, scan_tree, sync_assets

FIXTURES = Path(__file__).parent / "fixtures"

ASSET_DIR = "worklog/assets"


def _make_assets(root):
    (root / ASSET_DIR).mkdir(parents=True, exist_ok=True)
    (root / ASSET_DIR / "diagram.png").write_bytes(b"\x89PNG fake")
    (root / ASSET_DIR / "notes.pdf").write_bytes(b"%PDF fake")


def test_sync_assets_indexes_files(db, tmp_path):
    _make_assets(tmp_path)
    result = sync_assets(db, "p1", tmp_path)
    assert len(result) == 2
    assert {a["name"] for a in result} == {"diagram.png", "notes.pdf"}
    assert db.assets.count_documents({"projectId": "p1"}) == 2


def test_sync_assets_is_idempotent(db, tmp_path):
    _make_assets(tmp_path)
    sync_assets(db, "p1", tmp_path)
    sync_assets(db, "p1", tmp_path)
    assert db.assets.count_documents({"projectId": "p1"}) == 2


def test_sync_assets_removes_stale(db, tmp_path):
    _make_assets(tmp_path)
    sync_assets(db, "p1", tmp_path)
    (tmp_path / ASSET_DIR / "diagram.png").unlink()
    sync_assets(db, "p1", tmp_path)
    names = {a["name"] for a in db.assets.find({"projectId": "p1"})}
    assert names == {"notes.pdf"}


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


async def test_sync_project_creates_project(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    result = await tools.sync_project(db, str(root))
    assert result["projectId"] == "web-app"
    assert result["action"] == "created"
    assert result["filesScanned"] == 2
    assert result["projectType"] == "web-app"
    doc = db.projects.find_one({"projectId": "web-app"})
    assert doc["version"] == 1
    assert "python" not in doc["techStack"]
    assert "javascript" in doc["techStack"]
    assert db.code_index.count_documents({"projectId": "web-app"}) == 1


async def test_sync_project_is_idempotent_and_bumps_version(db, tmp_path):
    root = tmp_path / "cli-tool"
    shutil.copytree(FIXTURES / "cli-tool", root)
    await tools.sync_project(db, str(root))
    second = await tools.sync_project(db, str(root))
    assert second["action"] == "updated"
    assert db.projects.find_one({"projectId": "cli-tool"})["version"] == 2
    assert db.code_index.count_documents({"projectId": "cli-tool"}) == 1


async def test_sync_project_rejects_bad_path(db):
    try:
        await tools.sync_project(db, "/does/not/exist")
    except Exception as exc:
        assert getattr(exc, "code", None) == "invalid_input"
        return
    raise AssertionError("expected InvalidInputError")


async def test_sync_project_slug_collision_does_not_merge(db, tmp_path):
    root_a = tmp_path / "My Project"
    root_a.mkdir()
    (root_a / "a.py").write_text("x = 1")
    root_b = tmp_path / "My Project!"
    root_b.mkdir()
    (root_b / "b.py").write_text("y = 2")
    r1 = await tools.sync_project(db, str(root_a))
    r2 = await tools.sync_project(db, str(root_b))
    assert r1["projectId"] == "my-project"
    assert r2["projectId"] == "my-project-2"
    assert db.projects.count_documents({}) == 2


async def test_sync_project_empty_dir_produces_code_index(db, tmp_path):
    result = await tools.sync_project(db, str(tmp_path))
    assert result["filesScanned"] == 0
    assert db.code_index.count_documents({"projectId": result["projectId"]}) == 1


async def test_sync_project_reports_truncation(db, tmp_path, monkeypatch):
    import karma_flow.sync as sync_mod

    monkeypatch.setattr(sync_mod, "MAX_FILES", 5)
    for i in range(10):
        (tmp_path / f"f{i:02d}.txt").write_text("x")
    result = await tools.sync_project(db, str(tmp_path))
    assert result["truncated"] is True


async def test_sync_project_empty_slug_falls_back(db, tmp_path):
    root = tmp_path / "---"
    root.mkdir()
    (root / "a.py").write_text("x = 1")
    result = await tools.sync_project(db, str(root))
    assert result["projectId"]
    assert db.projects.count_documents({}) == 1


async def test_delete_project_removes_all_data(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    await tools.sync_project(db, str(root))
    db.worklogs.insert_one(Worklog(projectId="web-app").model_dump())
    result = await tools.delete_project(db, "web-app")
    assert result["ok"]
    assert result["removed"]["projects"] == 1
    assert result["removed"]["worklogs"] == 1
    for coll in ("projects", "worklogs", "assets", "code_index", "backlogs"):
        assert db[coll].count_documents({"projectId": "web-app"}) == 0


async def test_delete_project_unknown_raises_not_found(db):
    try:
        await tools.delete_project(db, "nope")
    except Exception as exc:
        assert getattr(exc, "code", None) == "not_found"
        return
    raise AssertionError("expected NotFoundError")


async def test_delete_project_does_not_touch_source_on_disk(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    await tools.sync_project(db, str(root))
    await tools.delete_project(db, "web-app")
    assert (root / "src" / "index.js").exists()


async def test_delete_project_with_assets_on_disk(db, tmp_path):
    root = tmp_path / "web-app"
    shutil.copytree(FIXTURES / "web-app", root)
    (root / "worklog" / "assets").mkdir(parents=True)
    (root / "worklog" / "assets" / "diagram.png").write_bytes(b"x")
    await tools.sync_project(db, str(root))
    assert (root / "worklog" / "assets" / "diagram.png").exists()
    await tools.delete_project(db, "web-app", also_delete_assets_on_disk=True)
    assert not (root / "worklog" / "assets").exists()
