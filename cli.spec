import sys

from PyInstaller.utils.hooks import collect_data_files

# Add the project root to the path so that 'app' can be found as a module
sys.path.append(".")

block_cipher = None

# Collect data files from dependencies if any are needed.
# For example, typer/rich might have data files.
datas = []
datas += collect_data_files("rich")

# The main script is run as a module, so we specify it here.
# PyInstaller will look for app/cli.py
a = Analysis(
    ["app/cli.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "app.main",
        "app.utils.constants",
        "app.utils.ingest_helpers",
        "app.utils.logging_config",
        "app.utils.utils",
        "app.utils.db_clients",
        "dotenv",
        "fastf1",
        "loguru",
        "psycopg",
        "supabase",
        "typer",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tests",
        "notebooks",
        "nicegui",  # Exclude GUI components not needed for the CLI
        "app.gui",
        # Exclude development and linting tools
        "pytest",
        "black",
        "ruff",
        "mypy",
        "isort",
        "pylint",
        "flake8",
        "pre_commit",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="pues",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="cli",
)
