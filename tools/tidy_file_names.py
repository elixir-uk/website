"""Renames files in assets/uploads that carry the old site's size endings (-1024x683, -scaled, @1000x)
and updates every page, data file and list that names them. Where two files end up with the same name,
the larger one is kept. Safe to run again: it only touches names that still have an ending.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from sitebuild.common import clean_file_name  # noqa: E402

UP = ROOT / 'assets/uploads'
renames = {}
for p in sorted(UP.iterdir()):
    new = clean_file_name(p.name)
    if new == p.name:
        continue
    target = UP / new
    if target.exists() and target.stat().st_size >= p.stat().st_size:
        p.unlink()
    else:
        p.replace(target)
    renames[p.name] = new
if renames:
    for f in [*ROOT.glob('collections/**/*.md'), *ROOT.glob('_records/**/*.md'), *ROOT.glob('_data/*.json'),
              *ROOT.glob('_data/*.yml'), *ROOT.glob('*.html'), *ROOT.glob('*/index.html'), *ROOT.glob('_includes/*.html'),
              *ROOT.glob('_layouts/*.html')]:
        t = f.read_text()
        n = t
        for old, new in renames.items():
            n = n.replace(f'/assets/uploads/{old}', f'/assets/uploads/{new}')
        if n != t:
            f.write_text(n)
print(f'{len(renames)} file names tidied')
