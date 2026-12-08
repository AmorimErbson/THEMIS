"""Download the UCI Air Quality dataset into data/raw/.

The original archive is kept untouched next to the files extracted from it.
Existing files are never overwritten unless --force is given, and every
downloaded or extracted file is marked read-only to guard against accidental
edits.

Usage (from the project root):
    python -m src.download_data
    python -m src.download_data --force
"""

import argparse
import hashlib
import stat
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DATASET_PAGE_URL = "https://archive.ics.uci.edu/dataset/360/air+quality"
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/360/air+quality.zip"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ARCHIVE_PATH = RAW_DIR / "air_quality.zip"

REQUEST_TIMEOUT_SECONDS = 60


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_read_only(path: Path) -> None:
    """Mark a file as read-only for its owner."""
    path.chmod(stat.S_IREAD)


def make_writable(path: Path) -> None:
    """Remove the read-only flag so a file can be replaced."""
    path.chmod(stat.S_IREAD | stat.S_IWRITE)


def download_file(url: str, destination: Path) -> None:
    """Download a URL to a file, writing to a temporary name first.

    The temporary file is renamed only after the whole response has been
    written, so an interrupted download never leaves a truncated file under
    the final name.
    """
    temporary_path = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "themis-downloader/0.1"})

    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        expected_size = response.headers.get("Content-Length")
        with temporary_path.open("wb") as file:
            while chunk := response.read(1024 * 1024):
                file.write(chunk)

    actual_size = temporary_path.stat().st_size
    if expected_size is not None and actual_size != int(expected_size):
        temporary_path.unlink()
        raise IOError(
            f"Incomplete download: expected {expected_size} bytes, got {actual_size}."
        )

    temporary_path.replace(destination)


def verify_archive(archive_path: Path) -> list[str]:
    """Check that the file is a valid, uncorrupted zip archive.

    Returns the names of the files it contains.
    """
    if not zipfile.is_zipfile(archive_path):
        raise zipfile.BadZipFile(f"{archive_path.name} is not a zip archive.")

    with zipfile.ZipFile(archive_path) as archive:
        corrupted_member = archive.testzip()
        if corrupted_member is not None:
            raise zipfile.BadZipFile(f"Corrupted member in archive: {corrupted_member}")
        return [name for name in archive.namelist() if not name.endswith("/")]


def extract_archive(archive_path: Path, target_dir: Path, force: bool) -> list[Path]:
    """Extract every file of the archive into target_dir.

    A file that already exists with exactly the archived content is left
    alone. A file that exists with different content is only replaced when
    force is True; otherwise FileExistsError is raised, because it means the
    raw data no longer matches the original archive. Member names that would
    be written outside target_dir are refused.

    Returns the paths of all archive members in target_dir.
    """
    member_paths = []
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue

            destination = (target_dir / member.filename).resolve()
            if not destination.is_relative_to(target_dir.resolve()):
                raise ValueError(f"Unsafe path in archive: {member.filename}")

            content = archive.read(member)
            member_paths.append(destination)

            if destination.exists():
                if destination.read_bytes() == content:
                    print(f"Already extracted and unchanged: {destination.name}")
                    continue
                if not force:
                    raise FileExistsError(
                        f"{destination} differs from the copy inside the archive"
                    )
                make_writable(destination)

            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
            print(f"Extracted: {destination.name}")

    return member_paths


def print_manual_instructions() -> None:
    """Explain how to obtain the data by hand when the download fails."""
    print(
        "\nManual download:\n"
        f"  1. Open {DATASET_PAGE_URL}\n"
        "  2. Click 'Download' to get the zip archive.\n"
        f"  3. Save it as {ARCHIVE_PATH}\n"
        "  4. Run this script again: it will verify and extract the existing archive.",
        file=sys.stderr,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the UCI Air Quality dataset.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-download the archive and replace files already in data/raw/",
    )
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if ARCHIVE_PATH.exists() and not args.force:
        print(f"Archive already present, not downloading again: {ARCHIVE_PATH.name}")
    else:
        if ARCHIVE_PATH.exists():
            make_writable(ARCHIVE_PATH)
        print(f"Downloading {DOWNLOAD_URL}")
        try:
            download_file(DOWNLOAD_URL, ARCHIVE_PATH)
        except (urllib.error.URLError, TimeoutError, IOError) as error:
            print(f"Download failed: {error}", file=sys.stderr)
            print_manual_instructions()
            return 1

    try:
        member_names = verify_archive(ARCHIVE_PATH)
    except zipfile.BadZipFile as error:
        print(f"Archive check failed: {error}", file=sys.stderr)
        print_manual_instructions()
        return 1

    make_read_only(ARCHIVE_PATH)
    print(f"Archive OK, contains: {', '.join(member_names)}")

    try:
        extracted_paths = extract_archive(ARCHIVE_PATH, RAW_DIR, force=args.force)
    except FileExistsError as error:
        print(
            f"Refusing to overwrite: {error}\n"
            "Use --force to restore the raw files from the archive.",
            file=sys.stderr,
        )
        return 1

    print("\nFiles in data/raw/ (SHA-256):")
    for path in [ARCHIVE_PATH, *extracted_paths]:
        make_read_only(path)
        print(f"  {path.name:<22} {path.stat().st_size:>10,} bytes  {sha256_of(path)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
