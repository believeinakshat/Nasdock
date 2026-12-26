"""Write the page and its latest data into a folder that any website host can serve.

The copy needs no Python. Run this again after each market close to update it.
Check that your price provider allows public use before publishing. See "Putting it online" in the README.
"""
import argparse
from pathlib import Path

from nasdock.app import PAGES, WEB, Data


def export(folder: Path, files: dict[str, str]) -> int:
    """Write everything and return the number of files. Records of stocks no longer offered are removed."""
    folder = Path(folder)
    (folder / "record").mkdir(parents=True, exist_ok=True)
    for old in (folder / "record").glob("*.json"):
        if f"record/{old.name}" not in files:
            old.unlink()
    pages = {name for name, _ in PAGES.values()}
    for name in pages:
        (folder / name).write_bytes((WEB / name).read_bytes())
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return len(pages) + len(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="where to write the site, for example site")
    folder = parser.parse_args().folder
    print(f"Wrote {export(folder, Data().current())} files to {folder}")


if __name__ == "__main__":
    main()
