import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, call


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "k6g7h8i9j0k1_remove_manager_role_assignments.py"
)
SPEC = importlib.util.spec_from_file_location("manager_role_migration", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


class TestManagerRoleMigration(unittest.TestCase):
    def test_upgrade_records_legacy_manager_ids_before_reassigning_roles(self):
        migration_op = Mock()
        MIGRATION.op = migration_op

        MIGRATION.upgrade()

        statements = [
            call.args[0]
            for call in migration_op.execute.call_args_list
        ]
        self.assertIn(
            "INSERT INTO role_migration_legacy_managers (user_id)",
            statements[0],
        )
        self.assertIn("SELECT id FROM users WHERE role = 'MANAGER'", statements[0])
        self.assertIn(
            "UPDATE users SET role = 'SELLER' WHERE role = 'MANAGER'",
            statements[1],
        )

    def test_downgrade_refuses_to_discard_new_role_assignments(self):
        migration_op = Mock()
        migration_op.get_bind.return_value.execute.return_value.first.return_value = (
            "SENIOR_SELLER",
        )
        MIGRATION.op = migration_op

        with self.assertRaisesRegex(RuntimeError, "reassign them to SELLER first"):
            MIGRATION.downgrade()

        migration_op.execute.assert_not_called()
        migration_op.drop_table.assert_not_called()
        migration_op.alter_column.assert_not_called()

    def test_downgrade_restores_recorded_manager_ids_when_safe(self):
        migration_op = Mock()
        migration_op.get_bind.return_value.execute.return_value.first.return_value = None
        MIGRATION.op = migration_op

        MIGRATION.downgrade()

        statements = [
            call.args[0]
            for call in migration_op.execute.call_args_list
        ]
        self.assertTrue(
            any(
                "SET role = 'MANAGER'" in statement
                and "role_migration_legacy_managers" in statement
                for statement in statements
            )
        )
        migration_op.drop_table.assert_called_once_with(
            "role_migration_legacy_managers"
        )


if __name__ == "__main__":
    unittest.main()
