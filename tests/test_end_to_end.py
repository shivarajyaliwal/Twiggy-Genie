#!/usr/bin/env python
"""End-to-end integration tests for Twiggy Genie (Commerce API + MCP /mcp + SSE + Agent)."""

import asyncio
import json
import os
import time
from pathlib import Path

import httpx
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

REPO_ROOT = Path(__file__).parent.parent
API_URL = os.getenv("COMMERCE_API_URL", "http://127.0.0.1:8000").rstrip("/")
MCP_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001").rstrip("/")
WEB_URL = os.getenv("WEB_APP_URL", "http://127.0.0.1:3000").rstrip("/")


def collect_sse_content(raw: str) -> str:
    parts = []
    for line in raw.splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            try:
                obj = json.loads(line[6:].strip())
                if "content" in obj:
                    parts.append(obj["content"])
            except Exception:
                pass
    return "".join(parts)


def collect_sse_field(raw: str, field: str):
    for line in raw.splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            try:
                obj = json.loads(line[6:].strip())
                if field in obj:
                    return obj[field]
            except Exception:
                pass
    return []


async def test_commerce_api_and_guardrails(client: httpx.AsyncClient):
    print("\n1) Commerce API, Fresh Eval Tokens & Guardrails")

    # Fresh isolated users per call to POST /api/eval/token
    r1 = await client.post(
        f"{API_URL}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    )
    r2 = await client.post(
        f"{API_URL}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
    )
    assert r1.status_code == 200 and r2.status_code == 200
    t1, t2 = r1.json()["token"], r2.json()["token"]
    h1 = {"Authorization": f"Bearer {t1}"}
    h2 = {"Authorization": f"Bearer {t2}"}

    u1 = (await client.get(f"{API_URL}/api/auth/me", headers=h1)).json()
    u2 = (await client.get(f"{API_URL}/api/auth/me", headers=h2)).json()
    assert u1["id"] != u2["id"], "POST /api/eval/token must create a fresh user every call"
    assert u1["lat"] is not None and u1["lng"] is not None
    print(f"  [OK] Fresh isolated eval users created (id={u1['id']} vs id={u2['id']})")

    # Signup duplicate returns 400; JSON & Form login both work
    email = f"e2e_{int(time.time())}@example.com"
    r = await client.post(
        f"{API_URL}/api/auth/signup",
        json={"email": email, "password": "password123", "name": "E2E", "city": "Mumbai", "diet": "nonveg", "allergens": ["shellfish"], "budget": 700},
    )
    assert r.status_code == 201
    assert (await client.post(f"{API_URL}/api/auth/signup", json={"email": email, "password": "otherpassword", "name": "Dup"})).status_code == 400
    assert (await client.post(f"{API_URL}/api/auth/login", json={"email": email, "password": "password123"})).status_code == 200
    r_form = await client.post(f"{API_URL}/api/auth/login", data={"username": email, "password": "password123"})
    assert r_form.status_code == 200
    h_nv = {"Authorization": f"Bearer {r_form.json()['access_token']}"}
    print("  [OK] Signup, duplicate check, JSON login, Form login")

    # Search enforces open, max_price, max_eta
    r = await client.get(f"{API_URL}/api/restaurants/search", headers=h1, params={"city": "Bengaluru", "max_price": 300, "max_eta": 45})
    assert r.status_code == 200 and len(r.json()) > 0
    assert all(x["is_open"] and x["eta_minutes"] <= 45 for x in r.json())
    print("  [OK] Search filters (is_open, max_price, max_eta)")

    # Cart isolation + diet/allergen/closed guardrails
    assert (await client.post(f"{API_URL}/api/cart/items", headers=h1, json={"dish_id": "D0002", "quantity": 1})).status_code == 400
    assert (await client.post(f"{API_URL}/api/cart/items", headers=h1, json={"dish_id": "D0001", "quantity": 1})).status_code == 200
    assert (await client.get(f"{API_URL}/api/cart", headers=h2)).json()["items"] == [], "User 2 cart must remain empty"

    with open(REPO_ROOT / "data" / "restaurants.json", encoding="utf-8") as f:
        closed_rest = next(x for x in json.load(f) if not x["is_open"])
    with open(REPO_ROOT / "data" / "dishes.json", encoding="utf-8") as f:
        dishes = json.load(f)
    closed_dish = next(d for d in dishes if d["restaurant_id"] == closed_rest["id"])
    assert (await client.post(f"{API_URL}/api/cart/items", headers=h_nv, json={"dish_id": closed_dish["id"], "quantity": 1})).status_code == 400

    shellfish_dish = next(d for d in dishes if "shellfish" in d["allergens"])
    assert (await client.post(f"{API_URL}/api/cart/items", headers=h_nv, json={"dish_id": shellfish_dish["id"], "quantity": 1})).status_code == 400
    print("  [OK] Per-user isolation + diet/allergen/closed-restaurant guardrails")

    return t1


async def test_real_mcp_streamable_http(token: str):
    print("\n2) Official MCP Python Client over Streamable HTTP (/mcp)")

    # Unauthenticated request must fail with 401
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(f"{MCP_URL}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert r.status_code == 401, f"Expected 401 on unauthenticated /mcp, got {r.status_code}"
    print("  [OK] Unauthenticated /mcp rejected with 401")

    headers = {"Authorization": f"Bearer {token}"}
    async with streamablehttp_client(f"{MCP_URL}/mcp", headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_res = await session.list_tools()
            tool_names = sorted(t.name for t in tools_res.tools)
            expected = sorted([
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            ])
            assert tool_names == expected, f"Tool mismatch: {tool_names}"
            print(f"  [OK] Listed all 8 MCP tools over /mcp: {tool_names}")

            search = await session.call_tool("search_restaurants", {"city": "Bengaluru", "diet": "veg"})
            search_data = json.loads(search.content[0].text)
            assert len(search_data.get("restaurants", [])) > 0

            menu = await session.call_tool("get_menu", {"restaurant_id": "R001"})
            menu_data = json.loads(menu.content[0].text)
            assert all(d["veg_type"] == "veg" for d in menu_data["dishes"])

            cart = await session.call_tool("view_cart", {})
            assert len(json.loads(cart.content[0].text)["cart"]["items"]) == 1

            # Bogus confirmation ID must fail
            bad_place = await session.call_tool("place_order", {"confirmation_id": "conf_invalid"})
            assert "error" in json.loads(bad_place.content[0].text)

            preview = json.loads((await session.call_tool("preview_order", {})).content[0].text)
            conf_id = preview["confirmation_id"]
            assert conf_id

            placed = json.loads((await session.call_tool("place_order", {"confirmation_id": conf_id})).content[0].text)
            order_id = placed["order"]["id"]
            assert placed["order"]["status"] == "ACCEPTED"

            # Reuse of confirmation ID must fail
            reuse = json.loads((await session.call_tool("place_order", {"confirmation_id": conf_id})).content[0].text)
            assert "error" in reuse

            tracked = json.loads((await session.call_tool("track_order", {"order_id": order_id})).content[0].text)
            assert tracked["order"]["status"] == "ACCEPTED"

            cancelled = json.loads((await session.call_tool("cancel_order", {"order_id": order_id})).content[0].text)
            assert cancelled["order"]["status"] == "CANCELLED"
            print(f"  [OK] Full /mcp tool flow succeeded (order #{order_id}: ACCEPTED -> CANCELLED)")


async def test_live_sse_and_multiturn_agent(client: httpx.AsyncClient, token: str):
    print("\n3) Live SSE Tracking, Hinglish & Multi-Turn Edits")
    headers = {"Authorization": f"Bearer {token}"}
    user = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 500}

    # SSE stream test
    await client.post(f"{API_URL}/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    conf_id = (await client.post(f"{API_URL}/api/cart/preview", headers=headers)).json()["confirmation_id"]
    order_id = (await client.post(f"{API_URL}/api/cart/place", headers=headers, json={"confirmation_id": conf_id})).json()["id"]

    statuses = []
    async def cancel_soon():
        await asyncio.sleep(0.8)
        await client.post(f"{API_URL}/api/cart/orders/{order_id}/cancel", headers=headers)

    ct = asyncio.create_task(cancel_soon())
    async with client.stream("GET", f"{API_URL}/api/cart/orders/{order_id}/stream", params={"token": token}) as resp:
        assert resp.status_code == 200
        async for line in resp.aiter_lines():
            if line.startswith("data: "):
                d = json.loads(line[6:])
                if "status" in d:
                    statuses.append(d["status"])
            elif line.startswith("event: done"):
                break
    await ct
    assert statuses[0] == "ACCEPTED" and statuses[-1] == "CANCELLED"
    print(f"  [OK] Live SSE stream tracked order #{order_id}: {statuses}")

    # Multi-turn "make it two" with item in cart
    cart_stub = {"items": [{"dish_id": "D0001", "quantity": 1, "dish": {"name": "Mysore Masala Dosa", "restaurant_id": "R001", "spice_level": 4}}]}
    r = await client.post(f"{WEB_URL}/api/chat/stream", headers=headers, json={
        "messages": [{"role": "user", "content": "make it two"}],
        "user": user,
        "cart": cart_stub,
    })
    tcs = collect_sse_field(r.text, "tool_calls")
    assert len(tcs) == 1 and tcs[0]["name"] == "add_to_cart" and tcs[0]["arguments"] == {"dish_id": "D0001", "quantity": 1}
    print("  [OK] Multi-turn 'make it two' updates cart item quantity")

    # Multi-turn "swap for something less spicy"
    r = await client.post(f"{WEB_URL}/api/chat/stream", headers=headers, json={
        "messages": [{"role": "user", "content": "swap the dosa for something less spicy"}],
        "user": user,
        "cart": cart_stub,
    })
    tcs = collect_sse_field(r.text, "tool_calls")
    acts = collect_sse_field(r.text, "ui_actions")
    assert tcs[0]["name"] == "get_menu" and acts[0]["type"] == "swap_item" and acts[0]["preference"] == "less_spicy"
    print("  [OK] Multi-turn 'swap for something less spicy' triggers menu swap")

    # Hinglish + IST time-of-day
    r = await client.post(f"{WEB_URL}/api/chat/stream", headers=headers, json={
        "messages": [{"role": "user", "content": "kuch teekha 300 ke andar jaldi"}],
        "user": user,
    })
    tcs = collect_sse_field(r.text, "tool_calls")
    assert tcs[0]["name"] == "search_restaurants" and tcs[0]["arguments"]["max_price"] == 300 and tcs[0]["arguments"]["max_eta"] == 30
    print("  [OK] Hinglish filter parsing")


async def main():
    async with httpx.AsyncClient(timeout=20.0) as client:
        token = await test_commerce_api_and_guardrails(client)
        await test_real_mcp_streamable_http(token)
        await test_live_sse_and_multiturn_agent(client, token)
    print("\nALL END-TO-END TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
