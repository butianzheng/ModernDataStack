import os
import tempfile
import unittest
from unittest import mock

from ops.config_loader import get_conf_dir, load_db2_config


class ConfigLoaderTests(unittest.TestCase):
    def test_conf_dir_supports_environment_override(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.dict(os.environ, {"OFFLINE_MDS_CONF_DIR": temp_dir}, clear=False):
                self.assertEqual(get_conf_dir(), temp_dir)

    def test_db2_config_supports_environment_only_mode(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            env = {
                "OFFLINE_MDS_CONF_DIR": temp_dir,
                "DB2_HOST": "env-host",
                "DB2_PORT": "50001",
                "DB2_DATABASE": "ENV_DB",
                "DB2_USER": "env_user",
                "DB2_PASSWORD": "env_pwd",
                "DB2_SCHEMA": "ENV_SCHEMA",
            }
            with mock.patch.dict(os.environ, env, clear=False):
                config = load_db2_config()
        self.assertEqual(config["db2"]["host"], "env-host")
        self.assertEqual(config["db2"]["port"], 50001)
        self.assertEqual(config["db2"]["database"], "ENV_DB")
        self.assertEqual(config["db2"]["schema"], "ENV_SCHEMA")


if __name__ == "__main__":
    unittest.main()
