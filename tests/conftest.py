"""Only tests explicitly requesting this fixture use a disposable Agent tree."""

from functools import partial
from pathlib import Path

import pytest


@pytest.fixture
def isolated_agent_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from kx_shared import paths

    root = tmp_path.resolve(strict=True) / "agent-runtime"
    root.mkdir(exist_ok=False)
    monkeypatch.setenv("KX_ROOT", str(root))
    # Module-level constants and the default argument were bound at import.
    # Rebind only the consumers in this test, keeping the native path check.
    monkeypatch.setattr(paths, "KX_ROOT", root)
    for name, suffix in (
        ("KX_SHARED_DIR", "shared"),
        ("KX_CAPSULES_DIR", "capsules"),
        ("KX_INSTANCES_DIR", "instances"),
        ("KX_BACKUPS_ROOT", "backups"),
        ("KX_RELEASES_DIR", "releases"),
        ("KX_MANAGER_DIR", "manager"),
        ("KX_AGENT_DIR", "agent"),
    ):
        monkeypatch.setattr(paths, name, root / suffix)
    monkeypatch.setattr(paths, "assert_under_root", partial(paths.assert_under_root, root=root))
    assert paths.root_dir() == root
    return root
