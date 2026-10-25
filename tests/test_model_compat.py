"""Exact cache-only compatibility rewrite and trusted model directives."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import model_compat as compat


TEMPLATE = '''{%- if messages[0].role == "system" -%}
{%- set system_message = messages[0].content -%}
{%- set custom_instructions = system_message.replace("/no_think", "").replace("/think", "").rstrip() -%}
{%- endif -%}
{%- if "/system_override" in system_message -%}
{{- custom_instructions.replace("/system_override", "").rstrip() -}}
{%- endif -%}
{{- "Reasoning Mode: " + reasoning_mode -}}
{{ content.lstrip("\\n") }}
'''


class ModelCompatTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.path = self.root / "chat_template.jinja"
        self.path.write_text(TEMPLATE)
        self.model = SimpleNamespace(id="smollm3-3b-generic-cpu:1", get_path=lambda: str(self.root))

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_rewrite_preserves_hierarchy_reasoning_and_whitespace_operations(self):
        result = compat.compatible_smollm3_template(TEMPLATE)
        self.assertNotIn(".replace(", result)
        self.assertIn('system_message.split("/no_think") | join("")', result)
        self.assertIn('custom_instructions.split("/system_override") | join("")', result)
        self.assertEqual(result.count(".rstrip()"), 2)
        self.assertIn('content.lstrip("\\n")', result)
        self.assertEqual(compat.compatible_smollm3_template(result), result)
        # split/join with an empty separator replacement preserves leading
        # whitespace; trim would not be equivalent to the original rstrip.
        for text in ["  role /no_think  ", "/think role\n", " role /no_think /think\n", ""]:
            expected = text.replace("/no_think", "").replace("/think", "").rstrip()
            actual = "".join("".join(text.split("/no_think")).split("/think")).rstrip()
            self.assertEqual(actual, expected)

    def test_backup_atomic_rewrite_idempotency_and_explicit_restore(self):
        original = self.path.read_bytes()
        first = compat.ensure_smollm3_template_compat(self.model)
        backup = Path(first["backup"])
        self.assertTrue(first["changed"])
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(self.path.read_text(), compat.compatible_smollm3_template(TEMPLATE))
        self.assertFalse(compat.ensure_smollm3_template_compat(self.model)["changed"])
        self.assertTrue(compat.restore_smollm3_template(self.model)["changed"])
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(compat.restore_smollm3_template(self.model)["changed"])

    def test_other_models_never_read_or_change_any_path(self):
        model = SimpleNamespace(id="qwen2.5-1.5b", get_path=lambda: self.fail("Unexpected cache access"))
        self.assertEqual(compat.ensure_smollm3_template_compat(model)["reason"], "not_smollm3")
        self.assertEqual(compat.restore_smollm3_template(model)["reason"], "not_smollm3")
        self.assertEqual(self.path.read_text(), TEMPLATE)

    def test_unknown_or_partial_signatures_fail_without_backup_or_mutation(self):
        for text in ["Unknown template", TEMPLATE.replace('"/think", ""', '"/other", ""'), TEMPLATE + '{{ text.replace("x", "y") }}']:
            with self.subTest(text=text[:20]):
                self.path.write_text(text)
                with self.assertRaises(ValueError):
                    compat.ensure_smollm3_template_compat(self.model)
                self.assertEqual(self.path.read_text(), text)
                self.assertFalse(self.path.with_name(self.path.name + ".space-original").exists())

    def test_existing_mismatched_backup_is_preserved_and_rejected(self):
        backup = self.path.with_name(self.path.name + ".space-original")
        backup.write_text("Other original")
        with self.assertRaises(ValueError):
            compat.ensure_smollm3_template_compat(self.model)
        self.assertEqual(backup.read_text(), "Other original")
        self.assertEqual(self.path.read_text(), TEMPLATE)

    def test_template_backup_and_directory_symlinks_are_rejected(self):
        target = self.root / "target"
        target.write_text(TEMPLATE)
        self.path.unlink()
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            compat.ensure_smollm3_template_compat(self.model)
        self.path.unlink()
        self.path.write_text(TEMPLATE)
        backup = self.path.with_name(self.path.name + ".space-original")
        backup.symlink_to(target)
        with self.assertRaises(ValueError):
            compat.ensure_smollm3_template_compat(self.model)
        backup.unlink()
        link = self.root / "linked"
        link.symlink_to(self.root, target_is_directory=True)
        linked = SimpleNamespace(id=self.model.id, get_path=lambda: str(link))
        with self.assertRaises(ValueError):
            compat.ensure_smollm3_template_compat(linked)

    def test_failed_atomic_replacement_leaves_source_and_complete_backup(self):
        with patch.object(compat.os, "replace", side_effect=OSError("disk error")):
            with self.assertRaises(OSError):
                compat.ensure_smollm3_template_compat(self.model)
        self.assertEqual(self.path.read_text(), TEMPLATE)
        self.assertEqual(self.path.with_name(self.path.name + ".space-original").read_text(), TEMPLATE)
        self.assertEqual(list(self.root.glob(".space-template-*")), [])

    def test_restore_refuses_unrecognized_new_changes(self):
        compat.ensure_smollm3_template_compat(self.model)
        self.path.write_text("Unrelated subsequent template")
        with self.assertRaises(ValueError):
            compat.restore_smollm3_template(self.model)
        self.assertEqual(self.path.read_text(), "Unrelated subsequent template")

    def test_directive_uses_only_trusted_smollm3_identity(self):
        for model_id in ["smollm3-3b", "SmolLM3-3b-generic-cpu:1"]:
            client = SimpleNamespace(model_id=model_id)
            self.assertEqual(compat.model_system_messages(client, "Review evidence."),
                             [{"role": "system", "content": "/no_think\nReview evidence."}])
            self.assertEqual(compat.model_system_messages(client), [{"role": "system", "content": "/no_think\n"}])
        for model_id in [None, "qwen2.5-1.5b", "other-smollm3-3b", 3]:
            client = SimpleNamespace(model_id=model_id)
            self.assertEqual(compat.model_system_messages(client, "Review evidence."),
                             [{"role": "system", "content": "Review evidence."}])
            self.assertEqual(compat.model_system_messages(client), [])
        self.assertEqual(compat.model_system_messages(SimpleNamespace()), [])


if __name__ == "__main__":
    unittest.main()
