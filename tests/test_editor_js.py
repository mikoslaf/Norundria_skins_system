import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="brak Node.js (potrzebny tylko do testów, nie do działania programu)")
def test_page_logic():
    """Logika strony w Node: edytor (editor.test.mjs) i drobne pomoce interfejsu (ui.test.mjs)."""
    tests = sorted((Path(__file__).parent / "js").glob("*.test.mjs"))
    assert len(tests) >= 2
    result = subprocess.run([NODE, "--test", *map(str, tests)], capture_output=True, text=True, encoding="utf-8",
                            timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
