"""The wheel must ship the built client (S0.19)."""

import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "src" / "engram" / "interfaces" / "web" / "dist"


class PackagingTest(unittest.TestCase):
    def test_wheel_contains_the_built_client(self):
        if not (DIST / "index.html").is_file():
            self.skipTest("web/dist is not built; run `npm run build` in web/")
        try:
            import build  # noqa: F401
        except ImportError:
            self.skipTest("install the dev extra to get `python -m build`")

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "build",
                    "--wheel",
                    "--outdir",
                    tmp,
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
                timeout=300,
            )
            wheel = next(Path(tmp).glob("engram-*.whl"))
            with zipfile.ZipFile(wheel) as archive:
                names = archive.namelist()

        self.assertTrue(
            any(name.endswith("interfaces/web/dist/index.html") for name in names),
            "wheel is missing the client entry point",
        )
        self.assertTrue(
            any("/dist/assets/" in name and name.endswith(".js") for name in names),
            "wheel is missing the bundled JavaScript",
        )


if __name__ == "__main__":
    unittest.main()
