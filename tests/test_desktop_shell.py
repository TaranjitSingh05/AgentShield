import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"


def test_desktop_shell_unit_tests():
    node = shutil.which("node")
    assert node, "Node.js is required to test the desktop shell"
    completed = subprocess.run(
        [node, "--test", "tests/*.test.js"],
        cwd=DESKTOP,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
