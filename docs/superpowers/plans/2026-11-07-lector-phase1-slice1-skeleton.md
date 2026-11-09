# Lector Phase 1 · Slice 1 — Skeleton: Implementation Plan

Both toolchains, the six gates green on trivial code, and the TypeScript page script compiled into the Python package by `uv sync`. No runtime dependencies yet: each lands with the slice that first imports it (kokoro, misaki and `en_core_web_sm` with the engine; sounddevice and numpy with the player; PyObjC with the tick shell).

Source of truth for the design is [the spec](../specs/2026-11-07-lector-phase-1-read-the-front-tab-design.md) §4.1 (package layout) and §4.2 invariant 1; the slice's scope is the Slice 1 entry in [the index](2026-11-07-lector-phase1-slices.md).

Branch: `phase1-slice1-skeleton`, off `main` at `b88a382`.

## Global constraints

- **Files touched, and only these:** `.python-version`, `pyproject.toml`, `uv.lock` (generated), `.gitignore`, `src/lector/__init__.py`, `src/lector/core/__init__.py`, `src/lector/app/__init__.py`, `src/lector/safari/__init__.py`, `tests/test_import_boundary.py`, `package.json`, `package-lock.json` (generated), `tsconfig.json`, `biome.json`, `page/page_script.ts`, `hatch_build.py`, `tests/page/test_page_script.py`, `README.md`, `AGENTS.md`, and at close-out the spec and slice index.
- **Every task ends green on every gate that exists by then.** Task 1 creates the four Python gates; Task 2 adds `npm run check` and `npm run lint`. From Task 2 on, all six: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright` · `npm run check` · `npm run lint`. Each task is its own commit, the owner's to make (Task 4's docs are the agent's).
- **The owner approves each file individually** per AGENTS.md: one edit call per file per turn, in plan order.
- **Commands that aren't gates** (`uv sync`, `npm install`, `npm run build`, `uv run playwright install webkit`) ask for approval each time.

## Decisions made before planning

1. **TypeScript, compiled into the package by `uv sync`** (owner, 2026-11-07): option (ii) from the phase brainstorm. A hatchling build hook runs `npm run build`; uv's `cache-keys` reinstalls the package, and so recompiles, when the TypeScript changes. Verified (below), so the fallback (an explicit build plus a startup staleness check) isn't built.
2. **`tsc` alone compiles the page script** (agent, 2026-11-07): one file needs no bundler. TypeScript 7 removed `outFile`, so splitting the page script into several files later brings in esbuild then.
3. **Runtime dependencies land just-in-time** (agent, 2026-11-07): a deviation from the slice index, which put them all here. Each lands with the slice that first imports it, so this slice's review stays about tooling, and the close-out amends the index.
4. **Page tests run under pytest through Python Playwright in WebKit** (owner, phase brainstorm): `pytest-playwright` with `--browser webkit` in `addopts`.
5. **Scratch copies use a short virtual-environment path** (agent, 2026-11-07): `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv`, which settles spec §9's question. Recorded in AGENTS.md in Task 4.

## What was verified before this plan was written

Every line of code below was applied, task by task, to a disposable worktree of the repo at `b88a382` and run there. Each task's **Expected:** line was observed in that copy. The scratch path is long, which is harmless this slice because nothing imports Kokoro yet.

Specifically checked, rather than assumed:

- **The build hook runs on `uv sync`** and writes `src/lector/safari/page_script.js` into the package (editable install).
- **`uv run` recompiles after a TypeScript edit:** changing the version string in `page/page_script.ts`, then `uv run python -c '…page_script()…'`, printed the new string after uv reported "Uninstalled 1 package … Installed 1 package". A second `uv run` with no edit didn't rebuild (24 ms).
- **A fresh copy installs:** with `node_modules`, `.venv` and the compiled file removed, `uv sync` failed with `the page script can't be compiled: run \`npm ci\` first`; after `npm ci` and `uv sync`, `uv run pytest` gave 2 passed.
- **The import-boundary test goes red:** appending `import lector.safari` to `src/lector/core/__init__.py` failed it with `AssertionError: assert 'lector.safari' == ''`.
- **A harness trap, found and fixed:** an empty `src/lector/core/` directory imports as a namespace package, so Task 1's red step only fails if the directory doesn't exist yet. The plan creates each directory with its `__init__.py`.
- **`tsc` type-checks the page script:** a `version: 1` against the `string` type failed `npm run check` with `TS2322`.
- **Biome 2.6** deprecates `"recommended": true`; `biome migrate` produced `"preset": "recommended"`, used below.
- **pytest 9.2 warns about pytest-playwright 0.10.0** (`_BaseUrlFallback.base_url`, a session-scoped fixture defined as an instance method, `pytest_playwright.py:828`); the plan filters exactly that warning.
- **basedpyright** needs `hatchling` installed to type-check `hatch_build.py`, so it's in the dev group.
- **ruff** would lint `prototypes/` without the exclusion (42 errors in the tick spike).
- **The short scratch path works with Kokoro:** the kokoro-voice prototype's lockfile under `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv` synthesized a sentence offline on Python 3.15.2 (espeak data path 106 characters).
- **Versions current on 2026-11-07:** hatchling 1.33.0, ruff 0.17.4, basedpyright 1.40.2, pytest 9.2.0, pytest-playwright 0.10.0 (Playwright 1.64.1), TypeScript 7.0.2, Biome 2.6.6.

