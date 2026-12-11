"""Fetch the official landmark-only model; all recognition remains local."""
from pathlib import Path
import hashlib
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
EXPECTED_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"


def main():
    target = ROOT / "models" / "hand_landmarker.task"
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        temporary = target.with_suffix(".download")
        print("Downloading official MediaPipe Hand Landmarker model...")
        with urllib.request.urlopen(URL, timeout=90) as response:
            data = response.read(20*1024*1024)
        temporary.write_bytes(data)
        if not zipfile.is_zipfile(temporary):
            temporary.unlink()
            raise RuntimeError("Downloaded model is not a valid task bundle.")
        if hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
            temporary.unlink()
            raise RuntimeError("Model checksum mismatch. Inspect the upstream model before changing the pinned hash.")
        temporary.replace(target)
    checksum = hashlib.sha256(target.read_bytes()).hexdigest()
    if checksum != EXPECTED_SHA256:
        raise RuntimeError("Existing model checksum mismatch. Remove the damaged model and run setup again.")
    print(f"Model ready: {target}\nSHA-256: {checksum}")
    print("Start with: python -m streamlit run app.py")


if __name__ == "__main__":
    main()
