"""Compiles the TypeScript page script into the Python package before each wheel build."""

import shutil
import subprocess
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class PageScriptBuildHook(BuildHookInterface):
    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        root = Path(self.root)
        if not (root / "node_modules").is_dir():
            raise RuntimeError("the page script can't be compiled: run `npm ci` first")
        npm = shutil.which("npm")
        if npm is None:
            raise RuntimeError("the page script can't be compiled: npm is not on PATH")
        subprocess.run([npm, "run", "build"], cwd=root, check=True)
