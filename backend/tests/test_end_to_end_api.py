"""End-to-end API vertical slice tests for Phase 1."""

from __future__ import annotations

from datetime import datetime


def test_menu_has_26_canteen_items_and_outlet_filtering(client) -> None:
    """Canteen (26), Cafe 1 (26), and Cafe 2 (15) serve 67 outlet-scoped items."""
    res = client.get("/api/menu")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 67

    canteen_res = client.get("/api/menu", params={"outlet": "canteen"})
    assert canteen_res.status_code == 200
    canteen_items = canteen_res.json()
    assert len(canteen_items) == 26
    assert all(item["outlet"] == "canteen" for item in canteen_items)

    cafe1_res = client.get("/api/menu", params={"outlet": "cafe_1"})
    assert cafe1_res.status_code == 200
    cafe1_items = cafe1_res.json()
    assert len(cafe1_items) == 26
    assert all(item["outlet"] == "cafe_1" for item in cafe1_items)

    cafe2_res = client.get("/api/menu", params={"outlet": "cafe_2"})
    assert cafe2_res.status_code == 200
    cafe2_items = cafe2_res.json()
    assert len(cafe2_items) == 15
    assert all(item["outlet"] == "cafe_2" for item in cafe2_items)

    canteen_prices = {item["name"]: item["price_inr"] for item in canteen_items}
    assert canteen_prices["Tea / Coffee"] == 15
    assert canteen_prices["Biriyani (Egg/Chicken)"] == 60
    assert canteen_prices["Masala Dosa"] == 40
    assert canteen_prices["Golibaje"] == 25
    assert canteen_prices["Channa Batura"] == 40

    cafe1_prices = {item["name"]: item["price_inr"] for item in cafe1_items}
    assert cafe1_prices["Chicken Samosa"] == 20
    assert cafe1_prices["Chicken Roll"] == 45
    assert cafe1_prices["Chicken Burger"] == 60
    assert cafe1_prices["Maggi"] == 35
    assert cafe1_prices["Milkshake"] == 45
    assert cafe1_prices["Lemon Tea"] == 15
    assert cafe1_prices["Ice Cream"] == 30

    cafe2_prices = {item["name"]: item["price_inr"] for item in cafe2_items}
    assert cafe2_prices["Paneer Makhani Rumali Rotti"] == 30
    assert cafe2_prices["Punjabi Samosa"] == 20
    assert cafe2_prices["Butter Chicken Rumali Rotti"] == 30
    assert cafe2_prices["Chicken Tikka Roll"] == 30
    assert cafe2_prices["Chicken Tandoori Roll"] == 30
    assert cafe2_prices["Egg Roll"] == 20
    assert cafe2_prices["Shawarma"] == 50


