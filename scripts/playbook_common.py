"""Shared helpers for the assay-development skill scripts."""
import json, re, time, urllib.parse, urllib.request, urllib.error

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
