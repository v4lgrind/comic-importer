import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from .config import SEVEN_ZIP
from .i18n import tr

IMAGE_RE = re.compile(r"\.(jpe?g|png|webp|gif|avif|jxl)$", re.IGNORECASE)


class ConversionError(Exception):
    pass


def _run(cmd: list[str], what: str) -> str:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    except (subprocess.CalledProcessError, OSError) as e:
        raise ConversionError(tr("convert.failed", what=what)) from e


def _count_images(names) -> int:
    return sum(1 for n in names if IMAGE_RE.search(n))


def _zip_dir(folder: Path, out: Path) -> None:
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for p in files:
            z.write(p, p.relative_to(folder).as_posix())


def _check(out: Path, expected: int) -> None:
    try:
        with zipfile.ZipFile(out) as z:
            bad = z.testzip()
            got = _count_images(z.namelist())
    except zipfile.BadZipFile as e:
        raise ConversionError(tr("convert.bad_cbz")) from e
    if bad is not None:
        raise ConversionError(tr("convert.corrupt_cbz", bad=bad))
    if got == 0 or got != expected:
        raise ConversionError(tr("convert.page_count", got=got, expected=expected))


def to_cbz(src: Path, workdir: Path, seven_zip: Path = SEVEN_ZIP) -> Path:
    workdir.mkdir(parents=True, exist_ok=True)
    out = workdir / f"{src.stem}.cbz"
    ext = src.suffix.lower()

    # l'extension ne suffit pas : des packs contiennent des RAR renommés en .cbz
    if ext == ".cbz" and zipfile.is_zipfile(src):
        try:
            with zipfile.ZipFile(src) as z:
                expected = _count_images(z.namelist())
        except (zipfile.BadZipFile, OSError) as e:
            raise ConversionError(tr("convert.unreadable_cbz")) from e
        shutil.copyfile(src, out)
        _check(out, expected)
        return out

    extract = Path(tempfile.mkdtemp(dir=workdir))
    try:
        if ext in (".cbr", ".cb7", ".cbz"):
            listing = _run([str(seven_zip), "l", "-slt", str(src)], tr("convert.read_archive"))
            names = [l[7:] for l in listing.splitlines() if l.startswith("Path = ")][1:]
            expected = _count_images(names)
            _run([str(seven_zip), "x", "-y", "-bso0", "-bsp0", f"-o{extract}", str(src)], tr("convert.extract_archive"))
        elif ext == ".pdf":
            info = _run(["pdfinfo", str(src)], tr("convert.read_pdf"))
            m = re.search(r"^Pages:\s+(\d+)", info, re.MULTILINE)
            expected = int(m.group(1)) if m else 0
            _run(["pdfimages", "-all", str(src), str(extract / "page")], tr("convert.extract_pdf"))
        else:
            raise ConversionError(tr("convert.unsupported_format", ext=ext))
        _zip_dir(extract, out)
    finally:
        shutil.rmtree(extract, ignore_errors=True)
    _check(out, expected)
    return out
