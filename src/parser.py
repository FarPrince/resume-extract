"""Dependency-free .docx parsing for resumes and reference sheets.

Reads only word/document.xml and word/_rels/document.xml.rels from the
.docx zip archive. No third-party packages required.
"""
import re
import zipfile
from xml.etree import ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def _w(tag):
    return f"{{{W_NS}}}{tag}"


BIDI_CHARS = re.compile(
    "[‎‏‪‫‬‭‮⁦⁧⁨⁩]"
)


def strip_bidi(text):
    return BIDI_CHARS.sub("", text)


class Para:
    __slots__ = ("text", "columns", "bold", "bullet", "hyperlink_targets")

    def __init__(self, text, columns, bold, bullet, hyperlink_targets):
        self.text = text
        self.columns = columns
        self.bold = bold
        self.bullet = bullet
        self.hyperlink_targets = hyperlink_targets


# Uncompressed limit per XML part, so a crafted or broken .docx cannot exhaust memory.
MAX_PART_BYTES = 20 * 1024 * 1024


def _read_part(z, name):
    with z.open(name) as f:
        data = f.read(MAX_PART_BYTES + 1)
    if len(data) > MAX_PART_BYTES:
        raise ValueError(f"{name} is larger than {MAX_PART_BYTES // (1024 * 1024)} MB uncompressed")
    return data


def extract_hyperlinks(z):
    """Return dict {relationship_id: target} from an open .docx's document.xml.rels."""
    rels = {}
    if "word/_rels/document.xml.rels" not in z.namelist():
        return rels
    root = ET.fromstring(_read_part(z, "word/_rels/document.xml.rels"))
    for rel in root.findall(f"{{{REL_NS}}}Relationship"):
        rels[rel.get("Id")] = rel.get("Target")
    return rels


def is_bold(p_elem):
    """True if ANY run in the paragraph is bold."""
    for r in p_elem.findall(_w("r")):
        rpr = r.find(_w("rPr"))
        if rpr is not None and rpr.find(_w("b")) is not None:
            b = rpr.find(_w("b"))
            val = b.get(_w("val"))
            if val is None or val not in ("0", "false"):
                return True
    return False


def is_bullet(p_elem):
    ppr = p_elem.find(_w("pPr"))
    if ppr is None:
        return False
    return ppr.find(_w("numPr")) is not None


def get_text_and_columns(p_elem, rels):
    """Walk paragraph runs+tabs in document order.

    Returns (full_text, columns, hyperlink_targets) where columns is the
    text split on tab characters, and full_text has tabs as '\\t'.
    """
    parts = []
    hyperlink_targets = []

    def walk(elem, current_hyperlink_rid=None):
        tag = elem.tag
        if tag == _w("hyperlink"):
            rid = elem.get(f"{{{R_NS}}}id")
            for child in elem:
                walk(child, rid)
            return
        if tag == _w("t"):
            txt = elem.text or ""
            parts.append(txt)
            if current_hyperlink_rid and current_hyperlink_rid in rels:
                target = rels[current_hyperlink_rid]
                if target not in hyperlink_targets:
                    hyperlink_targets.append(target)
            return
        if tag == _w("tab"):
            parts.append("\t")
            return
        for child in elem:
            walk(child, current_hyperlink_rid)

    walk(p_elem)
    full_text = strip_bidi("".join(parts))
    columns = [c.strip() for c in full_text.split("\t") if c.strip() != ""]
    return full_text.strip(), columns, hyperlink_targets


def extract_paragraphs(docx_path):
    """Return list of Para objects for word/document.xml body paragraphs."""
    with zipfile.ZipFile(docx_path) as z:
        data = _read_part(z, "word/document.xml")
        rels = extract_hyperlinks(z)
    root = ET.fromstring(data)
    body = root.find(_w("body"))
    paras = []
    for p in body.findall(_w("p")):
        text, columns, hyperlink_targets = get_text_and_columns(p, rels)
        if text == "" and not columns:
            continue
        paras.append(
            Para(
                text=text,
                columns=columns,
                bold=is_bold(p),
                bullet=is_bullet(p),
                hyperlink_targets=hyperlink_targets,
            )
        )
    return paras


def is_section_header(para):
    # A bold bullet such as "GPA: 4.0" is all capitals too, but never a header.
    if not para.bold or para.bullet:
        return False
    if len(para.columns) > 1:
        return False
    text = para.text.strip()
    if not text:
        return False
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    return all(c.isupper() for c in letters)


