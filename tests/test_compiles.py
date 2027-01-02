"""Every Python file compiles: cc_notch.py's start-up isn't run by the other tests, so a slip there would only show when the notch fails to start."""
import unittest
from pathlib import Path

class CompileTest(unittest.TestCase):
    def test_every_file(self):
        root = Path(__file__).resolve().parents[1]
        for f in sorted([*root.glob("src/*.py"), *root.glob("packaging/**/*.py"), *root.glob("tests/*.py")]):
            with self.subTest(f.name): compile(f.read_text("utf-8"), str(f), "exec")

if __name__ == "__main__": unittest.main()
