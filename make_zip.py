from pathlib import Path
import zipfile

base = Path(".")
archive = Path("HMSSPHARMA.zip")
if archive.exists():
    archive.unlink()

exclude_dirs = {".git", "archives", "__pycache__", "node_modules"}

def ok(p: Path) -> bool:
    parts = p.parts
    return not any(d in parts for d in exclude_dirs) and not p.name.endswith((".pyc", ".pyo"))

with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(base.rglob("*")):
        if p.is_dir() or not ok(p):
            continue
        z.write(p, p.relative_to(base))

print("CREATED", archive.name, archive.stat().st_size)
with zipfile.ZipFile(archive) as z:
    print("FILES", len(z.namelist()))
