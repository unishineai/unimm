"""Make an offline installer and portable ZIP from a tested Windows directory build."""
import argparse
from hashlib import sha256
import importlib.metadata
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import zipfile

from freeze import ASSETS, HERE, ROOT, VERSION


SKILL_HASH = "d9385eca11a9b8ef05a618273ec43711479d4d9239b9b2bb035f381cb83ce4a2"
NOTICES = {
    "OpenSSL.txt": "7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a",
    "libffi.txt": "2c9c2acb9743e6b007b91350475308aee44691d96aa20eacef8e199988c8c388",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def files(root):
    for f in sorted(root.rglob("*")):
        if getattr(f.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Reparse point in build tree")
        if f.is_file():
            yield f


def checksums(root):
    entries = [f"{digest(f)}  {f.relative_to(root).as_posix()}\n" for f in files(root)
               if f != root / "SHA256SUMS.txt"]
    (root / "SHA256SUMS.txt").write_text("".join(entries), encoding="utf-8", newline="\n")


def runtime(src, dest, tool):
    # Both compilers write their deployable directory separately from their work files.
    internal = Path("_internal") if tool == "pyinstaller" else Path(".")
    permitted = {Path("unimm.exe")} | {internal / "unimm" / f for f in ASSETS}
    if tool == "pyinstaller":
        permitted.add(internal / "base_library.zip")
    for file in files(src):
        rel = file.relative_to(src)
        if rel in permitted:
            permitted.remove(rel)
        elif rel.parent != internal or rel.suffix.lower() not in (".dll", ".pyd"):
            raise ValueError(f"Unexpected build output: {rel}")
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, dest / rel)
    if permitted:
        raise ValueError(f"Missing runtime files: {permitted}")
    for asset in ASSETS:
        source = src.parent.parent / "source" / "unimm" / asset
        if digest(source) != digest(dest / internal / "unimm" / asset):
            raise ValueError("Packaged board or demo differs from compiler input")


def notices(dest, folder, tool):
    dest.mkdir()
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", dest / "Python.txt")
    for name, expected in NOTICES.items():
        if digest(folder / name) != expected:
            raise ValueError(f"Check upstream license file: {name}")
        shutil.copyfile(folder / name, dest / name)
    dist = importlib.metadata.distribution(tool)
    names = ("COPYING.txt",) if tool == "pyinstaller" else ("LICENSE.txt", "LICENSE-RUNTIME.txt")
    for name in names:
        notice, = [f for f in dist.files if f.name == name and "licenses" in f.parts]
        shutil.copyfile(dist.locate_file(notice), dest / f"{tool}-{name}")


def bundle(args):
    if digest(args.skill) != SKILL_HASH:
        raise ValueError("Skill ZIP changed since review")
    with zipfile.ZipFile(args.skill) as skill:
        if skill.namelist() != ["unimm-skill/", "unimm-skill/SKILL.md"] or skill.testzip():
            raise ValueError("Unexpected skill package")
    stem = f"UniMM-{VERSION}-windows-x64"
    payload = args.out / "payload"
    deliver = args.out / "delivery"
    args.out.mkdir(parents=True, exist_ok=False)
    payload.mkdir()
    deliver.mkdir()
    runtime(args.runtime, payload, args.tool)
    notices(payload / "licenses", args.notices, args.tool)
    shutil.copyfile(ROOT / "LICENSE", payload / "LICENSE.txt")
    shutil.copyfile(args.skill, payload / "unimm-skill.zip")
    # BOM and CRLF also work in legacy Windows Notepad.
    guide = (HERE / "快速上手.txt").read_text(encoding="utf-8-sig")
    (payload / "快速上手.txt").write_text(guide, encoding="utf-8-sig", newline="\r\n")
    checksums(payload)
    portable = deliver / f"{stem}-portable.zip"
    with zipfile.ZipFile(portable, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for file in files(payload):
            z.write(file, f"{portable.stem}/{file.relative_to(payload).as_posix()}")
    with zipfile.ZipFile(portable) as z:
        if z.testzip() or len(z.namelist()) != len(list(files(payload))):
            raise ValueError("Portable ZIP integrity check failed")
    subprocess.run([args.iscc, "/Qp", f"/DPayload={payload}", f"/DProductVersion={VERSION}",
                    f"/DIcon={args.icon}", f"/O{deliver}", str(HERE / "UniMM.iss")], check=True)
    installer = deliver / f"{stem}-setup.exe"
    if not installer.is_file():
        raise FileNotFoundError(installer)
    shutil.copyfile(payload / "快速上手.txt", deliver / "快速上手.txt")
    checksums(deliver)
    for f in (installer, portable, payload / "unimm.exe", payload / "unimm-skill.zip"):
        print(f"{f.name}  {f.stat().st_size}  {digest(f)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=("pyinstaller", "nuitka"), required=True)
    for flag in ("runtime", "skill", "out", "notices", "iscc", "icon"):
        parser.add_argument("--" + flag, required=True, type=lambda value: Path(value).resolve())
    bundle(parser.parse_args())
