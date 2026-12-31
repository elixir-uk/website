"""Image resizing. Every photo or logo the templates show goes through here.

Photos are downloaded once (cached in .cache/images), resized and converted to WebP in assets/img,
and given their real width and height, so the browser keeps their proportions and nothing is squashed.
SVGs and files already copied into assets/uploads are served as they are – except SVG logos, which are trimmed to
the drawing itself (most were made on a square canvas with a wide empty margin, so wide logos showed tiny).
Sharing pictures (the preview LinkedIn, Bluesky or Slack show for a link) are cropped to 1200 × 630 and saved as JPEG,
which every site reads.
If an image cannot be fetched, the original address is used and the problem is listed in the build summary.
"""
import concurrent.futures as cf
import hashlib
import pathlib
import re

from PIL import Image

from .common import REPORT, ROOT, clean_file_name, fetch

CACHE = ROOT / '.cache/images'
OUT = ROOT / 'assets/img'
LOCAL_COPIES = ROOT / 'assets/uploads'
SHARE = (1200, 630)     # sharing picture: width, height
SIZES = {               # name: (small width, large width)
    'photo': (640, 1600),
    'person': (160, 440),
    'logo': (400, 800),
}
_local_names = {p.name for p in LOCAL_COPIES.iterdir()} if LOCAL_COPIES.exists() else set()


def readable(src, length=8):
    """File name for a prepared copy: the original name first, so it's easy to recognise, then a short fingerprint
    of the source address, which keeps two files with the same name apart and changes when the source changes."""
    stem = re.sub(r'\.[a-z0-9]+$', '', src.split('?')[0].split('#')[0].rstrip('/').rsplit('/', 1)[-1].lower())
    stem = re.sub(r'[^a-z0-9]+', '-', stem).strip('-')[:60].strip('-') or 'image'
    return f"{stem}-{hashlib.sha1(src.encode()).hexdigest()[:length]}"


def trimmed_svg(path):
    """A copy of an SVG logo whose canvas (viewBox) fits the drawing, with a hair of margin so strokes are not cut.
    Returns the new file's address, or None when the drawing can't be measured (the original is then used)."""
    try:
        from svgelements import SVG
        text = path.read_text()
        # Readable name first; the short fingerprint changes with the file, so browsers never keep an old version.
        out = OUT / f"{path.stem}-{hashlib.sha1(text.encode()).hexdigest()[:8]}.svg"
        if out.exists():
            return f'/assets/img/{out.name}'
        svg = SVG.parse(str(path), reify=True)
        box = svg.bbox()
        if not box:
            return None
        # bbox() is in the rendered size; turn it back into the file's own units
        vb = svg.viewbox
        sx = (vb.width / svg.width) if vb and svg.width else 1
        sy = (vb.height / svg.height) if vb and svg.height else 1
        x0, y0 = box[0] * sx + (vb.x if vb else 0), box[1] * sy + (vb.y if vb else 0)
        w, h = (box[2] - box[0]) * sx, (box[3] - box[1]) * sy
        if w <= 0 or h <= 0:
            return None
        pad = max(w, h) * 0.02
        view = f'{x0 - pad:.2f} {y0 - pad:.2f} {w + 2 * pad:.2f} {h + 2 * pad:.2f}'
        head = re.search(r'<svg\b[^>]*>', text)
        tag = re.sub(r'\s(width|height|viewBox)="[^"]*"', '', head.group(0))
        tag = tag[:-1].rstrip('/').rstrip() + f' viewBox="{view}">'
        OUT.mkdir(parents=True, exist_ok=True)
        out.write_text(text[:head.start()] + tag + text[head.end():])
        return f'/assets/img/{out.name}'
    except Exception as e:                      # an unusual file: keep the original rather than stop the build
        REPORT.warn(str(path.name), f'logo could not be trimmed ({e}); shown with its own margins')
        return None


def local_asset(src):
    """An old-site upload that has been copied into assets/uploads -> its local address."""
    if not src:
        return src
    m = re.search(r'elixiruknode\.org/wp-content/uploads/.+/([^/?#]+)$', src)
    name = clean_file_name(m.group(1)) if m else None
    if name and name in _local_names:
        return f'/assets/uploads/{name}'
    return src


