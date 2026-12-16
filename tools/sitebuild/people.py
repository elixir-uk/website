"""People come from Baserow at build time (tools/sitebuild/baserow.py): only rows with Public ticked and
Consent status "Given". The published profiles are also kept in _baserow/people/ (backup.py).

For offline work only, PEOPLE_SOURCE=sample swaps in the invented people in tools/sample/people.json.
Never publish a build made with them.
"""
from .common import ROOT, load_json, slugify


def from_sample():
    rows = load_json(ROOT / 'tools/sample/people.json')
    sel = lambda v: v.get('value') if isinstance(v, dict) else v
    out = []
    for r in rows:
        if sel(r.get('Website status')) != 'Consent given':
            continue
        name = f"{r['First name']} {r['Last name']}"
        out.append({
            'id': slugify(name), 'honorific': r.get('Title') or '', 'name': name, 'leads': [],
            'email': None, 'role': r.get('Job title') or '', 'institution': r.get('Institution') or '',
            'institutionSlug': None, 'institutionKind': None, 'bio': r.get('Bio') or '',
            'orcid': r.get('ORCID') or None, 'website': r.get('Website') or None, 'linkedin': r.get('LinkedIn') or None,
            'photo': r.get('Photo URL') or None,
            'governance': [sel(g) for g in r.get('Governance roles') or []],
            'status': 'Current member', 'related': r.get('Related') or {},
        })
    return out


def is_current(p):
    """Who appears in lists: not alumni; collaborators only if they hold a governance role (e.g. SIAB).
    Everyone keeps their own profile page."""
    return p['status'] != 'Alumni' and (p['status'] != 'Collaborator' or len(p['governance']) > 0)
