import urllib.request, json

# Test /predict with choice type questions with instructions
q = {
    "domain": {"type": "choice", "instructions": "test domain", "criteria": ["build_toolchain"]},
    "failure": {"type": "choice", "instructions": "test failure", "criteria": ["build_failure"]}
}
data = json.dumps({"profile": "laya-uk-tech-v1", "state": "build_toolchain", "questions": q}).encode()
req2 = urllib.request.Request("http://127.0.0.1:8765/predict", data=data, headers={"Content-Type": "application/json"})
try:
    resp2 = urllib.request.urlopen(req2)
    print("PREDICT:", json.loads(resp2.read().decode()))
except urllib.error.HTTPError as e:
    print("PREDICT ERROR:", e.code, e.read().decode())