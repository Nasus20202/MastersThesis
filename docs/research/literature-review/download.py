"""Download the reviewed PDFs or the wider preliminary collection."""

import argparse
import csv
import hashlib
import re
import sys
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent


def catalogue(filename="literature.bib"):
    # Only read the entry headers and single-line URL fields used in this file.
    text = (ROOT / filename).read_text(encoding="utf-8")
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
    request = Request(
        url,
        headers={
            "User-Agent": "MastersThesis-LiteratureReview/1.0 (+https://github.com/Nasus20202/MastersThesis)",
        },
    )
    with (
        urlopen(request, timeout=45) as response,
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


def local_import(records, folder):
    with (ROOT / "search-results/extraction.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        hashes = {r["citation_key"]: r["sha256"] for r in csv.DictReader(f)}
    if hashes.keys() != records.keys():
        raise ValueError("review.bib and extraction.csv have different citation keys")
    text = (ROOT / "review.bib").read_text(encoding="utf-8")
    for key, links in records.items():
        path = folder / f"{key}.pdf"
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[key]:
            raise ValueError(
                f"{path.name} differs from the reviewed version; check {links['url']}"
            )
        # Zotero resolves file paths relative to the imported bibliography.
        text, replaced = re.subn(
            r"(?m)^  pdf\s*=\s*\{" + re.escape(links["pdf"]) + r"\}",
            "  file = {:" + path.name + ":application/pdf}",
            text,
        )
        if replaced != 1:
            raise ValueError(f"Expected one PDF field for {key} in review.bib")
    target = folder / "review-local.bib"
    target.write_text(text, encoding="utf-8")
    print(f"Zotero import with local PDFs: {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="*", help="BibTeX citation keys")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--all", action="store_true", help="download all preliminary candidates"
    )
    group.add_argument(
        "--review", action="store_true", help="download only the review collection"
    )
    args = parser.parse_args()
    if (args.all or args.review) == bool(args.keys):
        parser.error("provide citation keys, --review or --all")
    records = catalogue("review.bib") if args.review else catalogue()
    if args.keys:
        records.update(catalogue("review.bib"))
    unknown = set(args.keys) - records.keys()
    if unknown:
        parser.error("unknown keys: " + ", ".join(sorted(unknown)))

    folder = ROOT / "papers"
    folder.mkdir(exist_ok=True)
    failed = False
    for key in args.keys or records:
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
    if args.review and not failed:
        try:
            local_import(records, folder)
        except (OSError, ValueError) as error:
            print(error, file=sys.stderr)
            return 1
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
