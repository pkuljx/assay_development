import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import narrow_methods as nm


def test_extract_github_urls_dedup_and_clean():
    txt = ("Code at https://github.com/gcorso/DiffDock. Also github.com/org/tool). "
           "See https://github.com/gcorso/DiffDock again.")
    urls = nm.extract_github_urls(txt)
    assert "https://github.com/gcorso/DiffDock" in urls
    assert "https://github.com/org/tool" in urls
    assert len(urls) == 2  # deduped, trailing punctuation stripped
