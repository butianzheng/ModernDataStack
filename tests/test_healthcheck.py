import unittest

from ops.healthcheck import _dbt_debug_is_soft_pass, _requires_live_db2_driver


class HealthcheckTests(unittest.TestCase):
    def test_requires_live_db2_driver_only_for_enabled_db2_sources(self):
        project_context = {
            "sources_config": {
                "sources": [
                    {"name": "orders", "enabled": True, "source_type": "db2_mock"},
                    {"name": "materials", "enabled": True, "source_type": "csv"},
                    {"name": "capacity_plan", "enabled": True, "source_type": "excel"},
                ]
            }
        }
        self.assertFalse(_requires_live_db2_driver(project_context))

        project_context["sources_config"]["sources"].append(
            {"name": "orders_live", "enabled": True, "source_type": "db2"}
        )
        self.assertTrue(_requires_live_db2_driver(project_context))

    def test_dbt_debug_soft_pass_when_only_git_missing_and_connection_ok(self):
        output = """
14:15:42  Required dependencies:
14:15:42   - git [ERROR]
14:15:44    Connection test: [OK connection ok]
14:15:44  Error from git --help: Could not find command
"""
        self.assertTrue(_dbt_debug_is_soft_pass({"success": False, "output": output}))
        self.assertFalse(_dbt_debug_is_soft_pass({"success": False, "output": "random failure"}))
        self.assertFalse(_dbt_debug_is_soft_pass({"success": True, "output": output}))


if __name__ == "__main__":
    unittest.main()
