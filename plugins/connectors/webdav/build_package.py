"""Build the standalone WebDAV connector zip application."""

from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def build(destination):
    package = Path(__file__).resolve().parent / "package"
    files = {
        child.relative_to(package).as_posix(): child.read_bytes()
        for child in sorted((package / "guize_webdav").glob("*.py"))
    }
    files["__main__.py"] = b"from guize_webdav.service import main\nmain()\n"
    with ZipFile(destination, "x") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, data)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
