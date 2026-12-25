export interface User {
  id: number
  email: string
  name: string
  address?: string
  lat?: number
  lng?: number
  city?: string
  diet: "veg" | "nonveg" | "jain" | "eggetarian"
  allergens: string[]
  budget: number
  created_at: string
}

export interface Restaurant {
  id: string
  name: string
  city: string
  cuisine: string
  description?: string
  lat: number
  lng: number
  rating: number
  open_hours: string
  is_open: boolean
  price_band: number
  eta_minutes?: number
}

export interface Dish {
  id: string
  restaurant_id: string
  name: string
  veg_type: "veg" | "egg" | "nonveg"
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  price: number
  prep_minutes: number
  rating: number
}

export interface CartItem {
  id: number
  dish_id: string
  quantity: number
  dish: Dish
}

export interface Cart {
  id: number
  user_id: number
  items: CartItem[]
  total?: number
  created_at: string
  updated_at: string
}

export interface OrderPreviewData {
  confirmation_id: string
  total_amount: number
  eta_minutes: number
  restaurant: Restaurant
  items: Array<{ dish_id: string; quantity: number; price: number; name: string }>
  expires_at?: string
}

export interface OrderItem {
  id: number
  dish_id: string
  quantity: number
  price: number
  dish: Dish
}

export interface Order {
  id: number
  user_id: number
  restaurant_id: string
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED"
  total_amount: number
  eta_minutes: number
  confirmation_id?: string
  created_at: string
  updated_at: string
  items: OrderItem[]
  restaurant: Restaurant
}

export interface Message {
  id: string
  role: "user" | "assistant" | "tool"
  content: string
  tool_calls?: ToolCall[]
  tool_call_id?: string
}

export interface ToolCall {
  id: string
  name: string
  arguments: Record<string, unknown>
  result?: string
}

export interface ChatRequest {
  messages: Message[]
  user_id: number
  token: string
}

export interface ChatResponse {
  message: Message
}