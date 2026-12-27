<p align="center"><img src="docs/puskra.svg" width="112" alt="Puskra"></p>
<h1 align="center">✦ Puskra</h1>
<p align="center">
  <a href="https://pypi.org/project/puskra/"><img src="https://img.shields.io/pypi/v/puskra.svg?color=738aff&amp;label=PyPI" alt="Puskra version on PyPI"></a>
  <a href="https://github.com/dimkvin/puskra/blob/main/pyproject.toml"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Fpuskra%2Fjson&amp;query=%24.info.requires_python&amp;label=Python&amp;color=71e6d4" alt="Python 3.11 or later"></a>
  <a href="https://github.com/dimkvin/puskra/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/puskra.svg?color=ffba52&amp;label=license" alt="MIT license"></a>
</p>
<p align="center">
  <strong>From the first spark to a shipped application.</strong><br>
  Create, run, build and distribute Python applications.<br>
  <a href="README.md">Русская версия</a> ·
  <a href="docs/configuration.en.md"><strong>Integrate Puskra</strong></a> ·
  <a href="example_pyproject.toml">Configuration example</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="https://github.com/dimkvin/puskra/issues">Issues</a>
</p>
<p align="center">
  <a href="https://web.tribute.tg/d/X1v"><img src="docs/coffee.svg" width="196" alt="Buy Dmitry a coffee via Tribute"></a>
</p>

