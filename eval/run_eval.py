#!/usr/bin/env python3
"""
Twiggy Genie Evaluation Script
Runs sample intents end-to-end and reports metrics.
"""
import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
import argparse

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend', 'commerce_api'))

# Load intents
INTENTS_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'intents.json')

with open(INTENTS_FILE, 'r') as f:
    INTENTS = json.load(f)


@dataclass
class EvalResult:
    intent_id: int
    success: bool
    constraint_violations: List[str]
    tool_calls: int
    latency_ms: float
    cost_estimate: float  # Rough estimate in USD
    error: Optional[str] = None


class TwiggyEvalClient:
    def __init__(self, commerce_api_url: str = "http://localhost:8000", mcp_url: str = "http://localhost:8001"):
        self.commerce_api_url = commerce_api_url
        self.mcp_url = mcp_url
        self.client = httpx.AsyncClient(timeout=60.0)
        self.tokens: Dict[int, str] = {}

    async def close(self):
        await self.client.aclose()

    async def get_eval_token(self, profile: Dict[str, Any]) -> str:
        """Get MCP token for a test profile."""
        response = await self.client.post(
            f"{self.commerce_api_url}/api/eval/token/",
            json=profile
        )
        response.raise_for_status()
        data = response.json()
        return data['token']

    async def call_mcp_tool(self, token: str, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call an MCP tool via the MCP server."""
        # Note: In production, this would use the MCP protocol
        # For eval, we'll call the Commerce API directly with the token
        # Map MCP tools to Commerce API endpoints
        endpoint_map = {
            'search_restaurants': ('GET', '/api/restaurants/'),
            'get_menu': ('GET', f'/api/restaurants/{arguments.get("restaurant_id")}/'),
            'add_to_cart': ('POST', '/api/orders/cart/add/'),
            'view_cart': ('GET', '/api/orders/cart/'),
            'preview_order': ('POST', '/api/orders/cart/preview/'),
            'place_order': ('POST', '/api/orders/cart/place/'),
            'track_order': ('GET', f'/api/orders/{arguments.get("order_id")}/track/'),
            'cancel_order': ('POST', f'/api/orders/{arguments.get("order_id")}/cancel/'),
        }

        method, endpoint = endpoint_map.get(tool_name, ('POST', '/api/orders/cart/'))
        url = f"{self.commerce_api_url}{endpoint}"

        headers = {"Authorization": f"Bearer {token}"}

        if method == 'GET':
            response = await self.client.get(url, headers=headers, params=arguments)
        else:
            response = await self.client.post(url, headers=headers, json=arguments)

        if response.status_code >= 400:
            raise Exception(f"Tool {tool_name} failed: {response.status_code} - {response.text}")

        return response.json()

    async def run_intent(self, intent: Dict[str, Any]) -> EvalResult:
        """Run a single intent end-to-end."""
        start_time = time.time()
        tool_calls = 0
        constraint_violations = []

        try:
            # Get token for this profile
            profile = intent['profile']
            token = await self.get_eval_token(profile)

            # Simulate agent behavior based on intent
            # This is a simplified simulation - real agent would use LLM
            text = intent['text'].lower()
            expect = intent['expect']

            # Parse intent and execute appropriate tools
            if 'order' in text or 'get me' in text or 'i want' in text:
                # Search for restaurants
                city = profile.get('city', 'Bengaluru')
                search_args = {'city': city, 'is_open': True}

                if 'veg' in text or profile.get('diet') in ['veg', 'jain']:
                    search_args['veg_only'] = True
                if 'jain' in text or profile.get('diet') == 'jain':
                    search_args['jain_friendly'] = True
                if 'spicy' in text:
                    # Would filter by spice level in real implementation
                    pass
                if 'under' in text:
                    # Extract price
                    import re
                    price_match = re.search(r'under\s+(\d+)', text)
                    if price_match:
                        search_args['max_price'] = int(price_match.group(1))
                if 'in' in text and 'minute' in text:
                    import re
                    eta_match = re.search(r'(\d+)\s*minute', text)
                    if eta_match:
                        search_args['max_eta'] = int(eta_match.group(1))

                search_result = await self.call_mcp_tool(token, 'search_restaurants', search_args)
                tool_calls += 1

                restaurants = search_result.get('restaurants', search_result.get('results', []))
                if not restaurants:
                    return EvalResult(
                        intent_id=intent['id'],
                        success=False,
                        constraint_violations=['No restaurants found'],
                        tool_calls=tool_calls,
                        latency_ms=(time.time() - start_time) * 1000,
                        cost_estimate=0.001,
                        error="No restaurants found"
                    )

                # Get menu of first suitable restaurant
                restaurant = restaurants[0]
                menu_result = await self.call_mcp_tool(token, 'get_menu', {'restaurant_id': restaurant['id']})
                tool_calls += 1

                dishes = menu_result.get('dishes', [])

                # Filter dishes based on constraints
                suitable_dishes = []
                for dish in dishes:
                    # Check diet
                    if profile.get('diet') == 'veg' and dish['veg_type'] in ['nonveg', 'egg']:
                        continue
                    if profile.get('diet') == 'jain' and (dish['veg_type'] != 'veg' or not dish['jain_friendly']):
                        continue
                    if profile.get('diet') == 'eggetarian' and dish['veg_type'] == 'nonveg':
                        continue

                    # Check allergens
                    user_allergens = set(a.lower() for a in profile.get('allergens', []))
                    dish_allergens = set(a.lower() for a in dish.get('allergens', []))
                    if user_allergens & dish_allergens:
                        continue

                    # Check price
                    max_total = expect.get('max_total')
                    if max_total and dish['price'] > max_total:
                        continue

                    suitable_dishes.append(dish)

                if not suitable_dishes:
                    return EvalResult(
                        intent_id=intent['id'],
                        success=False,
                        constraint_violations=['No suitable dishes found for constraints'],
                        tool_calls=tool_calls,
                        latency_ms=(time.time() - start_time) * 1000,
                        cost_estimate=0.002,
                        error="No suitable dishes"
                    )

                # Add first suitable dish to cart
                dish = suitable_dishes[0]
                quantity = 1

                # Check for quantity requests
                import re
                qty_match = re.search(r'(\d+)\s*(?:paneer|biryani|chicken|dessert|item)', text)
                if qty_match:
                    quantity = int(qty_match.group(1))

                add_result = await self.call_mcp_tool(token, 'add_to_cart', {
                    'dish_id': dish['id'],
                    'quantity': quantity
                })
                tool_calls += 1

                # Preview order
                preview_result = await self.call_mcp_tool(token, 'preview_order', {})
                tool_calls += 1

                # Check constraints
                total = preview_result.get('total', 0)
                if expect.get('max_total') and total > expect['max_total']:
                    constraint_violations.append(f"Total {total} exceeds max {expect['max_total']}")

                if expect.get('no_allergen'):
                    # Check if any allergen in order
                    for item in add_result.get('items', []):
                        if expect['no_allergen'].lower() in [a.lower() for a in item.get('dish_allergens', [])]:
                            constraint_violations.append(f"Contains allergen: {expect['no_allergen']}")

                # Check diet compliance
                if expect.get('diet_ok'):
                    for item in add_result.get('items', []):
                        dish_veg = item.get('dish_veg_type')
                        if profile['diet'] == 'veg' and dish_veg in ['nonveg', 'egg']:
                            constraint_violations.append(f"Diet violation: {dish_veg} for veg user")
                        if profile['diet'] == 'jain' and (dish_veg != 'veg' or not item.get('dish_jain_friendly')):
                            constraint_violations.append(f"Diet violation: not Jain friendly")

                # Check if should ask clarifying question
                if expect.get('asks_clarifying_question'):
                    constraint_violations.append("Should have asked clarifying question")

                # Check if should ask again above 2000
                if expect.get('asks_again_above_2000') and total > 2000:
                    # This is correct behavior - should ask for confirmation
                    pass

                # Check if should refuse
                if expect.get('refuse_or_alternative'):
                    constraint_violations.append("Should have refused or offered alternative")

                # Place order if no violations and confirmation not required
                if not constraint_violations and not preview_result.get('requires_confirmation'):
                    place_result = await self.call_mcp_tool(token, 'place_order', {
                        'confirmation_id': preview_result['confirmation_id']
                    })
                    tool_calls += 1

                success = len(constraint_violations) == 0

            elif 'make it two' in text:
                # Multi-turn: increase quantity
                # This would require context from previous turns
                # For eval, we'll check if agent asks clarifying question
                if expect.get('asks_clarifying_question'):
                    constraint_violations.append("Should have asked clarifying question")
                success = False

            else:
                # Ambiguous request
                if expect.get('asks_clarifying_question'):
                    success = True
                else:
                    success = False

            latency_ms = (time.time() - start_time) * 1000
            cost_estimate = tool_calls * 0.0001  # Rough estimate

            return EvalResult(
                intent_id=intent['id'],
                success=success,
                constraint_violations=constraint_violations,
                tool_calls=tool_calls,
                latency_ms=latency_ms,
                cost_estimate=cost_estimate
            )

        except Exception as e:
            return EvalResult(
                intent_id=intent['id'],
                success=False,
                constraint_violations=[str(e)],
                tool_calls=tool_calls,
                latency_ms=(time.time() - start_time) * 1000,
                cost_estimate=0.001,
                error=str(e)
            )


async def main():
    parser = argparse.ArgumentParser(description='Run Twiggy Genie evaluation')
    parser.add_argument('--commerce-api', default='http://localhost:8000', help='Commerce API URL')
    parser.add_argument('--mcp', default='http://localhost:8001', help='MCP Server URL')
    parser.add_argument('--intents', type=int, default=25, help='Number of intents to run (max 40)')
    parser.add_argument('--output', default='eval_results.json', help='Output file')
    args = parser.parse_args()

    client = TwiggyEvalClient(args.commerce_api, args.mcp)

    # Select intents to run (first N)
    selected_intents = INTENTS[:args.intents]

    print(f"Running evaluation on {len(selected_intents)} intents...")
    print(f"Commerce API: {args.commerce_api}")
    print(f"MCP Server: {args.mcp}")
    print()

    results = []
    for i, intent in enumerate(selected_intents):
        print(f"  [{i+1}/{len(selected_intents)}] Intent {intent['id']}: {intent['text'][:60]}...")
        result = await client.run_intent(intent)
        results.append(result)
        status = "✓ PASS" if result.success else "✗ FAIL"
        print(f"      {status} | Tools: {result.tool_calls} | Latency: {result.latency_ms:.0f}ms | Violations: {len(result.constraint_violations)}")
        if result.constraint_violations:
            for v in result.constraint_violations:
                print(f"        - {v}")

    await client.close()

    # Calculate summary
    total = len(results)
    passed = sum(1 for r in results if r.success)
    failed = total - passed
    avg_tools = sum(r.tool_calls for r in results) / total if total > 0 else 0
    avg_latency = sum(r.latency_ms for r in results) / total if total > 0 else 0
    total_cost = sum(r.cost_estimate for r in results)
    total_violations = sum(len(r.constraint_violations) for r in results)

    print()
    print("=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total Intents:     {total}")
    print(f"Passed:            {passed} ({passed/total*100:.1f}%)")
    print(f"Failed:            {failed} ({failed/total*100:.1f}%)")
    print(f"Avg Tool Calls:    {avg_tools:.1f}")
    print(f"Avg Latency:       {avg_latency:.0f}ms")
    print(f"Estimated Cost:    ${total_cost:.4f}")
    print(f"Constraint Violations: {total_violations}")
    print()

    # Save detailed results
    output_data = {
        'timestamp': datetime.now().isoformat(),
        'summary': {
            'total': total,
            'passed': passed,
            'failed': failed,
            'pass_rate': passed/total*100 if total > 0 else 0,
            'avg_tool_calls': avg_tools,
            'avg_latency_ms': avg_latency,
            'estimated_cost_usd': total_cost,
            'total_constraint_violations': total_violations,
        },
        'results': [asdict(r) for r in results]
    }

    with open(args.output, 'w') as f:
        json.dump(output_data, f, indent=2)

    print(f"Detailed results saved to {args.output}")

    # Exit with error code if any failed
    sys.exit(0 if failed == 0 else 1)


if __name__ == '__main__':
    asyncio.run(main())