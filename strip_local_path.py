#!/usr/bin/env python3
"""
Remove the local folder path that Excel stores inside an .xlsx file.

Every time Excel saves a workbook, it writes the folder the file was saved in
into xl/workbook.xml (element x15ac:absPath). Anyone who downloads the file
can read it. Run this script right before you upload or commit the workbook,
after Excel is closed.

Standard library only. The workbook content (sheets, formulas, styles,
tables, pivots, charts) is copied byte for byte; only that one element is
removed.

Usage (run from the project root folder, Excel closed)
    python strip_local_path.py workbook\\TABULARIUM_Workbook.xlsx --check
    python strip_local_path.py workbook\\TABULARIUM_Workbook.xlsx
"""

import argparse
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

WORKBOOK_PART = "xl/workbook.xml"
# Excel 2013 and later wrap the path in a markup-compatibility block.
BLOCK = re.compile(
    rb"<mc:AlternateContent\b[^>]*>\s*<mc:Choice\b[^>]*>\s*<x15ac:absPath\b[^>]*/>\s*"
    rb"</mc:Choice>\s*</mc:AlternateContent>"
)
ELEMENT = re.compile(rb"<x15ac:absPath\b")


def read_part(path, name):
    with zipfile.ZipFile(path) as archive:
        return archive.read(name)


def has_path(path):
    return bool(ELEMENT.search(read_part(path, WORKBOOK_PART)))


def rewrite(src, dst, cleaned_workbook):
    """Copy every entry in its original order and compression, replacing only xl/workbook.xml."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = cleaned_workbook if info.filename == WORKBOOK_PART else zin.read(info.filename)
            zout.writestr(info, data, compress_type=info.compress_type)


def verify(src, dst):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
        if b.testzip() is not None:
            return "the new file failed the zip integrity test"
        if a.namelist() != b.namelist():
            return "the list of parts changed"
        for name in a.namelist():
            if name != WORKBOOK_PART and a.read(name) != b.read(name):
                return f"part {name} changed"
    if has_path(dst):
        return "the folder path is still present"
    return None


def main():
    parser = argparse.ArgumentParser(description="Remove the stored folder path from an Excel .xlsx file.")
    parser.add_argument("workbook", help="path to the .xlsx file, for example workbook\\TABULARIUM_Workbook.xlsx")
    parser.add_argument("--check", action="store_true", help="only report whether a folder path is stored")
    args = parser.parse_args()

    path = Path(args.workbook)
    if not path.is_file() or path.suffix.lower() != ".xlsx":
        print(f"Not an .xlsx file: {path}")
        return 1

    try:
        workbook_xml = read_part(path, WORKBOOK_PART)
    except (zipfile.BadZipFile, KeyError):
        print(f"Cannot read {path}. Is it a normal Excel workbook?")
        return 1

    found = bool(ELEMENT.search(workbook_xml))
    if args.check:
        print("Folder path stored in file: YES" if found else "Folder path stored in file: NO")
        return 0
    if not found:
        print("Folder path stored in file: NO. Nothing to change.")
        return 0

    cleaned, count = BLOCK.subn(b"", workbook_xml)
    if count != 1 or ELEMENT.search(cleaned):
        print("Unexpected layout inside the workbook. The file was NOT changed.")
        return 1

    handle, temp_name = tempfile.mkstemp(suffix=".xlsx", dir=path.parent)
    os.close(handle)
    temp = Path(temp_name)
    try:
        rewrite(path, temp, cleaned)
        problem = verify(path, temp)
        if problem:
            print(f"Check failed ({problem}). The file was NOT changed.")
            return 1
        os.replace(temp, path)
    except PermissionError:
        print("The file is in use. Close Excel and run the command again. The file was NOT changed.")
        return 1
    finally:
        if temp.exists():
            temp.unlink()

    print("Folder path removed. Run the command again with --check to confirm.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