def test_cafe1_parse_order_scoped_to_cafe1(client, ref_time: datetime) -> None:
    """Parsing against outlet=cafe_1 resolves Cafe 1 menu items cleanly."""
    res = client.post(
        "/api/nlp/parse-order",
        json={
            "text": "1 chicken roll 1 maggi",
            "outlet": "cafe_1",
            "reference_time": ref_time.isoformat(),
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert [i["dish_name"] for i in data["items"]] == ["Chicken Roll", "Maggi"]


def test_parse_order_and_kds_batch_flow(client, ref_time: datetime) -> None:
    """Parse -> place order -> KDS batch grouping -> status transition -> QR verify."""
    parse_res = client.post(
        "/api/nlp/parse-order",
        json={
            "text": "2 masala dosa crispy, 1 chai kam sugar, 1:15 slot",
            "reference_time": ref_time.isoformat(),
        },
    )
    assert parse_res.status_code == 200
    parsed = parse_res.json()
    assert parsed["intent"] == "place_order"
    assert parsed["requested_slot"] == "13:15"
    assert parsed["latency_ms"] < 150.0
    assert len(parsed["items"]) == 2
    assert parsed["items"][0]["dish_name"] == "Masala Dosa"
    assert parsed["items"][0]["quantity"] == 2
    assert "crispy" in parsed["items"][0]["modifiers"]
    assert parsed["items"][1]["dish_name"] == "Tea / Coffee"
    assert "less_sugar" in parsed["items"][1]["modifiers"]

    # Place order into the 13:15 slot
    slot_id = ref_time.replace(hour=13, minute=15).strftime("%Y-%m-%dT%H:%M")
    order_res = client.post(
        "/api/orders",
        json={
            "student_id": "25901",
            "student_name": "Student 25901",
            "raw_input_text": "2 masala dosa crispy, 1 chai kam sugar",
            "slot_id": slot_id,
            "reference_time": ref_time.isoformat(),
            "items": [
                {
                    "menu_item_id": item["menu_item_id"],
                    "quantity": item["quantity"],
                    "modifiers": item["modifiers"],
                }
                for item in parsed["items"]
            ],
        },
    )
    assert order_res.status_code == 201
    created = order_res.json()

    # Check KDS batches shows Masala Dosa x2 with crispy breakdown in 13:15 column
    kds_res = client.get(
        "/api/kds/batches", params={"reference_time": ref_time.isoformat()}
    )
    assert kds_res.status_code == 200
    columns = {c["slot_id"]: c for c in kds_res.json()["columns"]}
    assert slot_id in columns
    dosa_batches = [
        b for b in columns[slot_id]["batches"] if b["dish_name"] == "Masala Dosa"
    ]
    assert len(dosa_batches) == 1
    assert dosa_batches[0]["total_quantity"] == 2
    assert dosa_batches[0]["modifier_breakdown"]["crispy"] == 2

    # Transition PREPARING -> READY -> verify QR
    for next_status in ("PREPARING", "READY"):
        patch_res = client.patch(
            f"/api/orders/{created['id']}/status", json={"status": next_status}
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["status"] == next_status

    qr_res = client.post(
        "/api/kds/verify-qr",
        json={"token": created["qr_token"], "reference_time": ref_time.isoformat()},
    )
    assert qr_res.status_code == 200
    assert qr_res.json()["valid"] is True
    assert qr_res.json()["order"]["status"] == "PICKED_UP"


def test_parse_voice_phrase_1_chai_2_samosa(client, ref_time: datetime) -> None:
    """Spoken-style input '1 chai 2 samosa' extracts both items cleanly."""
    res = client.post(
        "/api/nlp/parse-order",
        json={"text": "1 chai 2 samosa", "reference_time": ref_time.isoformat()},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) == 2
    by_name = {i["dish_name"]: i["quantity"] for i in data["items"]}
    assert by_name == {"Tea / Coffee": 1, "Veg Samosa": 2}
    assert data["overall_confidence"] >= 0.85


def test_custom_from_to_pickup_window_checkout_and_qr_grace(
    client, ref_time: datetime
) -> None:
    """Students can check and book a custom From-To pickup window end-to-end."""
    menu = client.get("/api/menu?outlet=canteen").json()
    dosa = next(item for item in menu if item["slug"] == "masala-dosa")

    # 1. Invalid range (To before From) returns eligible=False
    bad_check = client.post(
        "/api/slots/check",
        json={
            "pickup_from": "13:30",
            "pickup_to": "13:15",
            "outlet": "canteen",
            "items": [{"menu_item_id": dosa["id"], "quantity": 1}],
            "reference_time": ref_time.isoformat(),
        },
    )
    assert bad_check.status_code == 200
    assert bad_check.json()["eligible"] is False
    assert bad_check.json()["reason"] == "INVALID_TIME_RANGE"

    # 2. Valid range (1:10 PM -> 1:35 PM) succeeds and reserves an internal 5-min bucket
    good_check = client.post(
        "/api/slots/check",
        json={
            "pickup_from": "13:10",
            "pickup_to": "13:35",
            "outlet": "canteen",
            "items": [{"menu_item_id": dosa["id"], "quantity": 1}],
            "reference_time": ref_time.isoformat(),
        },
    )
    assert good_check.status_code == 200
    chk = good_check.json()
    assert chk["eligible"] is True
    assert chk["window_label"] == "1:10 – 1:35 PM"

    order_res = client.post(
        "/api/orders",
        json={
            "student_id": "25902",
            "student_name": "Student 25902",
            "raw_input_text": "1 masala dosa",
            "outlet": "canteen",
            "pickup_from": "13:10",
            "pickup_to": "13:35",
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": dosa["id"], "quantity": 1, "modifiers": []}],
        },
    )
    assert order_res.status_code == 201
    created = order_res.json()
    assert created["slot_label"] == "1:10 – 1:35 PM"
    assert created["outlet_label"] == "Canteen"
    assert created["pickup_location"] == "College Canteen — Express Pickup Counter"
    assert created["grace_expires_at"].endswith("13:45:00")

    # Ready & verify within custom end + 10m grace
    client.patch(f"/api/orders/{created['id']}/status", json={"status": "READY"})
    verify_time = ref_time.replace(hour=13, minute=40).isoformat()
    qr_res = client.post(
        "/api/kds/verify-qr",
        json={"token": created["qr_token"], "reference_time": verify_time},
    )
    assert qr_res.status_code == 200
    assert qr_res.json()["valid"] is True

    # 3. Cafe 1 order reports its specific Student Service Centre pickup counter
    cafe1_menu = client.get("/api/menu?outlet=cafe_1").json()
    samosa = cafe1_menu[0]
    cafe1_order = client.post(
        "/api/orders",
        json={
            "student_id": "25902",
            "student_name": "Student 25902",
            "outlet": "cafe_1",
            "pickup_from": "13:15",
            "pickup_to": "13:30",
            "reference_time": ref_time.isoformat(),
            "items": [{"menu_item_id": samosa["id"], "quantity": 1, "modifiers": []}],
        },
    )
    assert cafe1_order.status_code == 201
    c1_data = cafe1_order.json()
    assert c1_data["outlet_label"] == "Cafe 1"
    assert c1_data["pickup_location"] == "Cafe 1 — St. Agnes Student Service Centre Counter"
