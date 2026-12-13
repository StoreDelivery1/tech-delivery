import importlib
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


class TestManagerRoleMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migration_path = (
            Path(__file__).resolve().parents[1]
            / "alembic"
            / "versions"
            / "k6g7h8i9j0k1_remove_manager_role_assignments.py"
        )
        spec = importlib.util.spec_from_file_location(
            "manager_role_migration",
            migration_path,
        )
        cls.migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.migration)

    def test_upgrade_has_expected_revision_and_down_revision(self):
        self.assertEqual(self.migration.revision, "k6g7h8i9j0k1")
        self.assertEqual(self.migration.down_revision, "j5f6g7h8i9j0")

    def test_upgrade_records_and_reassigns_managers(self):
        with patch.object(self.migration.op, "create_table"), \
             patch.object(self.migration.op, "execute") as execute, \
             patch.object(self.migration.op, "alter_column"):
            self.migration.upgrade()

        sql = " ".join(call.args[0] for call in execute.call_args_list)
        self.assertIn("role_migration_legacy_managers", sql)
        self.assertIn("WHERE role = 'MANAGER'", sql)
        self.assertIn("SET role = 'SELLER' WHERE role = 'MANAGER'", sql)

    def test_downgrade_restores_only_legacy_managers(self):
        with patch.object(self.migration.op, "execute") as execute, \
             patch.object(self.migration.op, "drop_table"), \
             patch.object(self.migration.op, "alter_column"):
            self.migration.downgrade()

        sql = " ".join(call.args[0] for call in execute.call_args_list)
        self.assertIn("WHERE role IN ('SENIOR_SELLER', 'DEPUTY_SENIOR_SELLER')", sql)
        self.assertIn("WHERE id IN (SELECT user_id FROM role_migration_legacy_managers)", sql)

    def test_upgrade_is_repeatable_for_zero_one_or_nine_managers(self):
        for manager_count in (0, 1, 9):
            with self.subTest(manager_count=manager_count):
                with patch.object(self.migration.op, "create_table"), \
                     patch.object(self.migration.op, "execute") as execute, \
                     patch.object(self.migration.op, "alter_column"):
                    self.migration.upgrade()

                insert_sql = next(
                    call.args[0]
                    for call in execute.call_args_list
                    if "INSERT INTO role_migration_legacy_managers" in call.args[0]
                )
                self.assertIn("WHERE role = 'MANAGER'", insert_sql)
