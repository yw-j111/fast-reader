"""Exercise uninstall boundaries with a temporary checkout and no packages."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class InstallTests(unittest.TestCase):
    def test_uninstall_only_owned_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            scripts = root / "scripts"
            scripts.mkdir()
            setup = scripts / "setup_env.py"
            shutil.copyfile(
                Path(__file__).resolve().parents[1] / "scripts" / setup.name, setup
            )
            env = root / ".fr-venv"
            env.mkdir()
            check = env / "keep.txt"
            check.write_text("fixture")
            cmd = [sys.executable, str(setup), "--uninstall"]
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertTrue(check.is_file())
            (env / ".fast-reader").write_text(str(root))
            subprocess.run(cmd, check=True)
            self.assertFalse(env.exists())
            self.assertTrue(setup.is_file())
            subprocess.run(cmd, check=True)


if __name__ == "__main__":
    unittest.main()
