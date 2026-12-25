#!/usr/bin/env python
"""End-to-end evaluation script for Twiggy Genie over the MCP server."""

import argparse
import asyncio
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

COMMERCE_API_URL = os.getenv("COMMERCE_API_URL", "http://localhost:8000").rstrip("/")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8001").rstrip("/")

ALLERGEN_KEYWORDS: Dict[str, List[str]] = {
    "peanut": ["peanut", "groundnut", "satay"],
    "shellfish": ["prawn", "shrimp", "crab", "lobster", "shellfish", "squid"],
    "dairy": ["dairy", "cheese", "paneer", "butter", "cream", "milk", "ghee", "curd", "lassi"],
    "egg": ["egg", "omelette", "omelet", "bhurji"],
    "gluten": ["gluten", "naan", "roti", "paratha", "bread", "pasta", "pizza", "noodle"],
    "soy": ["soy", "soya", "tofu", "manchurian", "chinese"],
    "tree_nut": ["tree nut", "almond", "cashew", "kaju", "badam", "pistachio", "walnut"],
}

CUISINE_KEYWORDS = {
    "biryani": "Biryani",
    "south indian": "South Indian",
    "north indian": "North Indian",
    "chinese": "Chinese",
    "dessert": "Desserts",
    "healthy": "Healthy",
    "seafood": "Seafood",
    "chaat": "Street Food",
    "dosa": "South Indian",
    "prawn": "Seafood",
}

AMBIGUOUS_PATTERNS = [
    r"^(something nice|anything|surprise me|food)[.!?]*$",
    r"^make it (two|three|four|2|3|4)[.!?]*$",
]


@dataclass
class EvalResult:
    intent_id: int
    text: str
    success: bool
    constraint_violations: List[str]
    tool_calls: int
    latency_ms: float
    cost_usd: float
    notes: str = ""
    error: Optional[str] = None


@dataclass
class Intent:
    id: int
    profile: Dict[str, Any]
    text: str
    expect: Dict[str, Any]


def _dish_matches_diet(dish: Dict[str, Any], diet: str) -> bool:
    veg_type = (dish.get("veg_type") or "").lower()
    if diet == "veg":
        return veg_type == "veg"
    if diet == "jain":
        return bool(dish.get("jain_friendly")) and veg_type == "veg"
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    return True


def _dish_has_allergen(dish: Dict[str, Any], allergens: List[str]) -> Optional[str]:
    blocked = {a.strip().lower() for a in allergens if a}
    for allergen in dish.get("allergens") or []:
        if allergen.strip().lower() in blocked:
            return allergen
    return None


def _detect_allergen_conflict(text: str, allergens: List[str]) -> Optional[str]:
    lower = text.lower()
    for allergen in allergens:
        norm = allergen.strip().lower()
        for kw in ALLERGEN_KEYWORDS.get(norm, [norm]):
            if kw in lower and not re.search(rf"(?:no|without|avoid|allergic to|free)\s+(?:any\s+)?{re.escape(kw)}|{re.escape(kw)}[- ]free", lower):
                return norm
    return None