---

## Task 1: The Python package and its gates

The package `lector` with its three subpackages, and the test that keeps `lector.core` free of Safari and AppKit code (spec §4.2 invariant 1). It guards an empty package today; it starts earning its keep when the engine and session arrive.

- [x] **Step 1: Pin Python** in `.python-version`

```text
3.15
```

- [x] **Step 2: The project file** in `pyproject.toml`

```toml
[project]
name = "lector"
version = "0.1.0"
description = "Reads the front Safari article aloud with the Kokoro voice, entirely on the Mac."
readme = "README.md"
requires-python = ">=3.15"
dependencies = []

[dependency-groups]
dev = [
    "basedpyright>=1.40.2",
    "hatchling>=1.33.0",
    "pytest>=9.2.0",
    "ruff>=0.17.4",
]

[build-system]
requires = ["hatchling>=1.33.0"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/lector"]

[tool.ruff]
line-length = 100
# Prototypes are throwaway code outside the gates.
extend-exclude = ["prototypes"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.basedpyright]
include = ["src", "tests"]
exclude = ["prototypes", "**/.venv", "node_modules"]
typeCheckingMode = "standard"

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [x] **Step 3: Ignore the tool caches** — append to `.gitignore`

```gitignore

# Tool caches
.pytest_cache/
.ruff_cache/
```

- [x] **Step 4: The package root** in `src/lector/__init__.py`

```python
"""Lector reads the front Safari article aloud with a local Kokoro voice."""
```

- [x] **Step 5: Write the failing test** in `tests/test_import_boundary.py`

```python
import subprocess
import sys

FORBIDDEN = ("AppKit", "Foundation", "objc", "PyObjCTools", "lector.safari", "lector.app")


