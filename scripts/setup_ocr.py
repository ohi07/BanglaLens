"""Provision the same Bengali model for native, Docker and CI installations."""

import gzip
import hashlib
import io
import shutil
import tarfile
from pathlib import Path
from urllib.request import urlopen

URL = "https://registry.npmjs.org/@tesseract.js-data/ben/-/ben-1.0.0.tgz"
SHA256 = "0b3319da916ce374b1863955d1d61e2aebdebe37bf4e0dbfa59c8596f6d2e57f"
TARGET = Path(__file__).resolve().parents[1] / ".tessdata"


def main():
    english = next(Path("/usr/share/tesseract-ocr").glob("*/tessdata/eng.traineddata"), None)
    if english is None:
        raise SystemExit("Install tesseract-ocr-eng before running this script.")
    TARGET.mkdir(exist_ok=True)
    bengali = TARGET / "ben.traineddata"
    if not bengali.exists() or hashlib.sha256(bengali.read_bytes()).hexdigest() != SHA256:
        with urlopen(URL, timeout=45) as response:
            package = io.BytesIO(response.read(16 * 1024 * 1024))
        with tarfile.open(fileobj=package, mode="r:gz") as archive:
            member = archive.extractfile("package/4.0.0_best_int/ben.traineddata.gz")
            with gzip.GzipFile(fileobj=member) as model:
                data = model.read(16 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise SystemExit("Bengali language model checksum mismatch.")
        bengali.write_bytes(data)
    shutil.copyfile(english, TARGET / english.name)
    print("Verified Bengali language data and installed English data in", TARGET)


if __name__ == "__main__":
    main()
