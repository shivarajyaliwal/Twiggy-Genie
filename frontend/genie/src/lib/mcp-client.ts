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

async function callAPI(
  method: string,
  path: string,
  token: string,
  data?: Record<string, unknown>
): Promise<unknown> {
  const response = await fetch(`${COMMERCE_API_URL}${path}`, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: data ? JSON.stringify(data) : undefined,
  })

  if (!response.ok) {
    const error = await response.text()
    throw new Error(error || `API error: ${response.status}`)
  }

  return response.json()
}

export async function executeMCPTool(
  toolName: MCPToolName,
  args: Record<string, unknown>,
  token: string
): Promise<MCPToolResult> {
  try {
    let result: unknown

    switch (toolName) {
      case "search_restaurants":
        result = await callAPI("GET", "/api/restaurants/search", token, undefined, args)
        break
      case "get_menu":
        result = await callAPI("GET", `/api/restaurants/${args.restaurant_id}/menu`, token)
        break
      case "add_to_cart":
        result = await callAPI("POST", "/api/cart/items", token, args)
        break
      case "view_cart":
        result = await callAPI("GET", "/api/cart", token)
        break
      case "preview_order":
        result = await callAPI("POST", "/api/cart/preview", token)
        break
      case "place_order":
        result = await callAPI("POST", "/api/cart/place", token, args)
        break
      case "track_order":
        result = await callAPI("GET", `/api/cart/orders/${args.order_id}`, token)
        break
      case "cancel_order":
        result = await callAPI("POST", `/api/cart/orders/${args.order_id}/cancel`, token)
        break
      default:
        throw new Error(`Unknown tool: ${toolName}`)
    }

    return { success: true, data: result }
  } catch (error) {
    return { success: false, error: error instanceof Error ? error.message : "Unknown error" }
  }
}

export const toolDefinitions = [
  {
    name: "search_restaurants",
    description: "Search for restaurants with filters like city, cuisine, price, rating, diet, allergens",
    parameters: searchRestaurantsSchema,
  },
  {
    name: "get_menu",
    description: "Get the menu for a specific restaurant",
    parameters: getMenuSchema,
  },
  {
    name: "add_to_cart",
    description: "Add a dish to the cart",
    parameters: addToCartSchema,
  },
  {
    name: "view_cart",
    description: "View current cart contents",
    parameters: viewCartSchema,
  },
  {
    name: "preview_order",
    description: "Preview order and get a confirmation ID",
    parameters: previewOrderSchema,
  },
  {
    name: "place_order",
    description: "Place the order using confirmation ID from preview_order",
    parameters: placeOrderSchema,
  },
  {
    name: "track_order",
    description: "Track order status",
    parameters: trackOrderSchema,
  },
  {
    name: "cancel_order",
    description: "Cancel an order",
    parameters: cancelOrderSchema,
  },
]