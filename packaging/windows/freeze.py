"""Compile one isolated Windows directory build. Never collect the checkout."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGE = ROOT / "src" / "unimm"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
MODULES = (
    "__init__ __main__ board board_data board_health board_server cli ledger "
    "mcp model observations render security storage"
).split()
ASSETS = ("board.css", "board.js", "fictional.json")


def stage(folder):
    """Copy only known modules/assets. Adapt the displayed commands, never user text."""
    package = folder / "unimm"
    package.mkdir(parents=True, exist_ok=False)
    for name in MODULES:
        source = PACKAGE / (name + ".py")
        code = source.read_text("utf-8")
        if name in ("cli", "board_data"):
            count = 3 if name == "cli" else 1
            if code.count("python -m unimm ") != count:
                raise ValueError(f"Check the Windows command hints in {name}")
            code = code.replace("python -m unimm ", r".\\unimm.exe ")
        (package / source.name).write_text(code, encoding="utf-8")
    for asset in ASSETS:
        shutil.copyfile(PACKAGE / asset, package / asset)
    guide = package / "board.js"
    board = guide.read_text(encoding="utf-8")
    for old, new in [
        ("从源码仓库运行时，请把 . 换成对应空间的路径。",
         "请在程序文件夹打开 PowerShell，把参数 . 换成带引号的工作区路径。"),
        ("From a checkout, replace it with the space path.",
         "Open PowerShell in the app folder and replace the dot argument with the quoted space path."),
    ]:
        if board.count(old) != 1:
            raise ValueError("Check the packaged approval instructions")
        board = board.replace(old, new)
    guide.write_text(board, encoding="utf-8", newline="\n")
    entry = folder / "launcher.py"
    shutil.copyfile(HERE / entry.name, entry)
    return entry


def version_file(directory):
    version = tuple(map(int, VERSION.split("."))) + (0,)
    fields = {"CompanyName": "UniShineAI", "FileDescription": "UniMM local project memory",
              "FileVersion": VERSION, "InternalName": "unimm", "OriginalFilename": "unimm.exe",
              "ProductName": "UniMM", "ProductVersion": VERSION}
    strings = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in fields.items())
    path = directory / "version.txt"
    path.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={version}, prodvers={version},"
        " mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),"
        f" kids=[StringFileInfo([StringTable('040904b0', [{strings}])]),"
        " VarFileInfo([VarStruct('Translation', [1033, 1200])])])", encoding="utf-8")
    return path


def build(tool, output, icon, cache):
    if sys.platform != "win32" or sys.maxsize < 2**32 or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Use a 64-bit Windows CPython 3.12 build environment")
    if not icon.is_file():
        raise ValueError("Missing UniMM icon")
    output.mkdir(parents=True, exist_ok=False)
    entry = stage(output / "source")
    src = entry.parent
    dist = output / "dist"
    # These variables affect this compiler process only. No changes to Windows PATH.
    env = {k: v for k, v in os.environ.items() if k.upper() not in (
        "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE")}
    env.update(PYTHONNOUSERSITE="1", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               NUITKA_CACHE_DIR=str(cache), PYINSTALLER_CONFIG_DIR=str(cache / "pyinstaller"))
    env.setdefault("PROCESSOR_ARCHITECTURE", "AMD64")
    env.setdefault("NUMBER_OF_PROCESSORS", str(os.cpu_count() or 1))
    cmd = [sys.executable, "-B", "-m"]
    if tool == "pyinstaller":
        cmd += ["PyInstaller", "--onedir", "--noupx", "--name", "unimm", "--console",
                "--icon", str(icon), "--version-file", str(version_file(output)),
                "--workpath", str(output / "work"), "--specpath", str(output),
                "--distpath", str(dist), "--paths", str(src)]
        for asset in ASSETS:
            cmd += ["--add-data", f"{src / 'unimm' / asset}{os.pathsep}unimm"]
        exe = dist / "unimm" / "unimm.exe"
    else:
        cmd += ["nuitka", "--mode=standalone", "--mingw64", "--jobs=6",
                "--assume-yes-for-downloads", "--output-filename=unimm.exe",
                f"--output-dir={dist}", f"--windows-icon-from-ico={icon}",
                "--company-name=UniShineAI", "--product-name=UniMM",
                "--file-description=UniMM local project memory",
                f"--file-version={VERSION}.0", f"--product-version={VERSION}.0"]
        for asset in ASSETS:
            cmd += [f"--include-data-files={src / 'unimm' / asset}=unimm/{asset}"]
        exe = dist / "launcher.dist" / "unimm.exe"
    subprocess.run(cmd + [str(entry)], cwd=src, env=env, check=True)
    if not exe.is_file():
        raise RuntimeError("Expected distribution entry point is absent")
    print(exe)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=("pyinstaller", "nuitka"))
    parser.add_argument("--output", type=Path, required=True, help="new build folder")
    parser.add_argument("--icon", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    arguments = parser.parse_args()
    build(arguments.tool, arguments.output.resolve(), arguments.icon.resolve(),
          arguments.cache.resolve())
