
import pytest

from kx_shared.validation import (
    validate_capsule_id,
    validate_manifest,
    validate_kx_env,
)

CID = "konnaxion-v14-release-2026.12.20-offline-1825166f"

@pytest.mark.parametrize("value", [
    "konnaxion-v14-demo-2026.04.30",
    "konnaxion-v14-release-2026.12.20",
    CID,
])
def test_valid_capsule_id(value):
    assert validate_capsule_id(value) == []

@pytest.mark.parametrize("value", [
    "demo",
    CID[:-9],
    CID[:-1],
    CID + "0",
    CID[:-1] + "F",
    CID[:-8] + "zzzzzzzz",
    CID.replace("-release-", "-demo-"),
    "../" + CID,
    CID + ".kxcap",
])
def test_invalid_capsule_id(value):
    assert any(
        i.code == "invalid_capsule_id"
        for i in validate_capsule_id(value)
    )

def test_offline_manifest_and_environment():
    for issues in (
        validate_manifest({"capsule_id": CID}),
        validate_kx_env({"KX_CAPSULE_ID": CID}),
    ):
        assert not any(
            i.code == "invalid_capsule_id" for i in issues
        )