_slug_re = re.compile(r"[^a-z0-9]+")


def slugify(text):
    text = (text or "").strip().lower()
    text = _slug_re.sub("-", text)
    return text.strip("-") or "item"


def unique_slug(base, used):
    slug = base
    n = 2
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    used.add(slug)
    return slug


def split_respecting_parens(text, sep=","):
    """Split text on sep, but not inside parentheses."""
    parts = []
    depth = 0
    current = []
    for ch in text:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            current.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    if current:
        parts.append("".join(current).strip())
    return [p for p in parts if p]


LABEL_VALUE_RE = re.compile(r"^([A-Za-z][A-Za-z /]{1,40}):\s*(.+)$")

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(\(?\+?\d[\d ()./-]{6,}\d\)?)")


def make_field(key, label, value, source="resume", order=0):
    return {
        "id": key,
        "key": key,
        "label": label,
        "value": value,
        "source": source,
        "order": order,
        "resumeValue": value if source == "resume" else None,
    }


def make_entry(entry_id, label, fields, source="resume"):
    return {"id": entry_id, "label": label, "fields": fields, "source": source}


def make_group(group_id, label, origin, repeatable, primary_field_key, entries):
    return {
        "id": group_id,
        "label": label,
        "origin": origin,
        "repeatable": repeatable,
        "primaryFieldKey": primary_field_key,
        "entries": entries,
    }


SECTION_ALIASES = {
    "EDUCATION": "education",
    "PROFESSIONAL EXPERIENCES": "professional-experiences",
    "PROFESSIONAL EXPERIENCE": "professional-experiences",
    "EXTRACURRICULAR EXPERIENCES": "extracurricular-experiences",
    "EXTRACURRICULAR EXPERIENCE": "extracurricular-experiences",
    "EXTRACURRICULAR ACTIVITIES": "extracurricular-experiences",
    "ADDITIONAL": "additional",
    "SKILLS & INTERESTS": "additional",
    "SKILLS AND INTERESTS": "additional",
}


def parse_header(paras, warnings):
    """First paragraph(s) before the first section header: name + contact line."""
    fields = []
    order = 0
    if not paras:
        warnings.append("Resume appears empty; no header found.")
        return fields

    name_para = paras[0]
    full_name = name_para.text.strip()
    if full_name:
        parts = full_name.split()
        first = parts[0] if parts else ""
        last = parts[-1] if len(parts) > 1 else ""
        fields.append(make_field("full_name", "Full Name", full_name, order=order))
        order += 1
        fields.append(make_field("first_name", "First Name", first, order=order))
        order += 1
        fields.append(make_field("last_name", "Last Name", last, order=order))
        order += 1
    else:
        warnings.append("Could not find a name on the first line of the resume.")

    contact_text = ""
    for p in paras[1:4]:
        if is_section_header(p):
            break
        if p.text.strip():
            contact_text = p.text.strip()
            break

    if contact_text:
        segments = [s.strip() for s in contact_text.split("|") if s.strip()]
        city = ""
        state = ""
        email = ""
        phone = ""
        for seg in segments:
            m = EMAIL_RE.search(seg)
            if m:
                email = m.group(0)
                continue
            m = PHONE_RE.search(seg)
            if m and any(c.isdigit() for c in seg):
                phone = seg.strip()
                continue
            if "," in seg:
                loc_parts = [x.strip() for x in seg.split(",")]
                city = loc_parts[0]
                state = loc_parts[1] if len(loc_parts) > 1 else ""
            elif not city:
                city = seg

        fields.append(make_field("city", "City", city, order=order))
        order += 1
        fields.append(make_field("state", "State", state, order=order))
        order += 1
        fields.append(make_field("email", "Email", email, order=order))
        order += 1
        fields.append(make_field("phone", "Phone", phone, order=order))
        order += 1
    else:
        warnings.append("Could not find a contact line under the name.")

    return fields


