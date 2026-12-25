import { z } from "zod"

// MCP Tool schemas
export const searchRestaurantsSchema = z.object({
  city: z.string().optional(),
  cuisine: z.string().optional(),
  min_rating: z.number().optional(),
  max_price: z.number().optional(),
  max_eta: z.number().optional(),
  diet: z.string().optional(),
  allergens: z.array(z.string()).optional(),
})

export const getMenuSchema = z.object({
  restaurant_id: z.string(),
})

export const addToCartSchema = z.object({
  dish_id: z.string(),
  quantity: z.number().default(1),
})

export const viewCartSchema = z.object({})

export const previewOrderSchema = z.object({})

export const placeOrderSchema = z.object({
  confirmation_id: z.string(),
})

export const trackOrderSchema = z.object({
  order_id: z.number(),
})

export const cancelOrderSchema = z.object({
  order_id: z.number(),
})

export type SearchRestaurantsInput = z.infer<typeof searchRestaurantsSchema>
export type GetMenuInput = z.infer<typeof getMenuSchema>
export type AddToCartInput = z.infer<typeof addToCartSchema>
export type ViewCartInput = z.infer<typeof viewCartSchema>
export type PreviewOrderInput = z.infer<typeof previewOrderSchema>
export type PlaceOrderInput = z.infer<typeof placeOrderSchema>
export type TrackOrderInput = z.infer<typeof trackOrderSchema>
export type CancelOrderInput = z.infer<typeof cancelOrderSchema>

export type MCPToolName =
  | "search_restaurants"
  | "get_menu"
  | "add_to_cart"
  | "view_cart"
  | "preview_order"
  | "place_order"
  | "track_order"
  | "cancel_order"

export interface MCPToolCall {
  name: MCPToolName
  arguments: Record<string, unknown>
}

export interface MCPToolResult {
  success: boolean
  data?: unknown
  error?: string
}

const COMMERCE_API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || "http://localhost:8000"
const MCP_SERVER_URL = process.env.NEXT_PUBLIC_MCP_SERVER_URL || "http://localhost:8001"

async function callMCPServer(
  toolName: MCPToolName,
  args: Record<string, unknown>,
  token: string
): Promise<unknown> {
  const response = await fetch(`${MCP_SERVER_URL}/mcp/tools/${toolName}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(args || {}),
  })

  if (!response.ok) {
    let message = `MCP error: ${response.status}`
    try {
      const errBody = await response.json()
      if (errBody && typeof errBody.detail === "string") {
        message = errBody.detail
      } else if (typeof errBody === "string") {
        message = errBody
      }
    } catch {
      const text = await response.text().catch(() => "")
      if (text) message = text
    }
    throw new Error(message)
  }

  return response.json()
}

export async function updateCartItemQuantity(
  dishId: string,
  quantity: number,
  token: string
): Promise<MCPToolResult> {
  try {
    const response = await fetch(`${COMMERCE_API_URL}/api/cart/items/${dishId}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ quantity }),
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: `API error: ${response.status}` }))
      throw new Error(err.detail || `API error: ${response.status}`)
    }
    return { success: true, data: await response.json() }
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Unknown error" }
  }
}

export async function executeMCPTool(
  toolName: MCPToolName,
  args: Record<string, unknown>,
  token: string
): Promise<MCPToolResult> {
  try {
    const raw = (await callMCPServer(toolName, args, token)) as Record<string, unknown>

    // Unwrap MCP server envelope shapes so UI components get the underlying entity cleanly
    let result: unknown = raw
    if (toolName === "search_restaurants" && raw && "restaurants" in raw) {
      result = raw.restaurants
    } else if (toolName === "add_to_cart" && raw && "cart" in raw) {
      result = raw.cart
    } else if (toolName === "view_cart" && raw && "cart" in raw) {
      result = raw.cart
    } else if (toolName === "place_order" && raw && "order" in raw) {
      result = raw.order
    } else if (toolName === "track_order" && raw && "order" in raw) {
      result = raw.order
    } else if (toolName === "cancel_order" && raw && "order" in raw) {
      result = raw.order
    }

    return { success: true, data: result }
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Unknown error" }
  }
}

export const toolDefinitions = [
  {
    name: "search_restaurants",
    description: "Search for open restaurants with filters like city, cuisine, price, ETA, rating, diet, allergens",
    parameters: {
      type: "object",
      properties: {
        city: { type: "string", description: "City name" },
        cuisine: { type: "string", description: "Cuisine type" },
        min_rating: { type: "number", description: "Minimum rating (1-5)" },
        max_price: { type: "integer", description: "Maximum dish price in INR" },
        max_eta: { type: "integer", description: "Maximum ETA in minutes" },
        diet: { type: "string", description: "Diet: veg, nonveg, jain, eggetarian" },
        allergens: { type: "array", items: { type: "string" }, description: "Allergens to avoid" },
      },
    },
  },
  {
    name: "get_menu",
    description: "Get the diet- and allergen-filtered menu for a specific restaurant",
    parameters: {
      type: "object",
      properties: {
        restaurant_id: { type: "string", description: "Restaurant ID (e.g., R001)" },
      },
      required: ["restaurant_id"],
    },
  },
  {
    name: "add_to_cart",
    description: "Add a dish to the cart",
    parameters: {
      type: "object",
      properties: {
        dish_id: { type: "string", description: "Dish ID (e.g., D0001)" },
        quantity: { type: "integer", description: "Quantity", default: 1 },
      },
      required: ["dish_id"],
    },
  },
  {
    name: "view_cart",
    description: "View current cart contents",
    parameters: { type: "object", properties: {} },
  },
  {
    name: "preview_order",
    description: "Preview order and get a confirmation ID required before place_order",
    parameters: { type: "object", properties: {} },
  },
  {
    name: "place_order",
    description: "Place the order using confirmation_id from preview_order",
    parameters: {
      type: "object",
      properties: {
        confirmation_id: { type: "string", description: "Confirmation ID from preview_order" },
      },
      required: ["confirmation_id"],
    },
  },
  {
    name: "track_order",
    description: "Track order status",
    parameters: {
      type: "object",
      properties: {
        order_id: { type: "integer", description: "Order ID" },
      },
      required: ["order_id"],
    },
  },
  {
    name: "cancel_order",
    description: "Cancel an order",
    parameters: {
      type: "object",
      properties: {
        order_id: { type: "integer", description: "Order ID" },
      },
      required: ["order_id"],
    },
  },
]
