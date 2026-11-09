import subprocess
import sys

FORBIDDEN = ("AppKit", "Foundation", "objc", "PyObjCTools", "lector.safari", "lector.app")


def test_core_imports_no_safari_or_appkit_code() -> None:
    # A fresh interpreter, so modules other tests imported can't hide a leak. Every
    # module under lector.core is imported, since the package itself imports none of them.
    probe = (
        "import importlib, pkgutil, sys, lector.core\n"
        "for m in pkgutil.walk_packages(lector.core.__path__, 'lector.core.'):\n"
        "    importlib.import_module(m.name)\n"
        f"forbidden = {FORBIDDEN!r}\n"
        "print('\\n'.join(sorted(m for m in sys.modules"
        " if any(m == f or m.startswith(f + '.') for f in forbidden))))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""
