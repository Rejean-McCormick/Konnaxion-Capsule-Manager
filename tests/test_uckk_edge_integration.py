"""Local regression tests: no Docker, no SSH, no production policy or data."""
from __future__ import annotations

import copy
import json
import os
import re
import stat
import tempfile
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

from kx_agent.runtime import compose, edge_integrations as edge
from kx_agent.security import release_admission
from kx_shared import paths


class TestUckkRender(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.opts = compose.ComposeRenderOptions(
            instance_id=edge.INSTANCE_ID,
            host="konnaxion.com",
            host_aliases=("world.konnaxion.com",),
            network_profile="public_vps",
            exposure_mode="public",
            ensure_env_files=False,
            traefik_acme_resolver="letsencrypt",
        )
        self.state = self.root / "instances" / edge.INSTANCE_ID / "state"
        self.dynamic = self.state / compose.TRAEFIK_DYNAMIC_FILENAME
        self.stack.enter_context(patch.object(compose, "INSTANCES_ROOT", self.root / "instances"))
        self.stack.enter_context(patch.object(compose, "SHARED_CAPSULES_ROOT", self.root / "shared/capsules"))
        self.stack.enter_context(patch.object(release_admission, "_POLICY_DIR", self.root / "admission"))
        self.stack.enter_context(patch.object(edge, "POLICY_DIR", self.root / "edge-policy"))

        def checked(path):
            return paths.assert_under_root(path, root=self.root)

        def mkdir(path, *, mode=0o750):
            target = checked(path)
            target.mkdir(parents=True, exist_ok=True)
            target.chmod(mode)
            return target

        self.stack.enter_context(patch.object(compose, "assert_under_root", checked))
        self.stack.enter_context(patch.object(compose, "ensure_dir", mkdir))
        self.stack.enter_context(patch.object(compose, "instance_state_dir", lambda instance: self.root / "instances" / instance / "state"))
        self.stack.enter_context(patch.object(compose, "instance_compose_file", lambda instance: self.root / "instances" / instance / "state" / compose.COMPOSE_FILENAME))

    def render(self, opts=None):
        return compose.render_runtime_files(opts or self.opts)

    def test_missing_policy_is_exact_native_render(self):
        cyaml, dyaml, cspec, dspec = self.render()
        expected = compose.render_traefik_dynamic_config(
            self.opts.host, instance_id=self.opts.instance_id,
            host_aliases=self.opts.host_aliases,
            cert_resolver="letsencrypt",
        )
        self.assertEqual(dspec, expected)
        self.assertEqual(yaml.safe_load(dyaml), expected)
        self.assertEqual(yaml.safe_load(cyaml), cspec)

    def test_opt_in_does_not_change_compose_or_native_routes(self):
        baseline = self.render()
        with patch.object(edge, "uckk_enabled", return_value=True):
            enabled = self.render()
        self.assertEqual(enabled[0], baseline[0])
        self.assertEqual(enabled[2], baseline[2])
        for section in ("routers", "services", "middlewares"):
            for name, value in baseline[3]["http"][section].items():
                self.assertEqual(enabled[3]["http"][section][name], value)
        http = enabled[3]["http"]
        self.assertEqual(set(http["routers"]) - set(baseline[3]["http"]["routers"]),
                         {"uckk-site", "uckk-root-entry", "uckk-ucc-entry", "uckk-math-entry"})
        self.assertEqual(http["services"]["uckk-site"]["loadBalancer"]["servers"],
                         [{"url": "http://uckk-web:8080"}])
        self.assertEqual(http["routers"]["uckk-site"]["rule"], "Host(`uckk.org`) && PathPrefix(`/`)")
        for router in http["routers"].values():
            if router["service"] == "uckk-site":
                self.assertEqual(router["entryPoints"], ["websecure"])
                self.assertEqual(router["tls"], {"certResolver": "letsencrypt"})
                self.assertIn("secure-headers", router["middlewares"])

    def test_landing_contract_matches_publisher(self):
        with patch.object(edge, "uckk_enabled", return_value=True):
            http = self.render()[3]["http"]
        for name, host, target, priority in (
            ("uckk-root-entry", "uckk.org", "https://uckk.org/login/index.php?theme=uckk", 220),
            ("uckk-ucc-entry", "ucc.uckk.org", "https://uckk.org/local/uckk/index.php?theme=ucc", 230),
            ("uckk-math-entry", "math.uckk.org", "https://uckk.org/local/uckk/index.php?theme=ucmath", 230),
        ):
            with self.subTest(name=name):
                router = http["routers"][name]
                config = http["middlewares"][name + "-redirect"]["redirectRegex"]
                regex = re.compile(config["regex"])
                self.assertEqual(router["rule"], f"Host(`{host}`) && Path(`/`)")
                self.assertEqual(router["priority"], priority)
                self.assertEqual(config["replacement"], target)
                self.assertIs(config["permanent"], False)
                self.assertEqual(regex.sub(target, f"https://{host}/?old=1"), target)
                self.assertIsNone(regex.fullmatch(f"https://{host}/not-root"))
                self.assertIsNone(regex.fullmatch(f"https://{host}.example/"))

    def test_native_custom_resolver_is_reused(self):
        with patch.object(edge, "uckk_enabled", return_value=True):
            spec = self.render(replace(self.opts, traefik_acme_resolver="prodresolver"))[3]
            disabled_acme = self.render(replace(self.opts, traefik_acme_enabled=False))[3]
        self.assertEqual(spec["http"]["routers"]["uckk-site"]["tls"],
                         {"certResolver": "prodresolver"})
        self.assertEqual(disabled_acme["http"]["routers"]["uckk-site"]["tls"], {})

    def test_not_read_on_nonpublic_profiles_or_without_https(self):
        for profile, exposure, expire in (
            ("offline", "private", None),
            ("local_only", "private", None),
            ("intranet_private", "private", None),
            ("private_tunnel", "private", None),
            ("public_temporary", "temporary_tunnel", "2099-01-01T00:00:00Z"),
            ("public_vps", "private", None),
        ):
            with self.subTest(profile=profile, exposure=exposure):
                with patch.object(edge, "uckk_enabled", side_effect=AssertionError("policy read")):
                    spec = self.render(replace(self.opts, network_profile=profile,
                                               exposure_mode=exposure,
                                               public_mode_expires_at=expire))[3]
                self.assertNotIn("uckk-site", spec["http"]["routers"])
        with patch.object(edge, "uckk_enabled", side_effect=AssertionError("policy read")):
            result = self.render(replace(self.opts, bind_https=False))[3]
        self.assertNotIn("uckk-site", result["http"]["routers"])

    def test_other_instance_cannot_activate_integration(self):
        with patch.object(edge, "POLICY_DIR", self.root / "no-such-dir"):
            spec = self.render(replace(self.opts, instance_id="other-prod"))[3]
        self.assertNotIn("uckk-site", spec["http"]["routers"])

    def test_host_collision_stops_before_any_writes(self):
        opts = replace(self.opts, host_aliases=("UCC.UCKK.ORG.",))
        with patch.object(edge, "uckk_enabled", return_value=True):
            with self.assertRaisesRegex(compose.ComposeRenderError, "host conflicts"):
                compose.write_runtime_compose(opts)
        self.assertFalse(self.state.exists())

    def test_rejects_route_name_collision_without_overwrite(self):
        dspec = self.render()[3]
        dspec["http"]["routers"]["uckk-site"] = {"unrelated": True}
        original = copy.deepcopy(dspec)
        with self.assertRaises(edge.EdgeIntegrationError):
            edge.add_uckk_routes(dspec, native_hosts=("konnaxion.com",), cert_resolver=None)
        self.assertEqual(dspec, original)

    def test_invalid_policy_keeps_existing_yaml_intact(self):
        self.state.mkdir(parents=True)
        self.dynamic.write_text("old: intact\n")
        with patch.object(edge, "uckk_enabled", side_effect=edge.EdgeIntegrationError("bad policy")):
            with self.assertRaisesRegex(compose.ComposeRenderError, "bad policy"):
                compose.write_runtime_compose(self.opts)
        self.assertEqual(self.dynamic.read_text(), "old: intact\n")
        self.assertFalse((self.state / compose.COMPOSE_FILENAME).exists())

    def test_two_real_regenerations_restore_uckk_even_if_old_yaml_has_no_routes(self):
        compose.write_runtime_compose(self.opts)
        self.assertNotIn("uckk-site", yaml.safe_load(self.dynamic.read_text())["http"]["routers"])
        with patch.object(edge, "uckk_enabled", return_value=True):
            compose.write_runtime_compose(self.opts)
            first = self.dynamic.read_bytes()
            # Simulate legacy regeneration/drop; the next render uses the policy,
            # never arbitrary routes injected into previous generated YAML.
            self.dynamic.write_text("http: {routers: {rogue: {rule: 'Host(`bad.example`)'}}}\n")
            compose.write_runtime_compose(self.opts)
            self.assertEqual(self.dynamic.read_bytes(), first)
        http = yaml.safe_load(first)["http"]
        self.assertNotIn("rogue", http["routers"])
        self.assertIn("uckk-site", http["routers"])

    def test_removing_opt_in_removes_only_uckk(self):
        with patch.object(edge, "uckk_enabled", return_value=True):
            compose.write_runtime_compose(self.opts)
        compose.write_runtime_compose(self.opts)
        self.assertNotIn("uckk-site", yaml.safe_load(self.dynamic.read_text())["http"]["routers"])


class TestUckkPolicy(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.path = self.root / (edge.INSTANCE_ID + ".json")
        self.stack.enter_context(patch.object(edge, "POLICY_DIR", self.root))
        self.policy = {"schema": edge.POLICY_SCHEMA, "instance_id": edge.INSTANCE_ID, "uckk": True}

    def test_absent_or_other_instance(self):
        self.assertFalse(edge.uckk_enabled(edge.INSTANCE_ID))
        self.path.write_text("invalid")
        self.assertFalse(edge.uckk_enabled("other-prod"))

    @unittest.skipUnless(os.name == "posix", "Linux policy reader")
    def test_parse_opt_in_and_disable(self):
        # A temp directory is not root-owned. Only the metadata check is
        # mocked; actual file open, identity comparison and JSON parse run.
        with patch.object(edge, "_require_protected"):
            self.path.write_text(json.dumps(self.policy))
            self.assertTrue(edge.uckk_enabled(edge.INSTANCE_ID))
            self.path.write_text(json.dumps({**self.policy, "uckk": False}))
            self.assertFalse(edge.uckk_enabled(edge.INSTANCE_ID))

    @unittest.skipUnless(os.name == "posix", "Linux policy reader")
    def test_invalid_schema_fails_closed(self):
        values = [
            "not json",
            json.dumps({**self.policy, "uckk": 1}),
            json.dumps({**self.policy, "instance_id": "other"}),
            json.dumps({**self.policy, "backend": "http://database:5432"}),
            '{"schema":"kx.edge-integrations.v1","instance_id":"konnaxion-prod","uckk":true,"uckk":false}',
            " " * (edge.MAX_POLICY_BYTES + 1),
        ]
        with patch.object(edge, "_require_protected"):
            for value in values:
                with self.subTest(value=value[:80]):
                    self.path.write_text(value)
                    with self.assertRaises(edge.EdgeIntegrationError):
                        edge.uckk_enabled(edge.INSTANCE_ID)

    @unittest.skipUnless(os.name == "posix", "Linux symlink protection")
    def test_symlink_rejected(self):
        other = self.root / "other"
        other.write_text(json.dumps(self.policy))
        self.path.symlink_to(other)
        with self.assertRaises(edge.EdgeIntegrationError):
            edge.uckk_enabled(edge.INSTANCE_ID)

    def test_protected_metadata(self):
        for mode, uid, links, directory, good in (
            (stat.S_IFREG | 0o644, 0, 1, False, True),
            (stat.S_IFDIR | 0o755, 0, 2, True, True),
            (stat.S_IFREG | 0o664, 0, 1, False, False),
            (stat.S_IFREG | 0o644, 1000, 1, False, False),
            (stat.S_IFREG | 0o644, 0, 2, False, False),
            (stat.S_IFLNK | 0o777, 0, 1, False, False),
            (stat.S_IFDIR | 0o777, 0, 2, True, False),
        ):
            with self.subTest(mode=mode, uid=uid, links=links):
                info = SimpleNamespace(st_mode=mode, st_uid=uid, st_nlink=links)
                if good:
                    edge._require_protected(info, directory=directory)
                else:
                    with self.assertRaises(edge.EdgeIntegrationError):
                        edge._require_protected(info, directory=directory)


if __name__ == "__main__":
    unittest.main()
