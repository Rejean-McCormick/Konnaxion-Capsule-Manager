
from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath
import re
import tarfile

_HEX = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_METADATA = 4 * 1024 * 1024


def _member_bytes(tar, name):
    if not isinstance(name, str) or "\\" in name:
        raise ValueError("Invalid Docker archive member")

    path = PurePosixPath(name)

    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("Unsafe Docker archive member")

    matches = [
        m for m in tar.getmembers()
        if PurePosixPath(m.name).as_posix() == path.as_posix()
    ]

    if len(matches) != 1 or not matches[0].isfile():
        raise ValueError("Missing, duplicated or linked metadata")

    member = matches[0]

    if member.size <= 0 or member.size > _MAX_METADATA:
        raise ValueError("Invalid metadata size")

    with tar.extractfile(member) as fp:
        data = fp.read(_MAX_METADATA + 1)

    if len(data) != member.size:
        raise ValueError("Incomplete metadata")

    return data


def docker_archive_image_id(archive, expected_tag, expected_id=None):
    with tarfile.open(archive, "r:") as tar:
        manifest = json.loads(
            _member_bytes(tar, "manifest.json")
        )

        if (
            not isinstance(manifest, list)
            or len(manifest) != 1
            or not isinstance(manifest[0], dict)
        ):
            raise ValueError("Expected one Docker image")

        row = manifest[0]
        tags = row.get("RepoTags")

        if (
            not isinstance(tags, list)
            or expected_tag not in tags
        ):
            raise ValueError("Docker archive tag mismatch")

        config_name = row.get("Config")
        raw = _member_bytes(tar, config_name)
        digest = hashlib.sha256(raw).hexdigest()

        if PurePosixPath(config_name).as_posix() not in {
            f"{digest}.json",
            f"blobs/sha256/{digest}",
        }:
            raise ValueError("Docker config digest mismatch")

        doc = json.loads(raw)
        rootfs = doc.get("rootfs") if isinstance(doc, dict) else None

        if (
            not isinstance(rootfs, dict)
            or rootfs.get("type") != "layers"
            or not isinstance(rootfs.get("diff_ids"), list)
            or any(
                not isinstance(x, str) or not _HEX.fullmatch(x)
                for x in rootfs["diff_ids"]
            )
        ):
            raise ValueError("Invalid Docker image configuration")

        config_id = "sha256:" + digest
        if expected_id is None or expected_id == config_id:
            return config_id

        if not isinstance(expected_id, str) or not _HEX.fullmatch(expected_id):
            raise ValueError("Invalid Docker image ID")

        _verify_oci_target(
            tar, expected_tag, config_id, len(raw),
            len(rootfs["diff_ids"]), expected_id
        )
        return expected_id


_OCI_INDEX = {
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}

_OCI_MANIFEST = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
}


def _normalized_ref(ref):
    if not isinstance(ref, str):
        return ""

    for prefix in ("docker.io/", "index.docker.io/"):
        if ref.startswith(prefix):
            ref = ref[len(prefix):]
            break

    if ref.startswith("library/"):
        ref = ref[len("library/"):]

    return ref


def _descriptor_bytes(tar, desc):
    digest = desc.get("digest")
    size = desc.get("size")

    if not isinstance(digest, str) or not _HEX.fullmatch(digest):
        raise ValueError("Invalid OCI digest")

    if type(size) is not int or size <= 0:
        raise ValueError("Invalid OCI descriptor size")

    raw = _member_bytes(
        tar, "blobs/sha256/" + digest[7:]
    )

    if (
        len(raw) != size
        or "sha256:" + hashlib.sha256(raw).hexdigest() != digest
    ):
        raise ValueError("OCI descriptor digest mismatch")

    return raw


def _verify_oci_target(
    tar, tag, config_id, config_size, diff_count, expected_id
):
    index = json.loads(
        _member_bytes(tar, "index.json")
    )

    roots = index.get("manifests") if isinstance(index, dict) else None

    if not isinstance(roots, list) or index.get("schemaVersion") != 2:
        raise ValueError("Invalid OCI export index")

    candidates = []

    for desc in roots:
        if (
            not isinstance(desc, dict)
            or desc.get("digest") != expected_id
        ):
            continue

        ann = desc.get("annotations") or {}
        name = ann.get("io.containerd.image.name")
        ref = ann.get("org.opencontainers.image.ref.name")

        if (
            _normalized_ref(name) == _normalized_ref(tag)
            or (
                not name and (
                    _normalized_ref(ref) == _normalized_ref(tag)
                    or (
                        len(roots) == 1
                        and ref == tag.rsplit(":", 1)[-1]
                    )
                )
            )
        ):
            candidates.append(desc)

    if len(candidates) != 1:
        raise ValueError("Docker ID is not the named OCI export target")

    runnable = []
    attestations = []
    visited = set()

    def walk(desc, depth=0):
        if (
            not isinstance(desc, dict)
            or depth > 8
            or len(visited) >= 64
        ):
            raise ValueError("Invalid OCI descriptor tree")

        digest = desc.get("digest")

        if not isinstance(digest, str) or digest in visited:
            raise ValueError("Duplicate or invalid OCI digest")

        visited.add(digest)

        raw = _descriptor_bytes(tar, desc)
        doc = json.loads(raw)

        if not isinstance(doc, dict) or doc.get("schemaVersion") != 2:
            raise ValueError("Invalid OCI object")

        kind = desc.get("mediaType")

        if kind in _OCI_INDEX:
            children = doc.get("manifests")

            if not isinstance(children, list) or not children:
                raise ValueError("Empty OCI index")

            for child in children:
                walk(child, depth + 1)

            return

        if kind not in _OCI_MANIFEST:
            raise ValueError("Unsupported OCI target type")

        ann = desc.get("annotations") or {}
        platform = desc.get("platform") or {}

        if ann.get("vnd.docker.reference.type") == "attestation-manifest":
            if (
                platform.get("os") != "unknown"
                or platform.get("architecture") != "unknown"
            ):
                raise ValueError("Ambiguous attestation platform")

            attestations.append(
                ann.get("vnd.docker.reference.digest")
            )
            return

        config = doc.get("config")
        layers = doc.get("layers")

        if (
            not isinstance(config, dict)
            or config.get("digest") != config_id
            or config.get("size") != config_size
            or not isinstance(layers, list)
            or len(layers) != diff_count
        ):
            raise ValueError("OCI manifest/config mismatch")

        for layer in layers:
            ld = layer.get("digest") if isinstance(layer, dict) else None

            if not isinstance(ld, str) or not _HEX.fullmatch(ld):
                raise ValueError("Invalid OCI layer descriptor")

            name = "blobs/sha256/" + ld[7:]

            matches = [
                m for m in tar.getmembers()
                if PurePosixPath(m.name).as_posix() == name
            ]

            if (
                len(matches) != 1
                or not matches[0].isfile()
                or matches[0].size != layer.get("size")
            ):
                raise ValueError("OCI layer missing or wrong size")

        runnable.append(digest)

    walk(candidates[0])

    if (
        len(runnable) != 1
        or any(a != runnable[0] for a in attestations)
    ):
        raise ValueError("Expected one runnable OCI image")
