import urllib.request, json

# Test /unload
req3 = urllib.request.Request("http://127.0.0.1:8765/unload", data=json.dumps({"profile": "laya-uk-tech-v1"}).encode(), headers={"Content-Type": "application/json"})
resp3 = urllib.request.urlopen(req3)
print("UNLOAD:", json.loads(resp3.read().decode()))

# Check that profile is unloaded
req_check = urllib.request.Request("http://127.0.0.1:8765/health")
resp_check = urllib.request.urlopen(req_check)
health = json.loads(resp_check.read().decode())
print("HEALTH after unload:", health)
print("Profile loaded:", health.get("loaded"))