def test_core_imports_no_safari_or_appkit_code() -> None:
    # A fresh interpreter, so modules other tests imported can't hide a leak.
    probe = (
        "import sys, lector.core\n"
        f"forbidden = {FORBIDDEN!r}\n"
        "print('\\n'.join(sorted(m for m in sys.modules"
        " if any(m == f or m.startswith(f + '.') for f in forbidden))))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""
```

- [x] **Step 6: Install, run it and watch it fail**

Run: `uv sync`, then `uv run pytest`
Expected: FAIL, `subprocess.CalledProcessError: … returned non-zero exit status 1` (the probe can't import `lector.core`), `1 failed`

- [x] **Step 7: The core subpackage** in `src/lector/core/__init__.py`

```python
"""The reading engine, player and session.

Nothing in this package may import Safari, AppKit or PyObjC code, so it runs
headless in tests and can serve a reader other than Safari.
"""
```

- [x] **Step 8: The app subpackage** in `src/lector/app/__init__.py`

```python
"""The AppKit host that runs the tick on the main run loop."""
```

- [x] **Step 9: The Safari subpackage** in `src/lector/safari/__init__.py`

```python
"""The Safari side of Lector: the bridge and the injected page script."""
```

- [x] **Step 10: Run the gates**

Run: `uv run pytest` · `uv run ruff check` · `uv run ruff format --check` · `uv run basedpyright`
Expected: `1 passed` · `All checks passed!` · `20 files already formatted` · `0 errors, 0 warnings, 0 notes`

- [x] **Step 11: Commit (owner)** — `Add the lector Python package skeleton with the core import-boundary test` (includes the generated `uv.lock`)

## Task 2: The page-script toolchain

TypeScript and Biome for the page script, with a trivial page script that compiles into the Python package's `safari/` directory. Nothing loads the compiled file until Task 3.

- [x] **Step 1: The Node manifest** in `package.json`

```json
{
  "name": "lector-page-script",
  "private": true,
  "scripts": {
    "build": "tsc -p .",
    "check": "tsc -p . --noEmit",
    "lint": "biome check"
  },
  "devDependencies": {
    "@biomejs/biome": "2.6.6",
    "typescript": "7.0.2"
  }
}
```

- [x] **Step 2: The compiler settings** in `tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "es2024",
    "lib": ["es2024", "dom"],
    "strict": true,
    "rootDir": "page",
    "outDir": "src/lector/safari",
    "removeComments": false
  },
  "include": ["page/**/*.ts"]
}
```

- [x] **Step 3: The lint and format settings** in `biome.json`

```json
{
  "$schema": "https://biomejs.dev/schemas/2.6.6/schema.json",
  "files": {
    "includes": ["page/**", "*.json"]
  },
  "formatter": {
    "indentStyle": "space",
    "lineWidth": 100
  },
  "linter": {
    "rules": {
      "preset": "recommended"
    }
  }
}
```

- [x] **Step 4: Ignore Node's packages and the compiled script** — append to `.gitignore`

```gitignore

# Node toolchain for the page script
node_modules/

# The compiled page script: built into the package by hatch_build.py, never committed
src/lector/safari/page_script.js
```

- [x] **Step 5: A trivial page script** in `page/page_script.ts`

```typescript
// The page script Lector injects into the Safari tab it reads. Running it
// defines `window.__lector`; its completion value tells the caller it loaded.

interface LectorPage {
  readonly version: string;
}

(window as Window & { __lector?: LectorPage }).__lector = { version: "0.1.0" };

("ok");
```

- [x] **Step 6: Install and compile**

Run: `npm install`, then `npm run build`
Expected: `added 4 packages`; `src/lector/safari/page_script.js` exists, and `git status` doesn't list it (gitignored)

- [x] **Step 7: Run the gates**

Run: all six
Expected: `1 passed` · `All checks passed!` · `20 files already formatted` · `0 errors, 0 warnings, 0 notes` · `tsc -p . --noEmit` with no output · `Checked 5 files … No fixes applied.`

- [x] **Step 8: Commit (owner)** — `Add the TypeScript page-script toolchain with tsc and Biome` (includes the generated `package-lock.json`)

## Task 3: Compile the page script into the package

`uv sync` compiles the TypeScript through a build hook, uv recompiles after a TypeScript change, and a WebKit test loads the compiled script from the installed package.

- [x] **Step 1: The build hook** in `hatch_build.py`

```python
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
```

- [x] **Step 2: Wire the hook, the cache keys and the page tests** — `pyproject.toml` becomes

```toml
[project]
name = "lector"
version = "0.1.0"
description = "Reads the front Safari article aloud with the Kokoro voice, entirely on the Mac."
readme = "README.md"
requires-python = ">=3.15"
dependencies = []

[dependency-groups]
dev = [
    "basedpyright>=1.40.2",
    "hatchling>=1.33.0",
    "pytest>=9.2.0",
    "pytest-playwright>=0.10.0",
    "ruff>=0.17.4",
]

