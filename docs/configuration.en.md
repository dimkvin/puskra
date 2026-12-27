# Integrate Puskra into your project

[Русский](configuration.md) · [README](../README.en.md) · [Full TOML example](../example_pyproject.toml) · [DiskStream configuration](https://github.com/dimkvin/DiskStream/blob/main/pyproject.toml)

**[Required only](#required) · [Conditional](#conditional) · [Optional settings](#optional)**

● Required for the task shown · ◆ Needed under the stated condition · ○ Safe to omit.

Start with your task. Section 1 is enough for a single script.

| I want to… | Start here |
|---|---|
| Choose directories and install Puskra in the terminal | [Setup wizard](#wizard) |
| Run an existing `main.py` | [1. Minimal project](#script) |
| Give teammates one launch command after cloning | [2. Git submodule and uv](#team) |
| Build an application from `src/` | [3. Package and build](#build) |
| Look up a key, configure Qt or an installer | [4. Settings reference](#settings) |
| Ship several applications from one repository | [5. Targets](#targets) |

Run commands next to your application's `pyproject.toml`. Relative paths start there. On Windows, use `py -3` in place of `python3`. Only run trusted projects: dependency installation and builds can execute code.

<a id="wizard"></a>
## Setup wizard

Save [install_puskra.py](https://raw.githubusercontent.com/dimkvin/puskra/main/install_puskra.py) outside your project. Python 3.11+ is required. [Review the code](https://github.com/dimkvin/puskra/blob/main/install_puskra.py) first. If your browser displays text, save it as a `.py` file. Run `python3 -I install_puskra.py` from the download directory. You can skip the manual uv installation below.

1. **Project.** Select the existing application folder or pass `--project "/path/to/project"`.
2. **Sources.** Select the directory containing the package or `main.py`. The suggested folder is `src/` if present, otherwise the project root.
3. **Environment.** Select the `.venv` directory itself. Press F2 to type a new path. Existing environments containing `pyvenv.cfg` are preserved.
4. **uv.** Choose where to store the executable. The default cache option checks `PATH` first. If uv is missing, the wizard verifies the Puskra 0.3.0 wheel with SHA-256 and uses its downloader to fetch uv from PyPI.

Double-click a directory to open it. Press ← to go up, `.` to show hidden folders or F5 to accept the suggestion. In `--plain` mode, Enter accepts a default and `!` cancels. Review the plan and type `y` to confirm. An empty answer cancels installation.

**Changes.** If `puskra` is missing from `PATH` and uv's tool bin directory, the wizard runs `uv tool install --managed-python --python 3.13 "puskra[tui]"`. It leaves an existing command untouched. If needed, [add the `tui` extra](../README.en.md#terminal-dashboard-and-publishing). The project environment is separate. The first `run` prepares application dependencies.

The wizard creates a minimal `pyproject.toml` for source execution if missing. For an existing file with `[project]`, it adds only a missing `[tool.puskra]` `src_path` and keeps the original backup beside the local settings. Review changes before committing. The wizard does not create `main.py` or run your application.

| `[tool.puskra]` key | When to set it |
|---|---|
| ◆ `src_path` | Project-relative source directory, e.g. `"src"`. Existing values are preserved. |
| ○ `venv_dir` | Environment path for the wizard, default `".venv"`. `UV_PROJECT_ENVIRONMENT` takes precedence. |
| ○ `uv_dir` | Directory for the uv executable, separate from uv's dependency cache. `PUSKRA_UV` selects a specific executable. |

Local paths are saved in `$XDG_CONFIG_HOME/puskra/projects/` (typically `~/.config/puskra/projects/`). Explicit TOML values take precedence over saved answers. Use `--reset` to choose local paths again while retaining TOML and environment overrides.

**Reuse custom paths.** For the published Puskra 0.3.0, use the same script to pass paths through environment variables. From the project directory:

```bash
python3 -I /path/to/install_puskra.py tui
python3 -I /path/to/install_puskra.py run
```

<a id="script"></a>
## 1. I have a `main.py`

Install [Puskra from PyPI](https://pypi.org/project/puskra/) with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uv tool install --managed-python --python 3.13 "puskra[tui]"
```

Starting from scratch? Run `puskra init hello`, then `cd hello` and `puskra run`. `init` creates a new directory. **Skip `init` for an existing project.**

Place `pyproject.toml` beside `main.py`. If you already have one, keep your settings and add only missing keys. Declare each table, such as `[project]`, once.

**● Minimum for `main.py`** — Puskra can discover the script automatically:

```toml
[project]
name = "hello"
version = "0.1.0"
```

<details>
<summary>○ Show Python version, dependencies and entry point settings</summary>

Use this in place of the shorter example above:

```toml
[project]
name = "hello"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[tool.uv]
package = false

[tool.puskra]
run = "main.py"
```

`package = false` works for a script: uv installs its dependencies and Puskra runs the source. If your application is already an installable package, keep its `[build-system]` and skip this `[tool.uv]` block.

</details>

```bash
puskra run
```

The first run creates `.venv/` and `uv.lock`, then prints your application's output. For `scripts/start.py`, change `run` to that path. Pass application arguments after `--`, for example `puskra run -- --help`.

<a id="team"></a>
## 2. Pin Puskra for your team

Choose **one** method. In a Git repository, run `git rev-parse --show-object-format`. A submodule and its parent must use the same object format. Puskra uses `sha256`.

<a id="uv-team"></a>
### A. Development dependency with uv (any project, including `sha1`)

Specify a compatible Python range in `[project]`, e.g. `requires-python = ">=3.11"`. Add Puskra with dashboard support from PyPI as a development dependency:

```bash
uv add --dev "puskra[tui]"
uv run puskra run
```

Commit `pyproject.toml` and `uv.lock`, which pins the exact version. After cloning, run just the second command. To update, run `uv sync --upgrade-package puskra`. In later sections **skip `[tool.uv.workspace]`** for Puskra and replace `python3 -m tools.puskra` with `uv run puskra`.

### B. Git submodule (`sha256` only)

A submodule records a specific Puskra commit in your repository. Teammates need Git and Python 3.8+ for the launcher. Puskra needs Python 3.11+ in the project environment. The standalone installation in section 1 is optional here.

**Once in your Git repository:**

```bash
git submodule add https://github.com/dimkvin/puskra.git tools/puskra
```

**◆ To share the application environment with the submodule**, add this to your application's `pyproject.toml`:

```toml
[tool.uv.workspace]
members = ["tools/puskra"]
```

If `members` exists, append the path and keep existing entries. This gives your application and build tools a shared `.venv` and `uv.lock`. Include `.venv/` and `output/` in `.gitignore`.

```bash
python3 -m tools.puskra upgrade --sync-only
python3 -m tools.puskra run
git add .gitmodules tools/puskra pyproject.toml uv.lock
```

Review `git diff --cached` and commit the changes along with any `.gitignore` edits. `--sync-only` uses locked versions and updates the lockfile as needed. Plain `upgrade` also requests newer versions. Sync includes all workspace packages and extras; declare dependencies in TOML so manual additions to `.venv` are not lost.

**After cloning**, teammates run:

```bash
git submodule update --init --recursive
python3 -m tools.puskra run
```

With `git clone --recurse-submodules`, only the second command is needed. You can now substitute `python3 -m tools.puskra …` for `puskra …` in examples.

<a id="build"></a>
## 3. My package lives under `src/`

Assume `src/hello_app/__init__.py`, `src/hello_app/__main__.py` and `resources/hello.ico` exist. For a quick check, put `print("Hello!")` in `__main__.py`. Add `__version__ = "0.1.0"` to `__init__.py`; builds update that line from `[project]`.

This is a **separate example** using the submodule from section 2. Keep any existing Python packaging backend. You can copy the comments with the code.

```toml
[project]
name = "hello-app"         # ● distribution name
version = "0.1.0"          # ● version
requires-python = ">=3.11" # ○ Python version constraint

[tool.uv.workspace]
members = ["tools/puskra"] # ◆ shared environment with submodule

[tool.puskra]
modname = "hello_app"      # ◆ differs from project.name
src_path = "src"           # ● for build
run = "hello_app"          # ○ auto-discovery also works here
homename = "HelloApp"      # ● for build
icon = "resources/hello.ico" # ● for build

[tool.puskra.nuitka]       # ○ entire block is optional
windows_console_mode = "attach"
lto = "no"
```

`hello-app` is the distribution name, `hello_app` is the importable package directory and `HelloApp` is the product name. `run` launches `python -m hello_app`. Native builds need the package directory with `__main__.py`; `run = "main.py"` alone only selects a script to run.

```bash
python3 -m tools.puskra run
python3 -m tools.puskra doctor
python3 -m tools.puskra build
```

`doctor` checks tools on the target OS. Nuitka needs a C compiler. Look in `output/` for the result. Add the `installer` section below and use `make` to build and package, or `installer` to package an existing build. To publish a wheel and sdist, use `publish` and configure a Python backend in `[build-system]` as in the [full example](../example_pyproject.toml).

<a id="settings"></a>
## 4. Settings reference

<a id="required"></a>
### ● Required only

| Task | What to set |
|---|---|
| `run` for a simple `main.py` | `[project]`: `name`, `version` for a standard uv project with a static version. No `[tool.puskra]` needed. |
| `build` for a package | Add `src_path`, `homename`, `icon` in `[tool.puskra]`. The package and icon must exist. |
| `make` or `installer` | Add `[tool.puskra.installer]` to the build configuration. An empty table works. |
| `publish` | Static `name` and `version` in `[project]`; the project must build a wheel and sdist. Native build fields are unnecessary. |

[◆ Check conditions](#conditional) · [○ Show optional settings](#optional)

<a id="conditional"></a>
### ◆ Conditional

| Condition | Add |
|---|---|
| Package directory differs from `project.name` for a build | `[tool.puskra]` → `modname`. |
| Auto-discovery misses your entry point | `[tool.puskra]` → `run`. |
| Application uses third-party libraries | `[project]` → `dependencies`. Form generation needs `PySide6`. Run `puskra deps` to check imports against declared dependencies. |
| Submodule tools should share the application environment | `[tool.uv.workspace]` → `members` including `tools/puskra`. |
| Generate form code or build several programs | `[tool.puskra.convert_ui]` with path pairs or one `[[tool.puskra.targets]]` per program. |

<a id="optional"></a>
### ○ Optional settings and defaults

[● Back to required](#required) · [◆ Check conditions](#conditional)

Open only the sections you need. Click a heading again to collapse it.

<details>
<summary><code>[project]</code> — Python project metadata</summary>

| Key | How to choose |
|---|---|
| ● `name`, `version` | Distribution name and version. The publishing wizard reads both directly from TOML. |
| ○ `requires-python` | Supported Python versions, e.g. `">=3.11"`. |
| ◆ `dependencies` | Runtime packages, e.g. `["PySide6"]`. Extras go in `[project.optional-dependencies]`. |
| ○ `description`, `readme`, `license` | Summary, README and license for publication. Check that referenced files exist. |
| ○ `authors`, `[project.urls].Author` | Author details and QR code URL. Use public contacts only. |
| ○ `[project.scripts]` | Installed commands, e.g. `hello = "hello_app.cli:main"`. Select a module or file separately for `run`. |

</details>

<details>
<summary><code>[tool.puskra]</code> — running and building</summary>

| Key | Purpose and default |
|---|---|
| ◆ `run` | Module (`"hello_app"`) or file (`"scripts/start.py"`). Defaults to looking for `modname` in `src_path` and the root, then `main.py` in the root and `src_path`. |
| ◆ `modname` | Python package name. Defaults to `project.name`. Set explicitly for builds if the directory name differs, e.g. `_` replaces `-`. |
| ● `src_path` | Directory **containing** the package. `run` defaults to `"src"`; set explicitly for builds (`"."` for a top-level package). |
| ● `homename` | Technical product name for builds. Affects installation path and generated Windows AppId. Keep stable between releases. |
| ○ `display_name` | Menu and shortcut label. Defaults to `homename`. Builds update an existing `__display_name__` line in `__init__.py`. |
| ● `icon` | Path to an existing icon for the build and installer. |
| ○ `output_dir` | Build output directory, default `"output"`. |
| ○ `deploy_dir` | Existing directory for an extra copy of the result. Copying requires confirmation by default. |

</details>

<details>
<summary>○ <code>[tool.puskra.deps]</code> — import/dependency check</summary>

`puskra deps` reports third-party imports that are missing from `pyproject.toml`. Usually no configuration is needed: the standard library, local modules, installed metadata and a built-in table (`PIL` → `Pillow`) resolve names automatically. Use these keys for exceptions and unusual import names:

| Key | Purpose |
|---|---|
| ○ `import_map` | `"import = package"` table for names that cannot be resolved automatically, e.g. `{ mymod = "python-my-mod" }`. For a single run use `--map mymod=python-my-mod`. |
| ○ `ignore` | Import names that are not dependencies: optional platform-specific imports or modules provided by the host project environment. |
| ○ `exclude` | Project-relative files and directories to skip: `["examples", "tools/legacy"]`. |

</details>

<details>
<summary>◆ <code>[tool.puskra.convert_ui]</code> — PySide6 forms only</summary>

```toml
[tool.puskra.convert_ui]
"design" = "src/hello_app/ui"
```

Map each source directory to its generated code directory. `design/Main.ui` becomes `src/hello_app/ui/ui_main.py`. Puskra processes all `.ui` files and the first `.qrc` in each directory. Add subdirectories separately. Generation runs on `run`, builds from source and `convert_ui`. Include `PySide6` in dependencies.

</details>

<details>
<summary>○ <code>[tool.puskra.nuitka]</code> — compilation</summary>

| Key | When to change |
|---|---|
| ○ `python_flags` | Defaults to `["-m"]` for packages with relative imports. `[]` disables package mode. |
| ○ `plugins` | Inferred from dependencies. `["pyside6"]` sets an explicit list; `[]` disables automatic selection. |
| ○ `lto` | Link-time optimization: `"yes"` by default, `"no"` for quick trials, `"auto"` to let Nuitka decide. |
| ○ `windows_console_mode` | Defaults to `"disable"`. `"attach"` shows output in an existing Windows console. |
| ○ `nofollow_import_to` | Modules to exclude. Test all features that rely on these imports. |
| ○ `qt_translations` | Qt translation names without `.qm`, e.g. `["qtbase_ru"]`. Your application installs `QTranslator`. |
| ○ `onefile_binary_dirs` | Windows onefile: `{ "vendor_tools" = "Tools" }` extracts EXEs and DLLs from `vendor_tools` into `Tools` at runtime. |
| ○ `product_name`, `company_name`, `copyright` | Binary metadata. Defaults use the display name, `installer.vendor_org`, and authors with the build year where available. |

</details>

<details>
<summary>● <code>[tool.puskra.installer]</code> — for <code>installer</code> and <code>make</code>; all keys inside are ○</summary>

```toml
[tool.puskra.installer]
vendor_org = "Example"
language = "russian"
```

| Key | Effect |
|---|---|
| ○ `vendor_org`, `language` | Publisher in install paths (default `homename`) and Inno Setup / DMG note language (default `"russian"`). |
| ○ `vendor_data_dirs`, `vendor_exclude` | Data directories beside the program and exclusion patterns, e.g. `["assets"]` and `["*.psd"]`. |
| ○ `depends` | System packages required by a `.deb`, e.g. `["openssh-client"]`. Python libraries go in `project.dependencies`. |
| ○ `wizard_image`, `app_id_guid` | Windows wizard BMP and persistent application ID. The GUID defaults to one derived from `homename`; keep an existing GUID for upgrades. |
| ○ `file_associations` | E.g. `[{ extension = ".hello", name = "Hello document" }]`. Reserve `default = true` for your own format. Handle the file path as the first argument. |
| ○ `user_data` | `organization` and `application` for settings cleanup. Omit to leave home directories untouched. **On Linux, `apt purge` removes the specified data for all affected users without prompting.** |

</details>

<a id="targets"></a>
## 5. Multiple programs in one repository

If `src/hello_admin` sits alongside `src/hello_app`, append this to the section 3 example:

```toml
[[tool.puskra.targets]]
homename = "HelloApp"

[[tool.puskra.targets]]
homename = "HelloAdmin"
modname = "hello_admin"
run = "hello_admin"
```

`python3 -m tools.puskra run --target 2` launches the second program. `build 2` builds it; `build all` builds both. The first target is the default. Targets inherit shared keys; a nested table such as `[tool.puskra.targets.nuitka]` **replaces the entire shared table** of the same name.

If startup fails, check your current directory, the path to `__main__.py` and the presence of `tools/puskra/pyproject.toml` for a submodule. See `output/puskra.log` for details. Review personal data and paths before sharing logs.