class Images:
    def __init__(self):
        self.jobs = {}          # (src, kind) -> placeholder dict, filled in by process()

    def get(self, src, kind='photo'):
        """Returns {'small': {src, w, h}, 'large': {src, w, h}} – filled in once process() has run."""
        if not src:
            return None
        key = (src, kind)
        if key not in self.jobs:
            self.jobs[key] = {'small': {'src': src, 'w': None, 'h': None}, 'large': {'src': src, 'w': None, 'h': None}}
        return self.jobs[key]

    def share(self, src):
        """A sharing picture for a page -> {'src', 'w', 'h'}; src stays None when the image can't be used."""
        if not src or src.lower().split('?')[0].endswith('.svg'):
            return None
        key = (src, 'share')
        if key not in self.jobs:
            self.jobs[key] = {'src': None, 'w': SHARE[0], 'h': SHARE[1]}
        return self.jobs[key]

    def process(self):
        OUT.mkdir(parents=True, exist_ok=True)
        CACHE.mkdir(parents=True, exist_ok=True)
        with cf.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda item: self._one(*item), self.jobs.items()))
        REPORT.note(f'{len(self.jobs)} images prepared')

    def _original(self, src):
        """The image file on disk: a repository file, or the downloaded copy (fetched once). None if it can't be had."""
        if src.startswith('/'):
            original = ROOT / src.lstrip('/')
            if not original.exists():
                REPORT.error(src, 'image file not found in the repository')
                return None
            return original
        original = CACHE / hashlib.sha1(src.encode()).hexdigest()
        if not original.exists():
            try:
                original.write_bytes(fetch(src))
            except Exception as e:
                REPORT.warn(src, f'image could not be downloaded ({e}); using the original address')
                return None
        return original

    def _share(self, src, slot):
        """1200 × 630 JPEG. Wide pictures are cropped to fill it from the middle; squarer ones (logos, drawings)
        are shown whole on white, so nothing important is cut off."""
        original = self._original(local_asset(src))
        if not original:
            return
        out = OUT / f'{readable(src)}-share.jpg'
        try:
            if not out.exists():
                w, h = SHARE
                with Image.open(original) as im:
                    im = im.convert('RGBA')
                    flat = Image.new('RGB', (w, h), (255, 255, 255))
                    if im.width / im.height >= 1.5:
                        scale = max(w / im.width, h / im.height)
                        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
                        left, top = (im.width - w) // 2, (im.height - h) // 2
                        part = im.crop((left, top, left + w, top + h))
                        flat.paste(part, mask=part.split()[3])
                    else:
                        im.thumbnail((w - 120, h - 80), Image.LANCZOS)
                        flat.paste(im, ((w - im.width) // 2, (h - im.height) // 2), mask=im.split()[3])
                    flat.save(out, 'JPEG', quality=82, optimize=True, progressive=True)
            slot['src'] = f'/assets/img/{out.name}'
        except Exception as e:
            REPORT.warn(src, f'sharing picture could not be made ({e})')

    def _one(self, key, slot):
        src, kind = key
        if kind == 'share':
            return self._share(src, slot)
        local = local_asset(src)
        if local.lower().split('?')[0].endswith('.svg') and local.startswith('http'):
            # A remote SVG (Baserow serves SVGs as plain downloads, which an <img> won't show): copy it here
            out = OUT / f"{readable(src)}.svg"
            if not out.exists():
                try:
                    out.write_bytes(fetch(src))
                except Exception as e:
                    REPORT.warn(src, f'image could not be downloaded ({e}); using the original address')
                    return
            local = f'/assets/img/{out.name}'
        if kind == 'logo' and local.lower().endswith('.svg') and local.startswith('/'):
            trimmed = trimmed_svg(ROOT / local.lstrip('/'))
            if trimmed:
                local = trimmed
        if local.lower().endswith('.svg') or (local != src):
            # SVGs and repo copies: served as they are; rasters get their real size
            for v in ('small', 'large'):
                slot[v]['src'] = local
            path = ROOT / local.lstrip('/')
            if not local.lower().endswith('.svg') and path.exists():
                with Image.open(path) as im:
                    for v in ('small', 'large'):
                        slot[v]['w'], slot[v]['h'] = im.size
            return
        original = self._original(src)
        if not original:
            return
        try:
            with Image.open(original) as im:
                im.load()
                if im.mode not in ('RGB', 'RGBA'):
                    im = im.convert('RGBA')
                name = readable(src)
                for v, width in zip(('small', 'large'), SIZES[kind]):
                    w = min(width, im.width)
                    h = round(im.height * w / im.width)
                    out = OUT / f'{name}-{w}.webp'
                    if not out.exists():
                        im.resize((w, h), Image.LANCZOS).save(out, 'WEBP', quality=78, method=5)
                    slot[v] = {'src': f'/assets/img/{out.name}', 'w': w, 'h': h}
        except Exception as e:
            REPORT.warn(src, f'image could not be read ({e}); using the original address')
