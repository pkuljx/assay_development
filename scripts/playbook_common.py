"""Shared helpers for the assay-development skill scripts."""
import json, os, re, time, urllib.parse, urllib.request, urllib.error

NCBI_TOOL = "assay-development"
NCBI_EMAIL = "assay-dev@localhost"

_last_call = [0.0]
_MIN_INTERVAL = 0.34  # ~3 req/s


def _throttle():
    dt = time.time() - _last_call[0]
    if dt < _MIN_INTERVAL:
        time.sleep(_MIN_INTERVAL - dt)
    _last_call[0] = time.time()


def http_get(url, params=None, headers=None, max_retries=4, timeout=30):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": NCBI_TOOL}
    if headers:
        hdrs.update(headers)
    last_err = None
    for attempt in range(max_retries):
        _throttle()
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed after {max_retries} retries: {url} ({last_err})")


def http_get_json(url, params=None, headers=None, **kw):
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    return json.loads(http_get(url, params=params, headers=h, **kw))


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(obj, path, indent=2):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)


def clean_text(s):
    if not s:
        return ""
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# Section splitting (JATS XML + flat PDF text)
# ---------------------------------------------------------------------------
from lxml import etree

SECTION_KEYS = ["abstract", "methods", "materials_and_methods",
                "supplementary", "code_availability", "data_availability", "other"]

_SECTION_PATTERNS = [
    ("materials_and_methods", r"materials?\s*(and|&)\s*methods|methods?\s*(and|&)\s*materials"),
    ("methods", r"\bmethods?\b|experimental\s+procedures?|experimental\s+section|star\s*methods"),
    ("supplementary", r"supp?(lement(ary|al)?)?\s*(information|methods|materials|note)|supporting\s+information"),
    ("code_availability", r"code\s+availability"),
    ("data_availability", r"data\s+availability|availability\s+of\s+data"),
    ("abstract", r"\babstract\b|\bsummary\b"),
]


def canonical_section(title):
    if not title:
        return None
    t = title.strip().lower()
    for key, pat in _SECTION_PATTERNS:
        if re.search(pat, t):
            return key
    return None


def _collect_text(el):
    return clean_text(" ".join(el.itertext()))


def sections_from_jats(xml_str):
    out = {}
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
    root = etree.fromstring(xml_str.encode("utf-8"), parser=parser)
    if root is None:
        return out
    for ab in root.iter("abstract"):
        out.setdefault("abstract", "")
        out["abstract"] = (out["abstract"] + " " + _collect_text(ab)).strip()
    for sec in root.iter("sec"):
        title_el = sec.find("title")
        title = title_el.text if title_el is not None else ""
        stype = sec.get("sec-type", "")
        key = canonical_section(title) or canonical_section(stype.replace("-", " "))
        if key is None:
            continue
        text = _collect_text(sec)
        out[key] = (out.get(key, "") + " " + text).strip()
    return out


def sections_from_text(text):
    lines = text.splitlines()
    out, current = {}, "other"
    for ln in lines:
        key = canonical_section(ln.strip()) if len(ln.strip().split()) <= 6 else None
        if key:
            current = key
            out.setdefault(current, "")
            continue
        out[current] = (out.get(current, "") + " " + ln).strip()
    return {k: clean_text(v) for k, v in out.items() if v.strip()}


# ---------------------------------------------------------------------------
# Ontology loader + term matcher
# ---------------------------------------------------------------------------
def _default_ontology_path():
    return os.path.join(os.path.dirname(__file__), "..", "data", "ontology.json")


def load_ontology(path=None):
    return read_json(path or _default_ontology_path())


def _compile_ontology(ontology):
    compiled = []
    for term in ontology:
        parts = []
        for a in term["aliases"]:
            # If the alias already looks like a regex fragment, use it as-is;
            # otherwise escape it for a literal match.
            parts.append(a if re.search(r"\\[bB]|\\\\|\+|\?|\[", a) else re.escape(a))
        rx = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(parts) + r")(?![A-Za-z0-9])", re.IGNORECASE)
        compiled.append((rx, term))
    return compiled


# ---------------------------------------------------------------------------
# Alias normalization: any known synonym -> canonical method name
# ---------------------------------------------------------------------------
# Regex metacharacters that mean an alias can't be reduced to a plain literal.
_REGEX_META = set(r"\+*?[](){}|^$.")


def _alias_to_literal(alias):
    """Reduce an ontology alias to a plain literal lookup key, or None if it is a
    regex fragment that can't be safely literalized. Word-boundary markers (\\b, \\B)
    are stripped first since they carry no literal content."""
    s = alias.replace(r"\b", "").replace(r"\B", "")
    if any(ch in _REGEX_META for ch in s):
        return None
    s = s.strip()
    return s.lower() or None


def build_alias_index(ontology=None):
    """Build a {lowercased-name -> canonical} index from the ontology.

    Canonical names always resolve to themselves. Aliases are added on top, but an
    alias that would collide with a *different* canonical is dropped (ambiguous),
    so a synonym never silently resolves to the wrong method."""
    ontology = ontology or load_ontology()
    index, canon_self, ambiguous = {}, set(), set()
    # pass 1: canonical names (authoritative, never overridden by an alias)
    for term in ontology:
        key = term["canonical"].strip().lower()
        index[key] = term["canonical"]
        canon_self.add(key)
    # pass 2: aliases
    for term in ontology:
        canon = term["canonical"]
        for alias in term.get("aliases", []):
            lit = _alias_to_literal(alias)
            if not lit or lit in canon_self:
                continue  # unusable, or already an authoritative canonical key
            if lit in index and index[lit] != canon:
                ambiguous.add(lit)
            else:
                index[lit] = canon
    for lit in ambiguous:
        index.pop(lit, None)
    return index


def canonicalize(name, alias_index):
    """Resolve a free-text method/tool name to its canonical form via the alias index,
    or None if it doesn't resolve (caller may then fall back to a raw compare)."""
    if not name:
        return None
    return alias_index.get(name.strip().lower())


def match_terms(text, ontology, window_chars=280):
    text = clean_text(text)
    hits, seen = [], set()
    for rx, term in _compile_ontology(ontology):
        m = rx.search(text)
        if not m:
            continue
        key = term["canonical"]
        if key in seen:
            continue
        seen.add(key)
        s = max(0, m.start() - window_chars // 2)
        e = min(len(text), m.end() + window_chars // 2)
        hits.append({
            "matched_term": m.group(0),
            "canonical": term["canonical"],
            "category": term["category"],
            "level": term["level"],
            "context": text[s:e],
        })
    return hits
