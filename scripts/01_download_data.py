"""
Step 1: Download Patent Data from USPTO PatentsView (Open Data Portal)
=======================================================================
Downloads the required TSV files from the USPTO Open Data Portal (ODP).
PatentsView migrated from patentsview.org to data.uspto.gov on March 20, 2026.

Files used:
  - g_patent.tsv.zip                  -> patent metadata
  - g_patent_abstract.tsv.zip         -> patent abstracts
  - g_application.tsv.zip             -> filing dates
  - g_inventor_disambiguated.tsv.zip  -> inventor data
  - g_assignee_disambiguated.tsv.zip  -> company/assignee data
  - g_location_disambiguated.tsv.zip  -> country/location data
"""

import os
import sys
import time
import zipfile
import requests
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────────────────
# Updated base URL: PatentsView moved to USPTO Open Data Portal (March 2026)
BASE_URL = "https://data.uspto.gov/bulkdata/datasets/pvgpatdis/files"

# Fallback: legacy PatentsView URL (may still work for some files)
FALLBACK_URL = "https://s3.amazonaws.com/data.patentsview.org/download"

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

FILES_TO_DOWNLOAD = [
    "g_patent.tsv.zip",
    "g_patent_abstract.tsv.zip",
    "g_application.tsv.zip",
    "g_inventor_disambiguated.tsv.zip",
    "g_assignee_disambiguated.tsv.zip",
    "g_location_disambiguated.tsv.zip",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/octet-stream,*/*",
}

MAX_RETRIES = 3
RETRY_DELAY = 5  # seconds between retries


# ── Helpers ───────────────────────────────────────────────────────────────────
def validate_zip(path: Path) -> bool:
    """Return True if the file at path is a valid zip archive."""
    try:
        with zipfile.ZipFile(path, "r") as z:
            bad = z.testzip()
            return bad is None
    except zipfile.BadZipFile:
        return False


def download_file(filename: str) -> Path:
    """
    Download a single file with retry logic and URL fallback.
    Validates the downloaded file is a real zip before returning.
    """
    dest = RAW_DIR / filename

    # Skip if already downloaded AND valid
    if dest.exists():
        if validate_zip(dest):
            print(f"  [skip] {filename} already downloaded and valid.")
            return dest
        else:
            print(f"  [warn] {filename} exists but is corrupt — re-downloading.")
            dest.unlink()

    urls_to_try = [
        f"{BASE_URL}/{filename}",
        f"{FALLBACK_URL}/{filename}",
    ]

    for url in urls_to_try:
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                print(f"  [download] {filename} (attempt {attempt}) from:")
                print(f"             {url}")

                with requests.get(
                    url, stream=True, timeout=300, headers=HEADERS
                ) as r:
                    # Check HTTP status
                    if r.status_code == 404:
                        print(f"  [warn] 404 Not Found at this URL — trying next.")
                        break  # Move to fallback URL immediately
                    r.raise_for_status()

                    # Check content type — reject HTML error pages
                    content_type = r.headers.get("Content-Type", "")
                    if "text/html" in content_type:
                        print(
                            f"  [warn] Server returned HTML instead of a file "
                            f"(Content-Type: {content_type}). "
                            f"URL may be wrong or require authentication."
                        )
                        break  # Move to fallback URL

                    total = int(r.headers.get("content-length", 0))
                    downloaded = 0

                    with open(dest, "wb") as f:
                        for chunk in r.iter_content(chunk_size=1024 * 256):
                            if chunk:
                                f.write(chunk)
                                downloaded += len(chunk)
                                if total:
                                    pct = downloaded / total * 100
                                    print(f"\r    {pct:.1f}%", end="", flush=True)
                    print()  # newline after progress

                # Validate the downloaded file is actually a zip
                if not validate_zip(dest):
                    print(
                        f"  [error] Downloaded file is not a valid zip. "
                        f"Deleting and retrying..."
                    )
                    dest.unlink()
                    time.sleep(RETRY_DELAY)
                    continue

                print(f"  [ok] {filename} downloaded successfully.")
                return dest

            except requests.exceptions.Timeout:
                print(f"  [error] Timeout on attempt {attempt}.")
            except requests.exceptions.ConnectionError as e:
                print(f"  [error] Connection error on attempt {attempt}: {e}")
            except requests.exceptions.HTTPError as e:
                print(f"  [error] HTTP error on attempt {attempt}: {e}")

            if attempt < MAX_RETRIES:
                print(f"  Retrying in {RETRY_DELAY}s...")
                time.sleep(RETRY_DELAY)

    # All URLs and retries failed
    raise RuntimeError(
        f"Failed to download '{filename}' from all sources.\n"
        f"Please visit https://patentsview.org/download/data-download-tables\n"
        f"or https://data.uspto.gov/bulkdata/datasets/pvgpatdis/files\n"
        f"and download the file manually into: {RAW_DIR.resolve()}"
    )


def extract_zip(zip_path: Path) -> None:
    """Extract a zip archive into RAW_DIR."""
    print(f"  [extract] {zip_path.name} ...")
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(RAW_DIR)
    print(f"  [ok] Extracted to {RAW_DIR}/")


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("Patent Data Downloader")
    print("=" * 60)
    print(f"Saving files to: {RAW_DIR.resolve()}\n")

    failed = []

    for fname in FILES_TO_DOWNLOAD:
        tsv_name = fname.replace(".zip", "")
        tsv_path = RAW_DIR / tsv_name

        if tsv_path.exists():
            print(f"  [skip] {tsv_name} already extracted.")
            continue

        try:
            zip_path = download_file(fname)
            extract_zip(zip_path)
        except RuntimeError as e:
            print(f"\n  [FAILED] {fname}\n  {e}\n")
            failed.append(fname)

    print("\n" + "=" * 60)
    if failed:
        print(f"⚠️  {len(failed)} file(s) failed to download:")
        for f in failed:
            print(f"   - {f}")
        print(
            "\nPlease download them manually from:\n"
            "  https://patentsview.org/download/data-download-tables\n"
            "and place the .zip files in:\n"
            f"  {RAW_DIR.resolve()}\n"
            "Then re-run this script to extract them."
        )
        sys.exit(1)
    else:
        print("✅ All files downloaded and extracted to data/raw/")
