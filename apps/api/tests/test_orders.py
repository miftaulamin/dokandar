from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import Order, OrderItem


def make_order(
    order_no,
    status="pending",
    total=500,
    name="Nusrat Jahan",
    phone="01700000000",
    city="Dhaka",
    minutes_ago=0,
    items=None,
):
    placed = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    with SessionLocal() as db:
        order = Order(
            merchant_id=1,
            order_no=str(order_no),
            customer_name=name,
            customer_phone=phone,
            customer_address="House 12, Road 5, Dhanmondi",
            city=city,
            note="Please call before delivery" if status == "pending" else "",
            status=status,
            payment_method="cod",
            subtotal=total,
            delivery_fee=0,
            discount=0,
            total=total,
            created_at=placed,
            updated_at=placed,
            items=items
            or [OrderItem(product_id=None, name="Rose Sandalwood Hair Brush", variant="", image="", price=total, qty=1)],
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        return order.id


def test_orders_list_counts_and_summary(client):
    make_order("1001", status="pending", total=500, minutes_ago=50)
    make_order("1002", status="confirmed", total=100, minutes_ago=40)
    make_order("1003", status="delivered", total=200, minutes_ago=30)
    make_order("1004", status="delivered", total=300, minutes_ago=20)
    make_order("1005", status="cancelled", total=400, minutes_ago=10)

    r = client.get("/api/orders")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 5
    assert [i["order_no"] for i in body["items"]] == ["1005", "1004", "1003", "1002", "1001"]
    assert body["counts"] == {
        "all": 5, "pending": 1, "confirmed": 1, "shipped": 0,
        "delivered": 2, "cancelled": 1, "returned": 0,
    }
    summary = body["summary"]
    assert summary["needs_action"] == 1
    assert summary["to_ship"] == 1
    assert summary["in_courier"] == 0
    assert summary["delivered"] == 2
    assert summary["revenue"] == 500
    assert summary["cancelled_returned"] == 1


def test_orders_filters_search_and_sort(client):
    make_order("1001", status="pending", total=500, name="Nusrat Jahan", phone="01711111111", minutes_ago=50)
    make_order("1002", status="delivered", total=1500, name="Tanvir Ahmed", phone="01822222222", minutes_ago=40)
    make_order("1003", status="pending", total=900, name="Sadia Islam", phone="01933333333", minutes_ago=30)

    pending = client.get("/api/orders", params={"status": "pending"}).json()
    assert pending["total"] == 2
    assert all(i["status"] == "pending" for i in pending["items"])
    assert pending["counts"]["all"] == 3  # tab counts ignore the active tab, respect the search

    assert client.get("/api/orders", params={"q": "Nusrat"}).json()["total"] == 1
    assert client.get("/api/orders", params={"q": "01822222222"}).json()["total"] == 1
    assert client.get("/api/orders", params={"q": "1003"}).json()["items"][0]["customer_name"] == "Sadia Islam"

    none = client.get("/api/orders", params={"q": "zzzzzz"}).json()
    assert none["total"] == 0
    assert none["counts"]["all"] == 0
    assert none["summary"]["needs_action"] == 2  # summary cards stay global

    desc = client.get("/api/orders", params={"sort": "total_desc"}).json()
    assert [i["total"] for i in desc["items"]] == [1500, 900, 500]
    asc = client.get("/api/orders", params={"sort": "total_asc"}).json()
    assert [i["total"] for i in asc["items"]] == [500, 900, 1500]
    oldest = client.get("/api/orders", params={"sort": "oldest"}).json()
    assert [i["order_no"] for i in oldest["items"]] == ["1001", "1002", "1003"]


def test_order_detail_and_status_update(client):
    oid = make_order(
        "2001",
        status="pending",
        total=1600,
        items=[
            OrderItem(product_id=None, name="Shampoo", variant="", image="", price=1350, qty=1),
            OrderItem(product_id=None, name="Small Brush", variant="", image="", price=250, qty=1),
        ],
    )

    detail = client.get(f"/api/orders/{oid}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["order_no"] == "2001"
    assert len(body["items"]) == 2
    assert body["items"][0]["name"] == "Shampoo"
    assert body["total"] == 1600

    for status in ("confirmed", "shipped", "delivered"):
        r = client.patch(f"/api/orders/{oid}/status", json={"status": status})
        assert r.status_code == 200
        assert r.json()["status"] == status

    assert client.patch(f"/api/orders/{oid}/status", json={"status": "bogus"}).status_code == 422
    assert client.get("/api/orders/999999").status_code == 404
    assert client.patch("/api/orders/999999/status", json={"status": "delivered"}).status_code == 404


def test_orders_pagination(client):
    for i in range(12):
        make_order(str(3001 + i), status="pending", total=100 + i, minutes_ago=100 - i)

    p1 = client.get("/api/orders", params={"per": 5, "page": 1}).json()
    assert p1["total"] == 12 and p1["pages"] == 3 and len(p1["items"]) == 5
    p2 = client.get("/api/orders", params={"per": 5, "page": 2}).json()
    assert len(p2["items"]) == 5 and p2["page"] == 2
    clamped = client.get("/api/orders", params={"per": 5, "page": 99}).json()
    assert clamped["page"] == 3 and len(clamped["items"]) == 2
