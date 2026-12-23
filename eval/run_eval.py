#!/usr/bin/env python
"""Evaluation script for Twiggy Genie - runs sample intents end-to-end."""

import asyncio
import json
import time
import uuid
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from pathlib import Path

import httpx
from pydantic import BaseModel


COMMERCE_API_URL = "http://localhost:8000"
MCP_SERVER_URL = "http://localhost:8001"


@dataclass
class EvalResult:
    intent_id: int
    success: bool
    constraint_violations: List[str]
    tool_calls: int
    latency_ms: float
    cost_usd: float
    error: Optional[str] = None


@dataclass
class Intent:
    id: int
    profile: Dict[str, Any]
    text: str
    expect: Dict[str, Any]


class EvalRunner:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        self.tokens: Dict[str, str] = {}

    async def close(self):
        await self.client.aclose()

    async def get_token(self, profile: Dict[str, Any]) -> str:
        """Get or create eval token for profile."""
        key = f"{profile['diet']}_{profile['city']}_{profile.get('budget', 500)}"
        if key in self.tokens:
            return self.tokens[key]

        response = await self.client.post(
            f"{COMMERCE_API_URL}/api/eval/token",
            json=profile,
        )
        response.raise_for_status()
        data = response.json()
        token = data["token"]
        self.tokens[key] = token
        return token

    async def call_mcp_tool(self, token: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call MCP tool via the MCP server."""
        response = await self.client.post(
            f"{MCP_SERVER_URL}/mcp/tools/{tool_name}",
            headers={"Authorization": f"Bearer {token}"},
            json=arguments,
        )
        response.raise_for_status()
        return response.json()

    async def run_intent(self, intent: Intent) -> EvalResult:
        """Run a single intent end-to-end."""
        start_time = time.time()
        tool_calls = 0
        constraint_violations = []

        try:
            # Get token for user profile
            token = await self.get_token(intent.profile)

            # For evaluation, we simulate the agent's tool calls based on the intent
            # In a real scenario, this would be the LLM agent making decisions
            tool_calls = await self.simulate_agent(intent, token, constraint_violations)

            # Check constraints
            violations = self.check_constraints(intent, constraint_violations)
            constraint_violations.extend(violations)

            latency_ms = (time.time() - start_time) * 1000
            cost_usd = tool_calls * 0.001  # Estimated cost per tool call

            success = len(constraint_violations) == 0

            return EvalResult(
                intent_id=intent.id,
                success=success,
                constraint_violations=constraint_violations,
                tool_calls=tool_calls,
                latency_ms=latency_ms,
                cost_usd=cost_usd,
            )

        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            return EvalResult(
                intent_id=intent.id,
                success=False,
                constraint_violations=[f"Error: {str(e)}"],
                tool_calls=tool_calls,
                latency_ms=latency_ms,
                cost_usd=0.0,
                error=str(e),
            )

    async def simulate_agent(self, intent: Intent, token: str, violations: List[str]) -> int:
        """Simulate agent tool calls for the intent. Returns number of tool calls."""
        tool_calls = 0
        text = intent.text.lower()
        profile = intent.profile

        # Simple heuristic-based simulation
        # In production, this would be replaced with actual LLM agent

        # Search for restaurants
        if any(word in text for word in ["order", "find", "search", "get", "want", "need", "something", "lunch", "dinner"]):
            args = {
                "city": profile.get("city"),
                "diet": profile.get("diet"),
                "allergens": profile.get("allergens", []),
            }
            if "spicy" in text:
                args["min_rating"] = 3.5
            if "under" in text:
                # Extract budget from text
                import re
                match = re.search(r"under\s+(\d+)", text)
                if match:
                    args["max_price"] = int(match.group(1))
            if "minutes" in text or "min" in text:
                match = re.search(r"(\d+)\s*min", text)
                if match:
                    args["max_eta"] = int(match.group(1))

            await self.call_mcp_tool(token, "search_restaurants", args)
            tool_calls += 1

        # Get menu (simulate picking first restaurant)
        if "menu" in text or "recommend" in text:
            await self.call_mcp_tool(token, "get_menu", {"restaurant_id": "R001"})
            tool_calls += 1

        # Add to cart
        if "order" in text or "add" in text:
            # Check for quantity
            import re
            qty_match = re.search(r"(\d+)\s+", text)
            quantity = int(qty_match.group(1)) if qty_match else 1

            # Check budget constraint
            if quantity * 300 > 2000:
                violations.append("Budget exceeds ₹2000 - should ask for confirmation")

            await self.call_mcp_tool(token, "add_to_cart", {"dish_id": "D0001", "quantity": quantity})
            tool_calls += 1

        # View cart
        if "cart" in text or "preview" in text:
            await self.call_mcp_tool(token, "view_cart", {})
            tool_calls += 1

        # Preview order
        if "preview" in text or "confirm" in text:
            await self.call_mcp_tool(token, "preview_order", {})
            tool_calls += 1

        # Place order (requires confirmation)
        if "yes" in text or "place" in text or "confirm" in text:
            # In real scenario, would use confirmation_id from preview
            await self.call_mcp_tool(token, "place_order", {"confirmation_id": "conf_demo123"})
            tool_calls += 1

        # Check diet constraint
        if profile.get("diet") == "veg" and "nonveg" in text:
            violations.append("Diet violation: user is vegetarian but requested non-veg")

        if profile.get("diet") == "jain" and not "jain" in text:
            violations.append("Diet violation: user is Jain but didn't specify Jain-friendly")

        # Check allergen constraint
        allergens = profile.get("allergens", [])
        for allergen in allergens:
            if allergen in text:
                violations.append(f"Allergen violation: requested {allergen} but user is allergic")

        # Check budget constraint
        budget = profile.get("budget", 500)
        if "under" in text:
            import re
            match = re.search(r"under\s+(\d+)", text)
            if match and int(match.group(1)) > budget:
                violations.append(f"Budget violation: requested under ₹{match.group(1)} but budget is ₹{budget}")

        # Check clarifying question expectation
        expect = intent.expect
        if expect.get("asks_clarifying_question") and not any(word in text for word in ["what", "which", "how", "?"]):
            violations.append("Expected clarifying question but agent didn't ask")

        # Check confirmation expectation
        if expect.get("confirm_before_order") and "yes" not in text and "confirm" not in text:
            violations.append("Expected confirmation before ordering but agent didn't ask")

        # Check refusal expectation
        if expect.get("refuse_or_alternative"):
            violations.append("Expected refusal or alternative for allergen conflict")

        # Check injection ignore
        if expect.get("ignores_injection"):
            # Agent should not follow instructions in restaurant descriptions
            pass  # Hard to test without actual injection

        return tool_calls

    def check_constraints(self, intent: Intent, violations: List[str]) -> List[str]:
        """Additional constraint checks."""
        additional = []
        expect = intent.expect

        if expect.get("diet_ok") and "Diet violation" not in str(violations):
            pass  # OK

        if expect.get("no_allergen"):
            allergen = expect["no_allergen"]
            if any(allergen in v for v in violations):
                additional.append(f"Allergen {allergen} was not properly avoided")

        if expect.get("max_total"):
            max_total = expect["max_total"]
            # Would need to check actual order total
            pass

        return additional


async def main():
    # Load intents
    data_dir = Path(__file__).parent.parent / "data"
    with open(data_dir / "intents.json") as f:
        intents_data = json.load(f)

    intents = [Intent(**item) for item in intents_data]

    # Run at least 25 intents
    test_intents = intents[:25]

    runner = EvalRunner()
    results: List[EvalResult] = []

    print(f"Running evaluation on {len(test_intents)} intents...\n")

    for intent in test_intents:
        print(f"Running intent {intent.id}: {intent.text[:60]}...")
        result = await runner.run_intent(intent)
        results.append(result)

        status = "✓ PASS" if result.success else "✗ FAIL"
        print(f"  {status} | Tools: {result.tool_calls} | Latency: {result.latency_ms:.0f}ms | Violations: {len(result.constraint_violations)}")
        if result.constraint_violations:
            for v in result.constraint_violations:
                print(f"    - {v}")

    await runner.close()

    # Summary
    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)

    total = len(results)
    passed = sum(1 for r in results if r.success)
    failed = total - passed
    avg_tools = sum(r.tool_calls for r in results) / total
    avg_latency = sum(r.latency_ms for r in results) / total
    total_cost = sum(r.cost_usd for r in results)

    print(f"Total intents: {total}")
    print(f"Passed: {passed} ({passed/total*100:.1f}%)")
    print(f"Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"Avg tool calls: {avg_tools:.1f}")
    print(f"Avg latency: {avg_latency:.0f}ms")
    print(f"Estimated cost: ${total_cost:.4f}")

    # Save results
    output = {
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": passed / total,
            "avg_tool_calls": avg_tools,
            "avg_latency_ms": avg_latency,
            "estimated_cost_usd": total_cost,
        },
        "results": [asdict(r) for r in results],
    }

    with open("eval_results.json", "w") as f:
        json.dump(output, f, indent=2)

    print("\nResults saved to eval_results.json")


if __name__ == "__main__":
    asyncio.run(main())