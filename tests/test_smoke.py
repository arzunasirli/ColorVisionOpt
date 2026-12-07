import unittest
from pathlib import Path

import colorvisionopt


class SmokeTest(unittest.TestCase):
    def test_imports_project_package_from_source(self):
        root = Path(__file__).resolve().parents[1]
        expected = root / "src" / "colorvisionopt" / "__init__.py"

        self.assertEqual(Path(colorvisionopt.__file__).resolve(), expected)