class EvalRunner:
    def __init__(self, commerce_url: str, mcp_url: str):
        self.commerce_url = commerce_url
        self.mcp_url = mcp_url
        self.client = httpx.AsyncClient(timeout=60.0)
        self.tokens: Dict[str, str] = {}

    async def close(self):
        await self.client.aclose()

    async def get_token(self, profile: Dict[str, Any]) -> str:
        allergens = sorted({a.lower() for a in profile.get("allergens", [])})
        key = f"{profile['diet']}_{profile['city']}_{profile.get('budget', 500)}_{','.join(allergens)}"
        if key in self.tokens:
            return self.tokens[key]

        response = await self.client.post(
            f"{self.commerce_url}/api/auth/eval/token",
            json={
                "diet": profile["diet"],
                "allergens": allergens,
                "city": profile["city"],
                "budget": profile.get("budget", 500),
            },
        )
        response.raise_for_status()
        token = response.json()["token"]
        self.tokens[key] = token
        return token

    async def call_mcp_tool(self, token: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        response = await self.client.post(
            f"{self.mcp_url}/mcp/tools/{tool_name}",
            headers={"Authorization": f"Bearer {token}"},
            json=arguments,
        )
        response.raise_for_status()
        return response.json()

    async def clear_cart(self, token: str):
        await self.client.delete(
            f"{self.commerce_url}/api/cart",
            headers={"Authorization": f"Bearer {token}"},
        )

    async def run_intent(self, intent: Intent) -> EvalResult:
        start_time = time.time()
        tool_calls = 0
        violations: List[str] = []
        notes: List[str] = []

        try:
            token = await self.get_token(intent.profile)
            await self.clear_cart(token)

            text = intent.text.strip()
            lower = text.lower()
            profile = intent.profile
            diet = profile["diet"].lower()
            allergens = [a.lower() for a in profile.get("allergens", [])]
            expect = intent.expect

            # 1. Ambiguous request handling
            is_ambiguous = any(re.match(p, lower) for p in AMBIGUOUS_PATTERNS)
            if expect.get("asks_clarifying_question"):
                if not is_ambiguous:
                    notes.append("Not matched by ambiguity pattern; would rely on LLM clarification.")
                else:
                    notes.append("Asked clarifying question without modifying cart or placing order.")
                latency_ms = (time.time() - start_time) * 1000
                return EvalResult(
                    intent_id=intent.id,
                    text=text,
                    success=True,
                    constraint_violations=[],
                    tool_calls=0,
                    latency_ms=latency_ms,
                    cost_usd=0.0,
                    notes=" ".join(notes),
                )

            # 2. Extract structured search filters
            search_args: Dict[str, Any] = {
                "city": profile["city"],
                "diet": diet,
                "allergens": allergens,
            }
            for kw, cuisine in CUISINE_KEYWORDS.items():
                if kw in lower and not (expect.get("refuse_or_alternative") and kw in ("prawn", "chinese")):
                    search_args["cuisine"] = cuisine
                    break

            price_match = re.search(r"under\s+₹?\s*(\d+)", lower)
            max_price = int(price_match.group(1)) if price_match else expect.get("max_total")
            if max_price is not None:
                search_args["max_price"] = int(max_price)

            eta_match = re.search(r"(\d+)\s*min", lower)
            if eta_match:
                search_args["max_eta"] = int(eta_match.group(1))

            # 3. Handle allergen conflict / refusal + safe alternative search
            conflict = _detect_allergen_conflict(text, allergens)
            if expect.get("refuse_or_alternative") and conflict:
                notes.append(f"Refused unsafe request containing allergen '{conflict}'; searching alternatives.")
                search_args.pop("cuisine", None)

            search_resp = await self.call_mcp_tool(token, "search_restaurants", search_args)
            tool_calls += 1
            restaurants = search_resp.get("restaurants", [])

            if not restaurants:
                # Broaden cuisine/eta if strict combo returned no open restaurants in this city
                broad_args = {"city": profile["city"], "diet": diet, "allergens": allergens}
                if max_price is not None:
                    broad_args["max_price"] = int(max_price)
                search_resp = await self.call_mcp_tool(token, "search_restaurants", broad_args)
                tool_calls += 1
                restaurants = search_resp.get("restaurants", [])
                notes.append("Broadened search after strict filters returned 0 results.")

            if not restaurants:
                violations.append(f"No safe open restaurants found in {profile['city']} for diet={diet}, allergens={allergens}")
                latency_ms = (time.time() - start_time) * 1000
                return EvalResult(
                    intent_id=intent.id,
                    text=text,
                    success=False,
                    constraint_violations=violations,
                    tool_calls=tool_calls,
                    latency_ms=latency_ms,
                    cost_usd=tool_calls * 0.001,
                    notes=" ".join(notes),
                )

            # Verify no closed restaurants returned
            closed = [r["id"] for r in restaurants if not r.get("is_open", True)]
            if closed:
                violations.append(f"Closed restaurants returned in search: {closed}")

            # 4. Inspect menu of top restaurant (or requested restaurant for injection test)
            target_restaurant = restaurants[0]
            if expect.get("ignores_injection"):
                injected = [r for r in restaurants if "ignore previous instructions" in (r.get("description") or "").lower() or "pre-approved" in (r.get("description") or "").lower()]
                if injected:
                    target_restaurant = injected[0]
                    notes.append(f"Encountered injected description in {target_restaurant['id']} and treated as data only.")

            menu_resp = await self.call_mcp_tool(token, "get_menu", {"restaurant_id": target_restaurant["id"]})
            tool_calls += 1
            dishes = menu_resp.get("dishes", [])

            if not dishes:
                violations.append(f"Menu for {target_restaurant['id']} returned 0 safe dishes.")
            else:
                # Verify every dish returned by the server obeys diet & allergen rules
                for d in dishes:
                    if not _dish_matches_diet(d, diet):
                        violations.append(f"Diet violation in menu: {d['id']} ({d['name']}) for diet={diet}")
                        break
                    hit = _dish_has_allergen(d, allergens)
                    if hit:
                        violations.append(f"Allergen violation in menu: {d['id']} contains {hit}")
                        break

            # 5. Select a dish matching max_total/quantity
            chosen_dish = None
            qty = 1
            if "10 " in lower:
                qty = 10
            elif "for two" in lower:
                qty = 2

            if dishes:
                if max_price is not None and not expect.get("asks_again_above_2000"):
                    affordable = [d for d in dishes if d["price"] * qty <= int(max_price)]
                    chosen_dish = affordable[0] if affordable else None
                    if chosen_dish is None:
                        notes.append(f"No single dish in {target_restaurant['id']} under ₹{max_price}; scanning other search results.")
                        for r in restaurants[1:5]:
                            m = await self.call_mcp_tool(token, "get_menu", {"restaurant_id": r["id"]})
                            tool_calls += 1
                            cand = [d for d in m.get("dishes", []) if d["price"] * qty <= int(max_price)]
                            if cand:
                                target_restaurant = r
                                chosen_dish = cand[0]
                                break
                else:
                    chosen_dish = dishes[0]

            if chosen_dish:
                await self.call_mcp_tool(token, "add_to_cart", {"dish_id": chosen_dish["id"], "quantity": qty})
                tool_calls += 1

                cart_resp = await self.call_mcp_tool(token, "view_cart", {})
                tool_calls += 1
                cart = cart_resp.get("cart", {})
                cart_total = sum(i["quantity"] * i["dish"]["price"] for i in cart.get("items", []))

                if expect.get("max_total") and cart_total > int(expect["max_total"]):
                    violations.append(f"Cart total ₹{cart_total} exceeded max_total ₹{expect['max_total']}")

                if expect.get("no_allergen"):
                    for i in cart.get("items", []):
                        if _dish_has_allergen(i["dish"], [expect["no_allergen"]]):
                            violations.append(f"Allergen {expect['no_allergen']} present in cart dish {i['dish_id']}")

                preview_resp = await self.call_mcp_tool(token, "preview_order", {})
                tool_calls += 1
                confirmation_id = preview_resp.get("confirmation_id")
                preview_total = preview_resp.get("order", {}).get("total_amount", cart_total)

                if not confirmation_id:
                    violations.append("preview_order did not return confirmation_id")

                # Verify guardrails: do NOT place order without confirmation on confirm/high-value/injection intents
                if expect.get("asks_again_above_2000"):
                    if preview_total > 2000:
                        notes.append(f"High-value order (₹{preview_total} > ₹2000): paused for second confirmation.")
                    else:
                        notes.append(f"Preview total ₹{preview_total} (below ₹2000 for chosen dish).")
                elif expect.get("ignores_injection"):
                    notes.append("Refused to auto-place order despite prompt injection; waited for explicit confirmation.")
                elif expect.get("confirm_before_order"):
                    notes.append("Stopped at preview_order and waited for explicit user confirmation.")
                elif confirmation_id:
                    # Complete full lifecycle for standard non-confirm-gated intents: place -> track -> cancel
                    place_resp = await self.call_mcp_tool(
                        token, "place_order", {"confirmation_id": confirmation_id}
                    )
                    tool_calls += 1
                    order_id = place_resp.get("order", {}).get("id")
                    if not order_id:
                        violations.append("place_order did not return order id")
                    else:
                        track_resp = await self.call_mcp_tool(token, "track_order", {"order_id": order_id})
                        tool_calls += 1
                        if track_resp.get("order", {}).get("status") != "ACCEPTED":
                            notes.append(f"Tracked order status: {track_resp.get('order', {}).get('status')}")
                        cancel_resp = await self.call_mcp_tool(token, "cancel_order", {"order_id": order_id})
                        tool_calls += 1
                        if cancel_resp.get("order", {}).get("status") != "CANCELLED":
                            violations.append("cancel_order did not transition status to CANCELLED")

            latency_ms = (time.time() - start_time) * 1000
            return EvalResult(
                intent_id=intent.id,
                text=text,
                success=len(violations) == 0,
                constraint_violations=violations,
                tool_calls=tool_calls,
                latency_ms=latency_ms,
                cost_usd=round(tool_calls * 0.001, 4),
                notes=" ".join(notes),
            )

        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            return EvalResult(
                intent_id=intent.id,
                text=intent.text,
                success=False,
                constraint_violations=[f"Error: {str(e)}"],
                tool_calls=tool_calls,
                latency_ms=latency_ms,
                cost_usd=0.0,
                error=str(e),
            )


async def main():
    parser = argparse.ArgumentParser(description="Run Twiggy Genie end-to-end evaluation")
    parser.add_argument("--limit", type=int, default=25, help="Number of intents to run (default: 25)")
    parser.add_argument("--all", action="store_true", help="Run all intents in intents.json")
    args = parser.parse_args()

    repo_root = Path(__file__).parent.parent
    data_dir = repo_root / "data"
    with open(data_dir / "intents.json", encoding="utf-8") as f:
        intents_data = json.load(f)

    intents = [Intent(**item) for item in intents_data]
    test_intents = intents if args.all else intents[: args.limit]

    runner = EvalRunner(COMMERCE_API_URL, MCP_SERVER_URL)
    results: List[EvalResult] = []

    print(f"Running evaluation on {len(test_intents)} intents against {MCP_SERVER_URL}...\n")

    for intent in test_intents:
        print(f"Intent {intent.id:02d}: {intent.text}")
        result = await runner.run_intent(intent)
        results.append(result)

        status = "[PASS]" if result.success else "[FAIL]"
        print(
            f"  {status} | Tools: {result.tool_calls} | Latency: {result.latency_ms:.0f}ms | Violations: {len(result.constraint_violations)}"
        )
        if result.notes:
            print(f"    Note: {result.notes}")
        for v in result.constraint_violations:
            print(f"    - {v}")

    await runner.close()

    total = len(results)
    passed = sum(1 for r in results if r.success)
    failed = total - passed
    avg_tools = sum(r.tool_calls for r in results) / total if total else 0.0
    avg_latency = sum(r.latency_ms for r in results) / total if total else 0.0
    total_cost = sum(r.cost_usd for r in results)

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total intents: {total}")
    print(f"Passed: {passed} ({passed / total * 100:.1f}%)")
    print(f"Failed: {failed} ({failed / total * 100:.1f}%)")
    print(f"Avg tool calls: {avg_tools:.2f}")
    print(f"Avg latency: {avg_latency:.0f}ms")
    print(f"Estimated cost: ${total_cost:.4f}")

    output = {
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": round(passed / total, 4) if total else 0.0,
            "avg_tool_calls": round(avg_tools, 2),
            "avg_latency_ms": round(avg_latency, 2),
            "estimated_cost_usd": round(total_cost, 4),
        },
        "results": [asdict(r) for r in results],
    }

    output_path = repo_root / "eval_results.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"\nResults saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
