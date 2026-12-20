
import json

import pytest

from kx_agent.runtime import compose
from kx_agent.security import release_admission as ra
from kx_shared.errors import SecurityGateBlockingError

CAPSULE = "offline-candidate"
INSTANCE = "offline-probe"


@pytest.fixture
def candidate(tmp_path, monkeypatch):
    staged = tmp_path / "qualified"
    staged.mkdir()

    imported = tmp_path / "imported"
    imported.mkdir()

    policy_dir = tmp_path / "policies"
    policy_dir.mkdir()

    monkeypatch.setattr(ra, "_POLICY_DIR", policy_dir)
    monkeypatch.setattr(
        "kx_shared.paths.capsule_extract_dir",
        lambda _: imported
    )

    monkeypatch.delenv("KX_IMAGES_JSON", raising=False)

    for key in compose.IMAGE_ENV_KEYS.values():
        monkeypatch.delenv(key, raising=False)

    services = sorted(set(compose.DEFAULT_IMAGES) - {"flower"})

    entries = [
        {
            "service": service,
            "image_id": f"sha256:{i + 1:064x}",
            "image_config_digest": f"sha256:{100 + i:064x}",
        }
        for i, service in enumerate(services)
    ]

    data = json.dumps({
        "schema_version": "kx-images/v1",
        "images": entries,
    })

    for directory in (staged, imported):
        (directory / "images.yaml").write_text(
            data, encoding="utf-8"
        )

        (directory / "manifest.yaml").write_text(
            "test: true\n", encoding="utf-8"
        )

    (staged / "release-set.json").write_text(
        json.dumps({
            "component_files": {
                "runtime_pack": [{
                    "path": "images.yaml",
                    "digest": ra._hash_file(staged / "images.yaml"),
                }]
            }
        }),
        encoding="utf-8"
    )

    policy = {
        "schema": "koa.agent.release-admission.v1",
        "instance_id": INSTANCE,
        "policy_version": "test-only",
        "deployment_root": str(staged),
        "capsule_id": CAPSULE,
        "capsule_images": "images.yaml",
        "capsule_manifest": "manifest.yaml",
        "release_set": "release-set.json",
        "image_reference_mode": "capsule-image-id-v1",
        "image_identity_kind": "docker-id",
    }

    policy_path = policy_dir / (INSTANCE + ".json")

    def save_policy():
        policy_path.write_text(
            json.dumps(policy), encoding="utf-8"
        )

    save_policy()

    return imported, policy, save_policy, entries


def options(**kwargs):
    return compose.ComposeRenderOptions(
        instance_id=INSTANCE,
        host="example.test",
        capsule_id=CAPSULE,
        ensure_env_files=False,
        **kwargs
    )


@pytest.mark.parametrize("kind,field", [
    ("docker-id", "image_id"),
    ("config-digest", "image_config_digest"),
])
def test_offline_renders_all_services(candidate, kind, field):
    _, policy, save, entries = candidate

    policy["image_identity_kind"] = kind
    save()

    result = compose.render_compose_spec(options())

    expected = {
        row["service"]: row[field]
        for row in entries
    }

    assert set(result["services"]) == set(expected)

    for name, service in result["services"].items():
        assert service["image"] == expected[name]
        assert service["pull_policy"] == "never"
        assert "build" not in service


def test_imported_metadata_drift_blocks(candidate):
    imported, _, _, _ = candidate

    with (imported / "images.yaml").open(
        "a", encoding="utf-8"
    ) as out:
        out.write("\n")

    with pytest.raises(SecurityGateBlockingError):
        compose.render_compose_spec(options())


def test_wrong_capsule_blocks(candidate):
    _, policy, save, _ = candidate
    policy["capsule_id"] = "different-release"
    save()

    with pytest.raises(SecurityGateBlockingError):
        compose.render_compose_spec(options())


def test_mutable_override_blocks(candidate):
    with pytest.raises(compose.ComposeRenderError):
        compose.render_compose_spec(
            options(image_map={
                "frontend-next": "konnaxion/frontend-next:latest"
            })
        )


def test_flower_without_archive_blocks(candidate):
    with pytest.raises(compose.ComposeRenderError):
        compose.render_compose_spec(
            options(include_flower=True)
        )


def test_wrong_loaded_capsule_blocks(candidate):
    with pytest.raises(SecurityGateBlockingError):
        ra.verify_offline_loaded_capsule(INSTANCE, {
            "capsule_id": "wrong-capsule",
            "loaded_count": 8,
        })

    ra.verify_offline_loaded_capsule(INSTANCE, {
        "capsule_id": CAPSULE,
        "loaded_count": 8,
    })
