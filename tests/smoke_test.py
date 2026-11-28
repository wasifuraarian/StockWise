r"""End-to-end smoke test for the StockWise API (standard library only).

Start the API first, then from the project root run:
    backend\.venv\Scripts\python.exe tests\smoke_test.py
Everything it creates is removed again.
"""

import json
import sys
import urllib.error
import urllib.request
from uuid import uuid4

BASE = "http://127.0.0.1:8001/api"
failures = 0
TOKEN = None


def call(method, path, body=None, token=...):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    token = TOKEN if token is ... else token
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        raw = err.read()
        return err.code, (json.loads(raw) if raw else None)


def check(label, condition):
    global failures
    print(("PASS  " if condition else "FAIL  ") + label)
    if not condition:
        failures += 1


tag = uuid4().hex[:6].upper()

status, health = call("GET", "/health")
check("health is ok", status == 200 and health["status"] == "ok")

# --- authentication ------------------------------------------------------
email = f"smoke-{tag.lower()}@example.com"
s, _ = call("GET", "/catalog/categories", token=None)
check("API requires sign-in -> 401", s == 401)
s, _ = call("GET", "/catalog/categories", token="not.a.token")
check("invalid token -> 401", s == 401)
s, reg = call("POST", "/auth/register", {"full_name": "Smoke Tester", "email": email, "password": "smoke1234"}, token=None)
check("register account", s == 201 and reg["user"]["email"] == email)
s, _ = call("POST", "/auth/register", {"full_name": "Smoke Tester", "email": email, "password": "smoke1234"}, token=None)
check("duplicate email -> 409", s == 409)
s, _ = call("POST", "/auth/register", {"full_name": "Weak", "email": f"w-{email}", "password": "onlyletters"}, token=None)
check("password without a number -> 422", s == 422)
s, _ = call("POST", "/auth/login", {"email": email, "password": "wrong-pass1"}, token=None)
check("wrong password -> 401", s == 401)
s, login = call("POST", "/auth/login", {"email": email.upper(), "password": "smoke1234"}, token=None)
check("login (email is case-insensitive)", s == 200 and login["access_token"])
TOKEN = login["access_token"]
s, me = call("GET", "/auth/me")
check("/auth/me returns the account", s == 200 and me["email"] == email)
print("(the smoke-test account is kept: there is no delete-account endpoint)")

# --- catalog -------------------------------------------------------------
s, cat = call("POST", "/catalog/categories", {"name": f"Cat-{tag}"})
check("create category", s == 201)
s, _ = call("POST", "/catalog/categories", {"name": f"Cat-{tag}"})
check("duplicate category -> 409", s == 409)
s, brand = call("POST", "/catalog/brands", {"name": f"Brand-{tag}"})
s, unit = call("POST", "/catalog/units", {"name": f"Unit-{tag}", "symbol": tag})
check("create brand + unit", brand and unit)

# --- products ------------------------------------------------------------
product_body = {
    "sku": f"SKU-{tag}", "name": f"Test {tag}", "category_id": cat["id"],
    "brand_id": brand["id"], "unit_id": unit["id"], "cost_price": 10,
    "selling_price": 15, "stock_quantity": 5, "reorder_level": 8,
}
s, prod = call("POST", "/products", product_body)
check("create product", s == 201 and prod["is_low_stock"] is True)
s, _ = call("POST", "/products", product_body)
check("duplicate SKU -> 409", s == 409)
s, _ = call("POST", "/products", {**product_body, "sku": f"X-{tag}", "category_id": 999999})
check("unknown category -> 404", s == 404)
s, _ = call("DELETE", f"/catalog/categories/{cat['id']}")
check("category in use cannot be deleted -> 409", s == 409)

# --- stock count ---------------------------------------------------------
s, rec = call("POST", "/stock/counts", {"product_id": prod["id"], "counted_quantity": 20, "counted_by": "Tester"})
check("stock count stores difference", s == 201 and rec["difference"] == 15)
s, prod2 = call("GET", f"/products/{prod['id']}")
check("stock level corrected", prod2["stock_quantity"] == 20)

# --- restock workflow ----------------------------------------------------
s, order = call("POST", "/restock-orders", {
    "shop_name": "Test Shop", "requested_by": "Tester",
    "items": [{"product_id": prod["id"], "quantity": 10}],
})
check("create restock order", s == 201 and order["status"] == "PENDING")
s, _ = call("PATCH", f"/restock-orders/{order['id']}/status", {"status": "RECEIVED"})
check("cannot skip workflow steps -> 409", s == 409)
for step in ("APPROVED", "ORDERED", "RECEIVED"):
    s, order = call("PATCH", f"/restock-orders/{order['id']}/status", {"status": step})
check("order reaches RECEIVED", s == 200 and order["status"] == "RECEIVED")
s, prod3 = call("GET", f"/products/{prod['id']}")
check("receiving adds stock", prod3["stock_quantity"] == 30)

# --- fleet ---------------------------------------------------------------
s, d1 = call("POST", "/fleet/drivers", {"full_name": f"D1 {tag}", "phone": "017", "license_number": f"L1-{tag}"})
s, d2 = call("POST", "/fleet/drivers", {"full_name": f"D2 {tag}", "phone": "018", "license_number": f"L2-{tag}", "status": "ON_LEAVE"})
s, v1 = call("POST", "/fleet/vehicles", {"plate_number": f"V1-{tag}", "model": "Van"})
s, v2 = call("POST", "/fleet/vehicles", {"plate_number": f"V2-{tag}", "model": "Van"})
s, v = call("PATCH", f"/fleet/vehicles/{v1['id']}/driver", {"driver_id": d1["id"]})
check("assign active driver", s == 200 and v["driver_name"] == d1["full_name"])
s, _ = call("PATCH", f"/fleet/vehicles/{v2['id']}/driver", {"driver_id": d1["id"]})
check("driver on two vehicles -> 409", s == 409)
s, _ = call("PATCH", f"/fleet/vehicles/{v2['id']}/driver", {"driver_id": d2["id"]})
check("driver on leave cannot be assigned -> 409", s == 409)
s, d = call("PATCH", f"/fleet/drivers/{d2['id']}", {"status": "ACTIVE"})
check("on-leave driver can be reactivated", s == 200 and d["status"] == "ACTIVE")

# --- cleanup -------------------------------------------------------------
call("PATCH", f"/fleet/vehicles/{v1['id']}/driver", {"driver_id": None})
for path in (f"/fleet/vehicles/{v1['id']}", f"/fleet/vehicles/{v2['id']}",
             f"/fleet/drivers/{d1['id']}", f"/fleet/drivers/{d2['id']}"):
    call("DELETE", path)
print("(test product / category / order rows are kept: products are soft-deleted only)")
call("DELETE", f"/products/{prod['id']}")
s, _ = call("POST", "/stock/counts", {"product_id": prod["id"], "counted_quantity": 1, "counted_by": "Tester"})
check("inactive product cannot be counted -> 409", s == 409)
s, _ = call("POST", "/restock-orders", {"shop_name": "T", "requested_by": "T", "items": [{"product_id": prod["id"], "quantity": 1}]})
check("inactive product cannot be restocked -> 409", s == 409)

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)
