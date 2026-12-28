"""Offline regression checks for URL/account isolation; no browser or network."""
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from support.settings import Settings, normalize_target_url

DEV = "https://os-dev.zleap.com"
TEST = "https://os-beta.zleap.com"
PROD = "https://beta.zexrtq.com"
OTHER = "https://os.zleap.com"


def account(alias):
    return {"alias": alias, "role": "部门成员", "contact": alias + "@example.test", "password": "sample-" + alias}


class EnvironmentAccountChecks(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "config").mkdir()
        self.write("settings.example.json", {"credentials_file": "legacy.txt", "accounts": []})
        self.write("environments.json", {"pre_release": DEV + "/", "legacy_pre_release": TEST + "/",
                                         "production_choices": [PROD + "/", OTHER + "/"]})
        self.root_patch = patch("support.settings.ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.env_patch = patch.dict(os.environ, {}, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def write(self, name, data):
        (self.root / "config" / name).write_text(json.dumps(data), encoding="utf-8")

    def load(self, url=TEST, stage="pre_release", selected=False):
        opts = dict(target_url=url, stage=stage, production_selected=selected)
        return Settings(SimpleNamespace(getoption=lambda name: opts[name]))

    def profiles(self):
        return {"environment_profiles": {
            TEST: {"stage": "pre_release", "accounts": [account("test")]},
            PROD: {"stage": "post_release", "accounts": [account("prod")]},
            OTHER: {"stage": "post_release", "accounts": [account("other")]}}}

    def test_enterprise_scope_is_per_url_and_rejects_invalid_values(self):
        data = self.profiles()
        data["environment_profiles"][PROD]["enterprise_scope"] = "single"
        self.write("settings.local.json", data)
        self.assertEqual(self.load(PROD, "post_release", True).enterprise_scope, "single")
        self.assertEqual(self.load().enterprise_scope, "multiple")
        data["environment_profiles"][PROD]["enterprise_scope"] = "typo"
        self.write("settings.local.json", data)
        with self.assertRaises(ValueError):
            self.load(PROD, "post_release", True)

    def test_single_member_selection_keeps_single_user_and_blocks_pair_before_setup(self):
        from support.environment_scope import selection
        data = self.profiles()
        data["environment_profiles"][OTHER]["enterprise_scope"] = "single"
        self.write("settings.local.json", data)
        config = self.load(OTHER, "post_release", True)
        def node(fixtures=(), **markers):
            return SimpleNamespace(fixturenames=fixtures, get_closest_marker=markers.get)
        self.assertEqual(selection(config, node(), "message"), ("eligible", ""))
        for fixtures in (("pair",), ("other_api",)):
            status, reason = selection(config, node(fixtures), "message")
            self.assertEqual(status, "blocked")
            self.assertIn("[BLOCKED]", reason)
        self.assertEqual(selection(config, node(requires_members=SimpleNamespace(args=(2,))), "message")[0], "blocked")
        self.assertEqual(selection(config, node(cross_enterprise=True), "message")[0], "not_applicable")
        self.assertEqual(selection(self.load(), node(cross_enterprise=True), "message")[0], "eligible")

    def test_guest_and_admin_cannot_fill_missing_ordinary_member(self):
        data = self.profiles()
        entries = data["environment_profiles"][OTHER]
        entries["enterprise_scope"] = "single"
        entries["accounts"] += [{**account("guest"), "role": "游客"},
                                {**account("admin"), "role": "超级管理员"},
                                {**account("cross"), "role": "另一企业部门成员"}]
        self.write("settings.local.json", data)
        config = self.load(OTHER, "post_release", True)
        self.assertEqual([a.alias for a in config.ordinary_accounts], ["other"])
        with self.assertRaises(ValueError):
            config.folder_account(1)

    def test_each_url_selects_only_its_own_accounts(self):
        self.write("settings.local.json", self.profiles())
        self.assertEqual(self.load(TEST + "/").accounts[0].alias, "test")
        self.assertEqual(self.load(PROD, "post_release", True).accounts[0].alias, "prod")
        self.assertEqual(self.load(OTHER, "post_release", True).accounts[0].alias, "other")

    def test_legacy_test_accounts_stay_compatible_but_never_reach_production(self):
        self.write("settings.local.json", {"accounts": [account("legacy")]})
        self.assertEqual(self.load().accounts[0].alias, "legacy")
        self.assertEqual(self.load(PROD, "post_release", True).accounts, [])

    def test_new_default_requires_its_own_identity_profile(self):
        data = self.profiles()
        data.update({"accounts": [account("legacy")], "permission_cleanup_account": account("legacy-admin"),
                     "organization_account_aliases": {"super": "legacy-admin"},
                     "verification_contacts": {"email": "legacy@example.test"},
                     "verification_code_sources": {"email": {"mode": "dev_code"}}})
        os.environ["ZLEAP_CREDENTIALS_FILE"] = "legacy.txt"
        self.write("settings.local.json", data)
        config = self.load(DEV)
        self.assertEqual(config.accounts, [])
        self.assertIsNone(config.credentials_file)
        self.assertNotIn("organization_account_aliases", config.options)
        self.assertEqual(config.verification_contacts, {})
        self.assertEqual(config.code_sources, {})
        with self.assertRaises(ValueError):
            config.permission_cleanup_account()

        data["environment_profiles"][DEV + "/"] = {"stage": "pre_release", "accounts": [account("dev")],
                                                    "permission_cleanup_account": account("dev-admin")}
        self.write("settings.local.json", data)
        self.assertEqual(self.load(DEV).accounts[0].alias, "dev")
        self.assertEqual(self.load(DEV).permission_cleanup_account().alias, "dev-admin")
        self.assertEqual(self.load(TEST).accounts[0].alias, "test")
        self.assertEqual(self.load(PROD, "post_release", True).accounts[0].alias, "prod")

    def test_empty_profile_cannot_fall_back_to_global_accounts_or_admin(self):
        data = {"accounts": [account("legacy")], "permission_cleanup_account": account("legacy-admin"),
                "environment_profiles": {TEST: {"stage": "pre_release", "accounts": []}}}
        self.write("settings.local.json", data)
        config = self.load()
        self.assertEqual(config.accounts, [])
        with self.assertRaises(ValueError):
            config.permission_cleanup_account()

    def test_production_needs_explicit_selection_and_correct_stage(self):
        with self.assertRaises(ValueError):
            self.load(PROD, "post_release")
        with self.assertRaises(ValueError):
            self.load(PROD, "pre_release", True)
        with self.assertRaises(ValueError):
            self.load(TEST, "post_release", True)

    def test_unconfigured_url_is_rejected_but_declared_new_test_url_works(self):
        url = "https://another.example.test"
        with self.assertRaises(ValueError):
            self.load(url)
        self.write("settings.local.json", {"environment_profiles": {
            url: {"stage": "pre_release", "accounts": [account("new-test")]}}})
        self.assertEqual(self.load(url).accounts[0].alias, "new-test")

    def test_profiles_cannot_reclassify_known_production_as_test(self):
        self.write("settings.local.json", {"environment_profiles": {PROD: {"stage": "pre_release"}}})
        with self.assertRaises(ValueError):
            self.load(PROD)

    def test_duplicate_normalized_urls_are_rejected(self):
        data = self.profiles()
        data["environment_profiles"][TEST + "/"] = data["environment_profiles"][TEST]
        self.write("settings.local.json", data)
        with self.assertRaises(ValueError):
            self.load()

    def test_blank_template_rows_are_not_logins_and_partial_rows_fail_without_secrets(self):
        data = self.profiles()
        data["environment_profiles"][PROD]["accounts"] = [{"alias": "pending", "contact": "", "password": ""}]
        self.write("settings.local.json", data)
        self.assertEqual(self.load(PROD, "post_release", True).accounts, [])
        data["environment_profiles"][PROD]["accounts"][0]["password"] = "sensitive-sample"
        self.write("settings.local.json", data)
        with self.assertRaises(ValueError) as exc:
            self.load(PROD, "post_release", True)
        self.assertNotIn("sensitive-sample", str(exc.exception))

    def test_duplicate_contacts_and_missing_folder_aliases_fail(self):
        data = self.profiles()
        data["environment_profiles"][TEST]["accounts"] *= 2
        self.write("settings.local.json", data)
        with self.assertRaises(ValueError):
            self.load()
        data = self.profiles()
        data["environment_profiles"][TEST]["folder_account_aliases"] = ["not-configured"]
        self.write("settings.local.json", data)
        with self.assertRaises(ValueError):
            self.load()

    def test_privileged_account_and_folder_aliases_are_profile_scoped(self):
        data = self.profiles()
        data["environment_profiles"][PROD].update({"permission_cleanup_account": account("prod-admin"),
                                                 "folder_account_aliases": ["prod"]})
        self.write("settings.local.json", data)
        config = self.load(PROD, "post_release", True)
        self.assertEqual(config.permission_cleanup_account().alias, "prod-admin")
        self.assertEqual(config.folder_account().alias, "prod")
        with self.assertRaises(ValueError):
            self.load(OTHER, "post_release", True).permission_cleanup_account()
        self.assertNotIn("sample-prod-admin", config.redactor.clean("sample-prod-admin"))

    def test_legacy_text_file_support_is_preserved(self):
        (self.root / "legacy.txt").write_text("密码统一为 sample-pass\n| user | 部门成员A | 13900000001 |\n| 游客 | 13900000002 |", encoding="utf-8")
        config = self.load()
        self.assertEqual(len(config.accounts), 2)
        self.assertIn("游客", config.accounts[1].role)

    def test_explicit_profile_text_file_ignores_legacy_global_override(self):
        (self.root / "prod.txt").write_text("密码统一为 prod-pass\n| user | 部门成员A | 13900000003 |", encoding="utf-8")
        os.environ["ZLEAP_CREDENTIALS_FILE"] = "wrong-environment.txt"
        self.write("settings.local.json", {"environment_profiles": {
            PROD: {"stage": "post_release", "credentials_file": "prod.txt"}}})
        self.assertEqual(self.load(PROD, "post_release", True).accounts[0].contact, "13900000003")

    def test_root_normalization_rejects_paths_or_embedded_auth(self):
        self.assertEqual(normalize_target_url("HTTPS://OS-BETA.ZLEAP.COM:443/"), TEST)
        for url in (TEST + "/some-path", TEST + "?token=x", "https://user:secret@example.test", "file:///tmp"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_target_url(url)


if __name__ == "__main__":
    unittest.main(verbosity=2)
