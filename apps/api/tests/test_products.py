PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d4944415478da63f8cfc0f01f00050001ff9d5f5a8f0000000049454e44ae426082"
)


def product_payload(**overrides):
    data = {
        "name": "Rose Sandalwood Hair Brush",
        "brand": "Keshwood",
        "category": "Hair Brushes",
        "price": 350,
        "compare_price": 390,
        "stock": 12,
        "status": "published",
        "photos": ["https://example.com/brush.jpg"],
    }
    data.update(overrides)
    return data


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_create_list_search_and_pagination(client):
    for i in range(3):
        r = client.post("/api/products", json=product_payload(name=f"Brush {i}", price=100 + i))
        assert r.status_code == 201

    created = client.post("/api/products", json=product_payload(name="Glow Serum"))
    assert created.status_code == 201
    body = created.json()
    assert body["slug"] == "glow-serum"
    assert body["status"] == "published"

    listed = client.get("/api/products", params={"per": 2, "page": 1}).json()
    assert listed["total"] == 4
    assert listed["pages"] == 2
    assert len(listed["items"]) == 2
    assert listed["categories"] == ["Hair Brushes"]
    assert listed["brands"] == ["Keshwood"]

    found = client.get("/api/products", params={"q": "serum"}).json()
    assert found["total"] == 1
    assert found["items"][0]["name"] == "Glow Serum"

    filtered = client.get("/api/products", params={"category": "Nope"}).json()
    assert filtered["total"] == 0

    sorted_items = client.get("/api/products", params={"sort": "price", "dir": "desc"}).json()
    assert [i["price"] for i in sorted_items["items"]] == [350, 102, 101, 100]


def test_create_normalizes_compare_price_and_unique_slug(client):
    r = client.post("/api/products", json=product_payload(name="Test Item", price=500, compare_price=300))
    assert r.status_code == 201
    assert r.json()["compare_price"] == 0
    assert r.json()["slug"] == "test-item"

    dup = client.post("/api/products", json=product_payload(name="Test Item", price=500))
    assert dup.status_code == 201
    assert dup.json()["slug"] == "test-item-2"


def test_validation_errors(client):
    assert client.post("/api/products", json=product_payload(name="")).status_code == 422
    assert client.post("/api/products", json=product_payload(price=0)).status_code == 422
    assert client.post("/api/products", json=product_payload(stock=-1)).status_code == 422


def test_update_status_and_delete(client):
    pid = client.post("/api/products", json=product_payload()).json()["id"]

    current = client.get(f"/api/products/{pid}").json()
    update = product_payload(name="Updated Brush", price=420, slug="updated-brush")
    r = client.put(f"/api/products/{pid}", json=update)
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Brush"
    assert r.json()["price"] == 420
    assert r.json()["slug"] == "updated-brush"

    r = client.patch(f"/api/products/{pid}/status", json={"status": "draft"})
    assert r.status_code == 200
    assert r.json()["status"] == "draft"

    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404
    assert current["id"] == pid


def test_bulk_actions(client):
    ids = [client.post("/api/products", json=product_payload(name=f"Bulk {i}")).json()["id"] for i in range(3)]

    r = client.post("/api/products/bulk", json={"action": "draft", "ids": ids[:2]})
    assert r.status_code == 200
    assert r.json()["affected"] == 2
    assert client.get(f"/api/products/{ids[0]}").json()["status"] == "draft"
    assert client.get(f"/api/products/{ids[2]}").json()["status"] == "published"

    r = client.post("/api/products/bulk", json={"action": "publish", "ids": ids[:2]})
    assert r.json()["affected"] == 2
    assert client.get(f"/api/products/{ids[1]}").json()["status"] == "published"

    r = client.post("/api/products/bulk", json={"action": "delete", "ids": ids})
    assert r.json()["affected"] == 3
    assert client.get("/api/products").json()["total"] == 0


def test_upload_image_and_reject_non_image(client):
    r = client.post("/api/uploads", files={"file": ("dot.png", PNG_1X1, "image/png")})
    assert r.status_code == 201
    url = r.json()["url"]
    assert url.startswith("/uploads/") and url.endswith(".png")

    fetched = client.get(url)
    assert fetched.status_code == 200
    assert fetched.content == PNG_1X1

    bad = client.post("/api/uploads", files={"file": ("note.txt", b"hello", "text/plain")})
    assert bad.status_code == 415