def _split_label_value(text):
    m = LABEL_VALUE_RE.match(text.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, None


def parse_education_section(paras, used_ids, warnings):
    entries = []
    current = None
    current_bullets = 0
    for p in paras:
        if p.bold and not p.bullet:
            org = p.columns[0] if p.columns else p.text
            location = p.columns[1] if len(p.columns) > 1 else ""
            entry_id = unique_slug(f"education__{slugify(org)}", used_ids)
            fields = [
                make_field(f"{entry_id}__school", "School", org, order=0),
                make_field(f"{entry_id}__location", "Location", location, order=1),
            ]
            current = make_entry(entry_id, org or "Education", fields)
            current_bullets = 0
            entries.append(current)
            continue

        if current is None:
            continue

        if p.bullet:
            label, value = _split_label_value(p.text)
            if label:
                key = f"{current['id']}__{slugify(label)}"
                order = len(current["fields"])
                current["fields"].append(make_field(key, label, value, order=order))
            else:
                key = f"{current['id']}__bullet_{current_bullets}"
                order = len(current["fields"])
                current["fields"].append(
                    make_field(key, f"Detail {current_bullets + 1}", p.text, order=order)
                )
                current_bullets += 1
        else:
            degree = p.columns[0] if p.columns else p.text
            dates = p.columns[1] if len(p.columns) > 1 else ""
            key = f"{current['id']}__degree"
            order = len(current["fields"])
            current["fields"].append(make_field(key, "Degree", degree, order=order))
            if dates:
                current["fields"].append(
                    make_field(f"{current['id']}__dates", "Dates", dates, order=order + 1)
                )

    return entries


_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATE_RANGE_RE = re.compile(rf"\b{_MONTH} \d{{4}}\s*[–—-]\s*(?:Present|{_MONTH} \d{{4}})")


def _is_title_line(para):
    return not para.bold and not para.bullet and bool(para.text.strip())


def _split_title_dates(text, columns):
    """A title line is "title<tab>dates", but a title long enough to wrap leaves
    the dates in the middle of it, sometimes with only spaces around them."""
    m = DATE_RANGE_RE.search(text)
    if not m:
        return (columns[0] if columns else text), (columns[1] if len(columns) > 1 else "")
    before, after = text[:m.start()].strip(), text[m.end():].strip()
    return " ".join(f"{before} {after}".split()), m.group(0)


def _build_experience_entries(paras, group_slug, used_ids):
    """Parser for Professional/Extracurricular sections (and unknown
    sections as a generic fallback). Handles dual-title entries: one org
    header followed by two title/date lines shares one bullet list, so
    trailing bullets attach to the most recently seen title line."""
    entries = []
    org_name = ""
    org_location = ""
    pending_titles = []

    def commit_bullet(text):
        if pending_titles:
            target = pending_titles[-1]
            n = target["_bullet_count"]
            key = f"{target['id']}__bullet_{n}"
            order = len(target["fields"])
            target["fields"].append(make_field(key, f"Bullet {n + 1}", text, order=order))
            target["_bullet_count"] += 1

    i = 0
    while i < len(paras):
        p = paras[i]
        i += 1
        if p.bold and not p.bullet:
            org_name = p.columns[0] if p.columns else p.text
            org_location = p.columns[1] if len(p.columns) > 1 else ""
            pending_titles = []
            continue

        if _is_title_line(p):
            title, dates = _split_title_dates(p.text, p.columns)
            # A quoted project title can run onto a second paragraph.
            while title.count("“") > title.count("”") and i < len(paras) and _is_title_line(paras[i]):
                title = f"{title} {paras[i].text.strip()}"
                i += 1
            entry_id = unique_slug(f"{group_slug}__{slugify(org_name)}__{slugify(title)}", used_ids)
            fields = [
                make_field(f"{entry_id}__organization", "Organization", org_name, order=0),
            ]
            if org_location:
                fields.append(make_field(f"{entry_id}__location", "Location", org_location, order=1))
            fields.append(make_field(f"{entry_id}__title", "Title", title, order=2))
            if dates:
                fields.append(make_field(f"{entry_id}__dates", "Dates", dates, order=3))
            entry = make_entry(entry_id, f"{title} — {org_name}" if org_name else title, fields)
            entry["_bullet_count"] = 0
            entries.append(entry)
            pending_titles.append(entry)
            continue

        if p.bullet:
            commit_bullet(p.text)

    for e in entries:
        e.pop("_bullet_count", None)

    return entries


def parse_additional_section(paras, used_ids, warnings, title="Additional"):
    fields = []
    order = 0
    entry_id = "additional__general"
    for p in paras:
        text = p.text.strip()
        if not text:
            continue
        label, value = _split_label_value(text)
        if not label:
            label, value = "Note", text
        base_key = f"{entry_id}__{slugify(label)}"
        key = unique_slug(base_key, used_ids)
        fields.append(make_field(key, label, value, order=order))
        order += 1

        for n, item in enumerate(split_respecting_parens(value), start=1):
            item_key = unique_slug(f"{key}-item", used_ids)
            fields.append(make_field(item_key, f"{label} {n}", item, order=order))
            order += 1

    return [make_entry(entry_id, title, fields)] if fields else []


def parse_resume(docx_path):
    """Parse a resume .docx into (groups, warnings). Never raises on
    malformed structure; issues are reported via warnings."""
    warnings = []
    used_ids = set()
    groups = []

    try:
        paras = extract_paragraphs(docx_path)
    except Exception as e:
        return [], [f"Failed to read resume file: {e}"]

    if not paras:
        return [], ["Resume file appears to have no text content."]

    section_starts = []
    for idx, p in enumerate(paras):
        if is_section_header(p):
            key = p.text.strip().upper()
            section_starts.append((idx, SECTION_ALIASES.get(key, slugify(key)), p.text.strip()))

    header_end = section_starts[0][0] if section_starts else len(paras)
    header_fields = parse_header(paras[:header_end], warnings)
    if header_fields:
        used_ids.add("full_name")
        groups.append(
            make_group("personal-info", "Personal Info", "resume", False, None,
                       [make_entry("personal-info", "Personal Info", header_fields)])
        )

    for i, (start_idx, section_slug, section_title) in enumerate(section_starts):
        end_idx = section_starts[i + 1][0] if i + 1 < len(section_starts) else len(paras)
        section_paras = paras[start_idx + 1:end_idx]

        if section_slug == "education":
            entries = parse_education_section(section_paras, used_ids, warnings)
            if entries:
                groups.append(
                    make_group("education", "Education", "resume", True, "school", entries)
                )
            else:
                warnings.append(f"No entries found under '{section_title}'.")
        elif section_slug == "additional":
            label = section_title.title()
            entries = parse_additional_section(section_paras, used_ids, warnings, label)
            if entries:
                groups.append(
                    make_group("additional", label, "resume", False, None, entries)
                )
        elif section_slug in ("professional-experiences", "extracurricular-experiences"):
            entries = _build_experience_entries(section_paras, section_slug, used_ids)
            if entries:
                label = "Professional Experiences" if section_slug == "professional-experiences" else section_title.title()
                groups.append(
                    make_group(section_slug, label, "resume", True, "organization", entries)
                )
            else:
                warnings.append(f"No entries found under '{section_title}'.")
        else:
            entries = _build_experience_entries(section_paras, section_slug, used_ids)
            if entries:
                groups.append(
                    make_group(section_slug, section_title.title(), "resume", True, "organization", entries)
                )
                warnings.append(f"Unrecognized section '{section_title}' parsed with generic rules; please review.")

    return groups, warnings


def parse_references(docx_path):
    """Parse References.docx flat 'Name - email, phone' lines into a
    references group. Returns (group_or_none, warnings)."""
    warnings = []
    used_ids = set()
    try:
        paras = extract_paragraphs(docx_path)
    except Exception as e:
        return None, [f"Failed to read references file: {e}"]

    entries = []
    for p in paras:
        text = p.text.strip()
        if not text or "-" not in text:
            continue
        name_part, _, rest = text.partition("-")
        name = name_part.strip()
        rest = rest.strip()
        if not name or not rest:
            continue

        email = ""
        phone = ""
        m = EMAIL_RE.search(rest)
        if m:
            email = m.group(0)
            rest_wo_email = rest.replace(email, "")
        else:
            rest_wo_email = rest
        m = PHONE_RE.search(rest_wo_email)
        if m:
            phone = m.group(0).strip().strip(",").strip()

        entry_id = unique_slug(f"references__{slugify(name)}", used_ids)
        fields = [
            make_field(f"{entry_id}__reference_name", "Name", name, order=0),
            make_field(f"{entry_id}__reference_email", "Email", email, order=1),
            make_field(f"{entry_id}__reference_phone", "Phone", phone, order=2),
        ]
        entries.append(make_entry(entry_id, name, fields, source="references"))

    if not entries:
        warnings.append("No reference entries found in References.docx.")
        return None, warnings

    group = make_group("references", "References", "references", True, "reference_name", entries)
    return group, warnings
