import json
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from html_report import script_json, table


def test_inline_data_cannot_end_script_or_inject_html():
    attack = {"group": "</script><script>alert(1)</script>\u2028"}
    encoded = script_json(attack)
    assert "</script>" not in encoded
    assert "<" not in encoded
    assert json.loads(encoded) == attack


def test_report_table_escapes_untrusted_labels():
    output = table(pd.DataFrame({"group": ["<script>alert(1)</script>", "<30"]}))
    assert "<script>" not in output
    assert "&lt;30" in output
