import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="brak Node.js (potrzebny tylko do testów, nie do działania programu)")
def test_editor_logic():
    tests = Path(__file__).parent / "js" / "editor.test.mjs"
    result = subprocess.run([NODE, "--test", str(tests)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
