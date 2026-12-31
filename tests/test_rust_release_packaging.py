from __future__ import annotations

import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RustReleasePackagingTests(unittest.TestCase):
    """Protect the native module from disappearing in release builds."""

    def test_native_numpy_imports_are_collected_and_checked(self):
        for spec in ("Gitterburg.spec", "Kafes.spec"):
            with self.subTest(spec=spec):
                tree = ast.parse((ROOT / spec).read_text(encoding="utf-8"))
                # Exercise the spec with a simulated PyInstaller analysis, without building an EXE.
                from types import SimpleNamespace

                state = {"hiddenimports": [], "RUST_ACCELERATION_MODULE_NAME": "gitterburg_accel"}
                for node in tree.body:
                    if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "rust_numpy_imports":
                        state["rust_numpy_imports"] = ast.literal_eval(node.value)
                    if isinstance(node, ast.AugAssign) and node.target.id == "hiddenimports" and any(
                        isinstance(item, ast.Starred) for item in getattr(node.value, "elts", [])
                    ):
                        exec(compile(ast.Module([node], []), spec, "exec"), state)
                required = {"numpy.core.multiarray", "numpy.core.umath"}
                self.assertTrue(required.issubset(state["hiddenimports"]))
                guard = [node for node in tree.body if
                         (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "missing") or
                         (isinstance(node, ast.If) and getattr(node.test, "id", "") == "missing")]
                check = compile(ast.Module(guard, []), spec, "exec")
                state["a"] = SimpleNamespace(pure=[("numpy.core.umath", "", "PYMODULE")])
                with self.assertRaisesRegex(RuntimeError, "numpy.core.multiarray"):
                    exec(check, state)
                state["a"].pure.append(("numpy.core.multiarray", "", "PYMODULE"))
                exec(check, state)

    def test_setup_build_compiles_rust_before_pyinstaller(self) -> None:
        """The release workflow must build Rust before collecting binaries."""
        source = (ROOT / "build_setup.py").read_text(encoding="utf-8")
        build_app_position = source.index("def build_app")
        rust_position = source.index("build_rust_acceleration()", build_app_position)
        pyinstaller_position = source.index("run_pyinstaller(", build_app_position)
        self.assertLess(rust_position, pyinstaller_position)
        self.assertIn('RUST_BUILD_SCRIPT', source)

    def test_rust_build_uses_complete_msvc_static_runtime(self) -> None:
        """The native build must not select an incomplete Visual Studio toolset."""
        source = (ROOT / "build_rust_acceleration.ps1").read_text(encoding="utf-8")
        self.assertIn("lib\\x64\\libcmt.lib", source)
        self.assertIn("PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1", source)
        self.assertIn("maturin develop --release", source)

    def test_pyinstaller_collects_the_dynamic_rust_module(self) -> None:
        """Dynamic import must not omit the compiled extension from setup."""
        source = (ROOT / "Gitterburg.spec").read_text(encoding="utf-8")
        self.assertIn("RUST_ACCELERATION_MODULE_NAME", source)
        self.assertIn("hiddenimports += [", source)