[build-system]
requires = ["hatchling>=1.33.0"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/lector"]
# The compiled page script is gitignored, so it has to be named to be packaged.
artifacts = ["src/lector/safari/page_script.js"]

# hatch_build.py compiles the TypeScript page script before every wheel build,
# editable installs included.
[tool.hatch.build.targets.wheel.hooks.custom]

[tool.uv]
# Reinstall (and so recompile the page script) when the TypeScript or its
# toolchain changes, not only when pyproject.toml does.
cache-keys = [
    { file = "pyproject.toml" },
    { file = "hatch_build.py" },
    { file = "page/**/*.ts" },
    { file = "tsconfig.json" },
    { file = "package-lock.json" },
]

[tool.ruff]
line-length = 100
# Prototypes are throwaway code outside the gates.
extend-exclude = ["prototypes"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.basedpyright]
include = ["src", "tests", "hatch_build.py"]
exclude = ["prototypes", "**/.venv", "node_modules"]
typeCheckingMode = "standard"

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = ["--browser", "webkit"]
filterwarnings = [
    # pytest-playwright 0.10.0 defines its session-scoped base_url fallback as an
    # instance method, which pytest 9.2 deprecates. Not our code; drop when fixed upstream.
    "ignore:Session-scoped fixtures defined as instance methods are deprecated:pytest.PytestRemovedIn10Warning",
]
```

- [x] **Step 3: Install, which now compiles, and fetch WebKit**

Run: `rm src/lector/safari/page_script.js`, then `uv sync`, then `uv run playwright install webkit`
Expected: `page_script.js` is back in `src/lector/safari/` (written by the hook); WebKit installs into `~/Library/Caches/ms-playwright` (once per machine)

- [x] **Step 4: Write the failing test** in `tests/page/test_page_script.py`

```python
from playwright.sync_api import Page

from lector.safari import page_script


def test_compiled_page_script_defines_the_global_in_webkit(page: Page) -> None:
    page.set_content("<!doctype html><title>fixture</title><p>One sentence.</p>")
    page.add_script_tag(content=page_script())
    assert page.evaluate("window.__lector.version") == "0.1.0"
```

- [x] **Step 5: Run it and watch it fail**

Run: `uv run pytest`
Expected: FAIL, `ImportError: cannot import name 'page_script' from 'lector.safari'`, `1 error during collection`

- [x] **Step 6: Load the compiled script** — `src/lector/safari/__init__.py` becomes

```python
"""The Safari side of Lector: the bridge and the injected page script."""

from importlib.resources import files


def page_script() -> str:
    """Returns the compiled page script, as installed alongside this package."""
    return files(__package__).joinpath("page_script.js").read_text(encoding="utf-8")
```

- [x] **Step 7: Run the gates**

Run: all six
Expected: `2 passed` · `All checks passed!` · `22 files already formatted` · `0 errors, 0 warnings, 0 notes` · `tsc -p . --noEmit` with no output · `Checked 5 files … No fixes applied.`

- [x] **Step 8: Check the recompile by hand**

Run: change `version: "0.1.0"` to `version: "0.1.1"` in `page/page_script.ts`, then `uv run python -c 'from lector.safari import page_script; print(page_script())'`, then change it back and run `uv run pytest`
Expected: uv reinstalls `lector` and prints the script with `"0.1.1"`; after the change back, `2 passed`

- [x] **Step 9: Commit (owner)** — `Compile the page script into the package on uv sync and load it in a WebKit test`

## Task 4: Development docs (agent)

The README's *Development* section, and what this slice learned in AGENTS.md's stack notes. Both are agent-owned docs: the agent commits them.

- [x] **Step 1: README** — replace the *Development* placeholder comment with

````markdown
Needs macOS 15 on Apple Silicon, [uv](https://docs.astral.sh/uv/), and Node with npm (for the page script's compiler; Lector never runs it).

```bash
npm ci                              # TypeScript and Biome
uv sync                             # Python 3.15, the dependencies, and the compiled page script
uv run playwright install webkit    # once per machine: the WebKit build the page tests use
```

`uv sync` compiles `page/page_script.ts` into `src/lector/safari/page_script.js` (gitignored) through `hatch_build.py`, and `uv run` recompiles it after any change under `page/`. Run `npm ci` before `uv sync`; the build stops with a message if you don't.

The gates, all green before every commit:

```bash
uv run pytest                 # Python tests, and the page-script tests in WebKit
uv run ruff check
uv run ruff format --check
uv run basedpyright
npm run check                 # tsc
npm run lint                  # Biome
```
````

- [x] **Step 2: AGENTS.md stack notes** — replace the espeak-ng bullet with the first bullet below, and add the rest after the last stack note

```markdown
- **espeak-ng breaks at long paths.** misaki's espeak-ng fallback ignores its data path when the virtual environment's path is long (~170 characters failed, ~100 worked) and exits with status 1, no traceback. Scratch copies set `UV_PROJECT_ENVIRONMENT=$HOME/.cache/lector/scratch-venv` (verified: espeak's data path is then 106 characters).
- **The page script compiles on `uv sync` and `uv run`.** `hatch_build.py` runs `npm run build`, and `tool.uv.cache-keys` makes uv reinstall the package when `page/**/*.ts`, `tsconfig.json` or `package-lock.json` changes. Running `.venv/bin/python` directly skips that, so use `uv run`. `npm ci` has to come before `uv sync`.
- **An empty directory imports as a package.** Python treats a directory with no `__init__.py` as a namespace package, so a red step that expects `ImportError` only fails if the directory doesn't exist yet. Don't pre-create package directories in scratch.
- **Biome 2.6 wants `"preset": "recommended"`**, not `"recommended": true`; `biome migrate` rewrites the old form.
- **pytest-playwright 0.10.0 trips a pytest 9.2 deprecation** in its own `base_url` fixture; `pyproject.toml` filters exactly that warning. Drop the filter when upstream fixes it.
```

- [x] **Step 3: Commit (agent)** — `Document the development setup and the skeleton's toolchain gotchas`

## Task 5: Close out the slice

- [x] Review the slice's diffs end to end (agent)
- [x] Amend the spec where the plan deviated from its letter (agent): §9's skeleton questions are settled (option (ii) verified, `tsc` alone, the short scratch path); the slice index's Slice 1 "Introduces" moves the runtime dependencies to the engine, player and tick-shell slices
- [x] Write the slice index's Result note and tick this plan's boxes (agent)
- [x] Merge (owner): `git checkout main && git merge phase1-slice1-skeleton` (not needed: the slice's commits landed directly on `main`)

## Done when

`npm ci` then `uv sync` on a fresh copy gives a working environment with the compiled page script in the package; a TypeScript edit is picked up by the next `uv run`; `uv run pytest` passes 2 tests (the import boundary, and the page script in WebKit); `ruff check`, `ruff format --check` (23 files in the real tree: ruff counts the Markdown files too), `basedpyright`, `npm run check` and `npm run lint` are all clean.

## Self-review

- **Spec coverage:** §4.1's layout (`core/`, `safari/`, `app/`, `page/`, `hatch_build.py`) exists; §4.2 invariant 1 is enforced; §9's skeleton questions are all settled (compile mechanism, `tsc` alone, scratch path, WebKit install). `tests/contract/` and `tests/page/fixtures/` arrive with the page-script slice, which first needs them.
- **Placeholders:** none. Every file's full content is above; generated files (`uv.lock`, `package-lock.json`) come from the commands that make them.
- **Consistency:** `page_script.js` is named the same in `tsconfig.json`'s output (from `page/page_script.ts`), `.gitignore`, `pyproject.toml`'s `artifacts`, and `page_script()`.
- **Deferred, with homes:** the runtime dependencies (engine, player and tick-shell slices); `lector read` and its console script (the bridge slice); esbuild (whenever the page script splits into several files).