**Adding Puskra to an existing project?** [Download the installer](https://raw.githubusercontent.com/dimkvin/puskra/main/install_puskra.py) or start with the [configuration guide](docs/configuration.en.md).

[● Required](docs/configuration.en.md#required) · [◆ Conditional](docs/configuration.en.md#conditional) · [○ Optional](docs/configuration.en.md#optional)

Puskra prepares Python environments, runs applications from source and builds native packages for Linux, Windows and macOS. It supports Qt resource generation, Nuitka, PyInstaller and multiple build targets. [DiskStream](https://github.com/dimkvin/DiskStream) is an example of a project using it.

## Installation

**Puskra** combines the Russian words *пуск* (launch) and *искра* (spark). We changed our name before the first PyPI release to avoid confusion with [py-encase](https://github.com/nanigashi-uji/py-encase), an independent open-source tool for portable script environments.

Run commands from the **application project directory**, next to its `pyproject.toml`. Only run code from repositories you trust. Dependency installation, build hooks and the application can execute arbitrary code.

### Project setup wizard

Use Python 3.11+ in a terminal. Save [install_puskra.py](https://raw.githubusercontent.com/dimkvin/puskra/main/install_puskra.py) to your downloads folder, [review the code](https://github.com/dimkvin/puskra/blob/main/install_puskra.py) and run it from that folder:

```bash
python3 -I install_puskra.py
```

On Windows use `py -3 -I install_puskra.py`. The Russian-language wizard asks for missing paths and waits for confirmation. It can fetch uv, install Puskra with dashboard support and create `.venv` without system pip. Opening the dashboard afterwards is optional.

**Folder picker:** ↑↓ to navigate, Enter to open a folder or accept the suggested path, Space to select, F2 to type a path, Esc to cancel. Mouse input is supported. Without `curses`, or with `--plain`, use line prompts. [Files changed and subsequent runs](docs/configuration.en.md#wizard).

### Standalone command

Use [uv](https://docs.astral.sh/uv/getting-started/installation/) to install [Puskra from PyPI](https://pypi.org/project/puskra/) with the dashboard and publishing wizard in an isolated environment:

```bash
uv tool install --managed-python --python 3.13 "puskra[tui]"
```

**CLI only:** use `uv tool install --managed-python --python 3.13 puskra` instead.

If needed, run `uv tool update-shell` and reopen the terminal. Run `puskra run` in your project directory.

### Git submodule

Check `git rev-parse --show-object-format` in the project root. For `sha1`, [add Puskra through uv](docs/configuration.en.md#uv-team). For `sha256`, you can add a submodule and commit its reference:

```bash
git submodule add https://github.com/dimkvin/puskra.git tools/puskra
python3 -m tools.puskra run
```

For an existing checkout, use `git submodule update --init --recursive` instead of `git submodule add`. On Windows use `py -3` where appropriate. The launcher understands Python 3.8+; the command layer requires Python 3.11+ in the project environment. CLI diagnostics are primarily in Russian.

For builds, include `tools/puskra` in `[tool.uv.workspace].members` so the build tools are installed in the project environment. See [example_pyproject.toml](example_pyproject.toml).

Press F6 in the dashboard or Git Sync to pick a theme. Try `textual-light`, `nord`, `ansi-dark`, or `ansi-light`. Select `puskra` for the original palette. The selection is saved on exit under `$XDG_CONFIG_HOME/puskra/theme` (default `~/.config/puskra/theme`).

For a festive theme, press **F6**, type `christmas` (evergreen and gold) or `new-year` (winter sky and snowflakes), then press Enter. Press **F1** on the dashboard for a seasonal greeting.

**F1 → Звук при успехе** enables a soft chime in the dashboard. It plays once for preview, after a successful build and after verifying published files against local copies. Sound defaults to off and the preference is saved alongside the theme. Playback uses `paplay`, `pw-play` or `aplay` on Linux, `afplay` on macOS and `winsound` on Windows. The dashboard works without audio.

## Git Sync

Open **Git Sync → Открыть** in `puskra tui`. Use trusted local repositories with Git installed: checkout filters may execute code. Enter source and destination directories and revisions, then click **Графы**. Each column shows up to 100 first-parent commits. `≈` suggests a matching stable patch ID, which ignores whitespace and metadata.

Click both ends of an inclusive linear range on the left and a base on the right, or use arrows and Enter. Merge and empty commits are unsupported. Choose an unused branch name. **Проба** runs `git format-patch` and `git am` in a temporary clone. Review hashes and author addresses. Signatures are not copied. **Создать ветку** creates only the previewed local branch without switching or pushing.

**Ветки ▾** lists local and previously fetched remote branches for each directory. Filter by part of the name and press Enter, or click a branch. Tags and hashes can still be typed. The two bottom pickers list local destination branches only.

The chain rises above the base alongside the existing history. Move the pointer or use arrow keys to preview (`○`); click or press Enter to pin it (`●`). Matching patches can leave different trees. If only one submodule pointer differs from the first patch's parent and that patch changes it, **Проба с мостом** offers an extra commit to align the pointer before replaying the series. Ensure the referenced submodule commit is available to collaborators before publishing.

Optional email profiles are sections of `~/.config/puskra/emails.toml`, e.g. `[public]` followed by `"developer@work.example" = "developer@public.example"`. Enter `public` to map exact author addresses. Messages are unchanged. The bottom controls rename or swap inactive destination branches; press twice to confirm. Swaps involve three renames and should not be interrupted.

## Terminal dashboard and publishing

Skip the install command if you already chose `puskra[tui]`. To add the dashboard to a basic uv installation:

```bash
uv tool install --managed-python --python 3.13 "puskra[tui]"
puskra tui
puskra publish
```

For a local puskra checkout use `uv run --managed-python --isolated --extra tui puskra publish`. With a submodule in a uv workspace, `python3 -m tools.puskra upgrade --sync-only` installs all extras. The dashboard runs existing commands. The wizard uses the current directory's `pyproject.toml` and requires static project name and version.

The interface is in Russian. Use arrows and Enter to select a section and Tab to move focus. F1 opens About, F2 the dashboard, F3 the wizard, F4 the log, F8 the next page and F10 exits. Changing pages never uploads files.

1. Check the name against the selected index. A missing entry does not guarantee availability.
2. Review public metadata, email addresses and the local README preview.
3. Build a wheel and source distribution in a fresh temporary folder with `uv build --managed-python`. Build and installation tests require uv-managed Python. Missing uv is downloaded into the user cache. For offline preparation, set `UV_OFFLINE=1` and provide uv, managed Python and cached dependencies. Index queries and Twine uploads are separate network operations. Only build trusted projects.
4. Expand both archives and check every path. Filename warnings and `twine check --strict` cannot detect every secret.
5. Test wheel installation, dependencies and console entry point imports in a disposable environment. This executes code.
6. Select TestPyPI (default) or PyPI. Each requires a separate account and API token. For TestPyPI, review the name and version and tick the confirmation box. For PyPI, type the displayed confirmation. Only **Отправить** sends files. Optional system keyring storage is scoped to the index and project.
7. Verify both SHA-256 digests against the index. Retry verification if necessary. After an interrupted upload, inspect the release before retrying: uploads can partially succeed and files cannot be replaced.

At step 06, **Сохранить токен сейчас** saves a token to the system keyring and checks that it can be read back locally. The checkbox defers saving until Twine succeeds. **Загрузить токен** retrieves the token for the selected index and project. Switching indexes or opening the log clears the token and confirmation fields.

Press **F4** and choose **Копировать** to copy the log or **Сохранить .log** to export `output/puskra-session-….log`. Copy falls back to a file when the clipboard is unavailable. Upload diagnostics show the HTTP status when available and a hint. Raw upload output is withheld to protect secrets. Review paths and personal details before sharing.

## Create a project

```bash
puskra init my-app
cd my-app
puskra run
```

`init` creates `main.py`, `pyproject.toml`, `README.md` and `.gitignore`. It refuses existing directories. The first `run` prepares the environment. The starter template was inspired by [py-encase](https://github.com/nanigashi-uji/py-encase) and implemented independently for uv.

## Check imports

`puskra deps` parses the project's Python files and compares third-party imports with dependencies declared in `pyproject.toml`, including `[project.optional-dependencies]` and `[dependency-groups]`. It only reads sources and configuration, never prepares the environment, and exits with code `1` when a used module is not declared as a dependency. If the project `.venv` already exists, its package metadata helps map import names to distributions:

```bash
puskra deps                    # check imports and list missing packages
puskra deps --unused           # also list declared dependencies with no imports
puskra deps --path src/app.py  # check only this file or directory (repeatable)
puskra deps --map mymod=python-my-mod  # map an import to a PyPI package
puskra deps -v                 # show scanned files and resolved mappings
puskra deps --json             # machine-readable report for CI
```

The standard library, local modules and the project's own packages are not dependencies. Environment, cache and build directories (`.venv`, `output`, `build`, `dist`, `__pycache__`), nested projects with their own `pyproject.toml` and Git submodules are skipped. Imports guarded by `try ... except ImportError` or `if TYPE_CHECKING` are marked optional and do not fail the check. Import names are mapped to PyPI distributions using a built-in table (`PIL` → `Pillow`, `cv2` → `opencv-python`, `yaml` → `PyYAML`), installed package metadata and declared dependencies. For unusual cases:

```toml
[tool.puskra.deps]
import_map = { mymod = "python-my-mod" }  # or --map mymod=python-my-mod
ignore = ["win32api"]                     # conditional imports that are not dependencies
exclude = ["examples", "tools/legacy"]    # skip these files and directories
```

`--map` applies to a single run and overrides `import_map`. An ambiguous mapping (one import provided by several installed distributions) also exits with code `1`; add an explicit mapping. The import-analysis and dependency-selection idea comes from [py-encase](https://github.com/nanigashi-uji/py-encase); this implementation is built into Puskra and uses only the standard library.

## Run a module or script

```bash
puskra run
puskra run -- --help                 # pass --help to your application
puskra run --target 2 -- "two words"
puskra run --no-terminal             # suppress the separate traceback window
```

The launcher checks submodules, locates or downloads `uv`, syncs `.venv`, converts configured Qt forms/resources and runs your project. Normal stdin and stdout remain available for interactive and terminal applications. The working directory is the project root.

`run` looks for a package containing `__main__.py` or a Python module named after `[project].name`, replacing hyphens with underscores. It checks `src/` and the project root, then tries `main.py` in the root and source directory. Use `src_path` to change the source directory. To override discovery, choose one of these forms:

```toml
[tool.puskra]
run = "my_app.gui"              # python -m my_app.gui
# run = "scripts/start.py"      # script relative to the project root
```

On a nonzero application exit, the launcher shows the exit code and the tail of stderr in a separate terminal. Press Enter to close it. Linux uses the desktop terminal launcher or a common emulator, Windows requests a new console, and macOS uses Terminal. The popup is skipped in CI, on headless Linux and on Ctrl+C. Errors during environment preparation appear in the launcher diagnostics. A program that exits without printing an exception may only report an exit code.

## Environments and troubleshooting

To prepare **only the Python environment**, without fetching Git submodules, generating Qt files or starting the app:

```bash
puskra upgrade --sync-only
puskra upgrade                       # also run uv lock --upgrade
puskra uv-path                       # print the executable path without downloading
python3 -m tools.puskra upgrade --sync-only --offline --uv /media/usb/uv
```

Use `--uv "E:\tools\uv.exe"` on Windows or set `PUSKRA_UV` for all commands. Bring a trusted binary for your platform. Offline mode prevents the launcher from downloading uv and passes `--offline` to uv. You still need a compatible Python and cached packages or a local package source. See [uv caching](https://docs.astral.sh/uv/concepts/cache/).

`--sync-only` skips dependency upgrades, but uv can create or refresh a missing or stale lockfile. Sync covers all workspace packages and extras and may remove unrelated packages from `.venv`. Any submodule explicitly required as a local dependency or workspace member must be present. Git dependencies declared by the project may require Git.

`run` creates `uv.lock` if needed. It uses `uv sync --all-extras --all-packages --inexact` to preserve extra installed packages. A stamp tracks project metadata, the lockfile and puskra metadata. Subsequent runs reuse a current environment. Other project commands use the current interpreter in projects with neither `uv.lock` nor `[tool.uv]`.

The launcher retries after repairs, with a six-round limit. It can retry TLS with system certificates or use cached packages when offline. Build preflight checks compilers and platform tools before compilation. System package installation requires confirmation. `doctor` reports readiness after environment preparation. Review `output/puskra.log` and remove sensitive information before sharing.

| Variable | Purpose |
|---|---|
| `PUSKRA_UV` | Explicit path to a working uv binary |
| `PUSKRA_UV_VERSION` | Pin the uv version to download |
| `UV_PROJECT_ENVIRONMENT` | Override the `.venv` location |
| `PUSKRA_ISCC` | Path to the Inno Setup compiler |
| `PUSKRA_NO_BOOTSTRAP=1` | Bypass preparation and use the current interpreter |
| `SSL_CERT_FILE`, `HTTPS_PROXY` | Certificate and proxy settings |

## Build and distribute

Start with the [annotated configuration](example_pyproject.toml). Set the project name, version and dependencies under `[project]`. Set `homename`, `src_path`, `icon` and optionally `display_name` and `output_dir` under `[tool.puskra]`. Native builds expect a package with `__main__.py`; the `run` override only controls source execution.

```bash
puskra doctor
puskra deps                   # check imports against pyproject.toml dependencies
puskra build                  # compile with Nuitka
puskra make                   # compile and create an installer
puskra installer              # package an existing build
puskra make_nuitka_onefile    # portable directory
puskra make_pyinstaller       # alternate build backend
puskra flash /media/usb       # copy the package
puskra upgrade                # explicitly upgrade dependencies
puskra help
```

Build on the target OS and architecture. The default output directory is `output/`. Copy the entire `output/portable/` directory, including sidecar dependencies. Check licenses before redistributing binaries.

| Platform | Output | Typical requirements |
|---|---|---|
| Linux | `.dist/` and `.deb` | GCC, Python headers, patchelf, dpkg-deb |
| Windows | `.dist/` and Inno Setup `.exe` | Inno Setup, MSVC or MinGW |
| macOS | `.app` and `.dmg` | Xcode Command Line Tools, codesign, hdiutil |

On macOS, puskra passes `.icns` icons directly to Nuitka or PyInstaller.
For `.ico` and `.png` it uses the system tools `sips` and `iconutil` to create
`puskra-app.icns` in the build output directory.

`make` can reuse a matching release build fingerprint. `build` always recompiles. Under `[tool.puskra.nuitka]` configure Python flags, plugins, LTO, file metadata, Qt translations and Windows onefile binary directories. Use `[tool.puskra.installer]` for installer settings and vendor files. An ad hoc macOS signature may require explicit approval in Gatekeeper.

For several applications use `[[tool.puskra.targets]]` tables. Each inherits common settings. Targets are numbered from 1. `puskra build 2` selects the second; `puskra build all` builds every target. `run` launches one target at a time.

## Qt and developer tools

- `convert_ui` generates Python files from configured `.ui` and `.qrc` files. `designer` opens Qt Designer.
- `screenshot app.py preview --wait-ms 500` captures visible Qt windows offscreen.
- `scene scenario.py --out shots` runs a Python `run(stage)` function. Use `stage.click(widget)`, `stage.wait(ms)`, `stage.shot(widget, name)` and `stage.describe(window)` to document states. `--live` uses a real display.
- `vsix ms-python.vscode-pylance --platform linux-x64` prints an extension download URL for offline use.

### Sharing a text snapshot and reviewing patches

`puskra pack_code` reads tracked and unignored files from the Git working tree, including local edits. It skips binary files, symlinks, submodule contents and `.puskra-backup`. The snapshot records the branch, HEAD, dirty state and a content hash. Inspect the snapshot for secrets before sharing.

```bash
puskra unpack_code changes.patch --dry-run
puskra unpack_code changes.patch
```

Review the diff first and use a clean worktree. GNU patch is required. If a check fails, use `puskra patch_feedback changes.patch changes.patch.report.json` with the actual report path. Inspect `git status` after an application failure: some changes may already be present. Restore from Git if needed.

## Contributing and license

Run `python -m pytest` from the puskra repository. Git, GNU patch, PySide6 and uv are needed for full coverage. The tests use the checkout directly and do not build native installers.

Issues and pull requests are welcome in Russian or English. Include the OS, Python and uv versions, the command, expected behavior and a minimal project. Redact secrets from logs.

puskra is distributed under the [MIT License](LICENSE). Third-party dependencies and packaged applications retain their own licenses.

<p align="center">
  <a href="https://github.com/dimkvin"><img src="docs/dk.svg" width="48" alt="Author’s signature · DK (@dimkvin)"></a>
</p>
