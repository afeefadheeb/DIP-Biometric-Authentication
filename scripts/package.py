"""Create a submission bundle using an explicit allowlist; never include biometrics/secrets."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / "output" / "PalmTrace_Source_and_Docs.zip"
    target.parent.mkdir(exist_ok=True)
    files = []
    for folder in ["palm_auth", "scripts", "tests", "docs", "output/pdf"]:
        files.extend(p for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    files.extend(ROOT / name for name in ["app.py","README.md","requirements.txt","requirements-dev.txt",
        "requirements-report.txt","schema.sql","config.example.json","data.example.csv",".gitignore",
         ".gitattributes",".streamlit/config.toml","models/hand_landmarker.task","Start PalmTrace.bat","Setup PalmTrace.bat"])
    with ZipFile(target,"w",ZIP_DEFLATED) as archive:
        for path in sorted(set(files)):
            archive.write(path,"PalmTrace/"+path.relative_to(ROOT).as_posix())
    with ZipFile(target) as archive:
        if archive.testzip():
            raise RuntimeError("Archive integrity check failed.")
        names = archive.namelist()
        if any("/private/" in name or name.endswith((".sqlite3",".key",".pyc")) for name in names):
            raise RuntimeError("Unexpected private/runtime file in submission archive.")
    print(f"Created {target} ({target.stat().st_size:,} bytes, {len(files)} files)")


if __name__ == "__main__":
    main()
