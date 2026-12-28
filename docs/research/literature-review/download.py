"""Download the screened versions listed in literature.bib."""

import argparse
import re
import sys
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def catalogue():
    # Only read the entry headers and single-line URL fields used in this file.
    text = (ROOT / "literature.bib").read_text(encoding="utf-8")
    records = {}
    for entry in re.split(r"(?m)^@", text)[1:]:
        header = re.match(r"\w+\{([\w-]+),", entry)
        if not header or header[1] in records:
            raise ValueError(f"Invalid or duplicate entry: {entry.splitlines()[0]}")
        links = dict(
            re.findall(r"(?m)^\s*(url|pdf)\s*=\s*\{(https://[^}\s]+)\}", entry)
        )
        if "url" not in links:
            raise ValueError(f"Missing source URL: {header[1]}")
        records[header[1]] = links
    if not records:
        raise ValueError("No bibliography entries found")
    return records


def download(url, destination):
    with (
        urlopen(url, timeout=45) as response,
        NamedTemporaryFile(dir=destination.parent) as tmp,
    ):
        if response.read(5) != b"%PDF-":
            raise ValueError("not a PDF")
        tmp.write(b"%PDF-")
        while chunk := response.read(65536):
            tmp.write(chunk)
        tmp.seek(max(0, tmp.tell() - 1024))
        if b"%%EOF" not in tmp.read():
            raise ValueError("incomplete PDF")
        # Publish only complete files, without overwriting a concurrent download.
        tmp.flush()
        destination.hardlink_to(tmp.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="*", help="BibTeX citation keys")
    parser.add_argument("--all", action="store_true", help="download all candidates")
    args = parser.parse_args()
    if args.all == bool(args.keys):
        parser.error("provide citation keys or --all")
    records = catalogue()
    unknown = set(args.keys) - records.keys()
    if unknown:
        parser.error("unknown keys: " + ", ".join(sorted(unknown)))

    folder = ROOT / "papers"
    folder.mkdir(exist_ok=True)
    failed = False
    for key in records if args.all else args.keys:
        path = folder / f"{key}.pdf"
        links = records[key]
        if path.exists():
            print(f"{key}: already present")
            continue
        try:
            if "pdf" not in links:
                raise ValueError("no PDF link")
            download(links["pdf"], path)
            print(f"{key}: downloaded")
        except (OSError, HTTPException, ValueError) as error:
            print(f"{key}: {error}; see {links['url']}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
