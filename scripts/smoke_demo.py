"""Exercise the running demo API without browser/computer automation."""
import argparse
import csv
import io
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    def request(path, body=None, expected=200):
        payload = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json", "Origin": args.url.rstrip("/")} if body is not None else {}
        try:
            with urlopen(Request(args.url+path, data=payload, headers=headers), timeout=60) as response:
                status, value = response.status, response.read()
        except HTTPError as error:
            status, value = error.code, error.read()
        acceptable = expected if isinstance(expected, tuple) else (expected,)
        assert status in acceptable, (path, status, value[:300])
        return value
    assert json.loads(request("/api/health"))["ready"]
    meta = json.loads(request("/api/metadata"))
    for path in ["/", "/styles.css", "/app.js"]:
        assert len(request(path)) > 100
    admission = meta["examples"]["los"]
    discharge = meta["examples"]["readmission"]
    a = json.loads(request("/api/predict", {"task": "los", "record": admission[0]}))
    b = json.loads(request("/api/predict", {"task": "los", "record": admission[1]}))
    assert 1 <= a["predictions"][0]["predicted_days"] <= 14
    assert a["predictions"][0]["predicted_days"] != b["predictions"][0]["predicted_days"]
    prediction = json.loads(request("/api/predict", {"task": "readmission", "record": discharge[0]}))["predictions"][0]
    assert abs(sum(prediction[k] for k in ["score_lt30", "score_gt30", "score_no"])-1) < 1e-10
    cluster = json.loads(request("/api/cluster", {"record": admission[0]}))
    assert cluster["distance"] == min(cluster["distances"])
    rules = json.loads(request("/api/rules", {"codes": ["411"]}))
    assert rules["rules"][0]["consequent"] == "414"
    for task in ["los", "readmission"]:
        template = request("/api/template?task="+task).decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(template)))
        batch = json.loads(request("/api/batch", {"task": task, "csv": template}))
        assert batch["rows"] == len(rows) == 3
        assert len(list(csv.DictReader(io.StringIO(batch["csv"])))) == 3
    invalid = {**admission[0], "age": "wrong"}
    assert "error" in json.loads(request("/api/predict", {"task": "los", "record": invalid}, 400))
    invalid = {**discharge[0], "discharge_disposition_id": "11"}
    request("/api/predict", {"task": "readmission", "record": invalid}, 400)
    request("/api/batch", {"task": "los", "csv": "age,age\n1,2"}, 400)
    # A public reverse proxy may reject traversal before it reaches the app.
    request("/../data/raw/diabetic_data.csv", expected=(400, 404))
    print("HTTP checks passed: live LOS changes, readmission scores, nearest cluster, rule lookup, two CSV batches, templates, validation and private-path rejection.")


if __name__ == "__main__":
    main()
