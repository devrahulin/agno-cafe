"""End-to-end API vertical slice tests for Phase 1."""

from __future__ import annotations

from datetime import datetime


def test_menu_has_18_items(client) -> None:
    """Seeded canteen menu contains all 18 curated dishes."""
    res = client.get("/api/menu")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 18
    names = {item["name"] for item in items}
    assert {"Masala Dosa", "Masala Chai", "Samosa (2 pcs)", "Chole Bhature"}.issubset(names)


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
    assert parsed["items"][1]["dish_name"] == "Masala Chai"
    assert "less_sugar" in parsed["items"][1]["modifiers"]

    # Place order into the 13:15 slot
    slot_id = ref_time.replace(hour=13, minute=15).strftime("%Y-%m-%dT%H:%M")
    order_res = client.post(
        "/api/orders",
        json={
            "student_id": "STU-900",
            "student_name": "Ishaan",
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
    assert by_name == {"Masala Chai": 1, "Samosa (2 pcs)": 2}
    assert data["overall_confidence"] >= 0.85
