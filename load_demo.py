
import requests, json, datetime
BASE="http://127.0.0.1:8000"
now=datetime.datetime.now(datetime.timezone.utc).isoformat()

items=[
("category","dentists",{"slug":"dentists","offer_catalog":[{"title":"Dental Cleaning @ ₹299"}],"digest":[]}),
("merchant","m_demo_001",{"merchant_id":"m_demo_001","category_slug":"dentists","identity":{"name":"Demo Dental Clinic","owner_first_name":"Meera","locality":"Lajpat Nagar","city":"Delhi","languages":["en","hi"]},"performance":{"window_days":30,"views":2410,"calls":18,"ctr":0.021,"delta_7d":{"views_pct":-0.12,"calls_pct":-0.40}},"offers":[{"title":"Dental Cleaning @ ₹299","status":"active"}],"signals":["stale_posts:22d"]}),
("trigger","trg_demo_001",{"id":"trg_demo_001","scope":"merchant","kind":"perf_dip","source":"internal","merchant_id":"m_demo_001","payload":{"merchant_id":"m_demo_001"},"urgency":3,"suppression_key":"demo:perf_dip:001","expires_at":"2027-01-01T00:00:00Z"})
]
for scope,cid,payload in items:
    print(requests.post(BASE+"/v1/context",json={"scope":scope,"context_id":cid,"version":1,"payload":payload,"delivered_at":now}).json())
print(json.dumps(requests.post(BASE+"/v1/tick",json={"now":now,"available_triggers":["trg_demo_001"]}).json(),indent=2))
