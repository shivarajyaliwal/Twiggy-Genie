export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  price_band: number;
  is_currently_open: boolean;
  delivery_eta_range?: { min: number; max: number };
}

export interface Dish {
  id: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  delivery_eta?: number;
}

export interface CartItem {
  id: number;
  dish_id: string;
  dish_name: string;
  dish_price: number;
  dish_veg_type: string;
  dish_allergens: string[];
  dish_jain_friendly: boolean;
  dish_spice_level: number;
  restaurant_name: string;
  restaurant_id: string;
  quantity: number;
  subtotal: number;
}

export interface Cart {
  items: CartItem[];
  total: number;
  item_count: number;
  restaurant_id?: string;
  restaurant_name?: string;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  order_summary: {
    restaurant: string;
    items: Array<{
      name: string;
      quantity: number;
      price: number;
    }>;
    subtotal: number;
    delivery_fee: number;
    tax: number;
    total: number;
  };
  total: number;
  estimated_delivery_time: string;
  requires_confirmation: boolean;
}

export interface Order {
  id: string;
  restaurant: string;
  restaurant_name: string;
  status: string;
  status_display: string;
  items: Array<{
    dish_id: string;
    name: string;
    quantity: number;
    price: number;
    subtotal: number;
  }>;
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  delivery_address: string;
  estimated_delivery_time: string;
  placed_at: string;
  can_cancel: boolean;
}

export interface TrackOrderResponse {
  order_id: string;
  status: string;
  status_display: string;
  estimated_delivery_time: string;
  delivered_at: string | null;
  status_history: Array<{
    status: string;
    timestamp: string;
    note: string;
  }>;
}

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  diet: 'veg' | 'jain' | 'eggetarian' | 'nonveg';
  allergens: string[];
  city: string;
  address: string;
  default_budget: number;
  latitude: number | null;
  longitude: number | null;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant' | 'tool';
  content: string;
  tool_calls?: ToolCall[];
  tool_call_id?: string;
  name?: string;
  timestamp: Date;
}

export interface ToolCall {
  id: string;
  name: string;
  arguments: Record<string, any>;
  result?: any;
  status: 'pending' | 'completed' | 'error';
}

export interface SearchRestaurantsParams {
  city?: string;
  cuisine?: string;
  veg_only?: boolean;
  jain_friendly?: boolean;
  max_price?: number;
  min_rating?: number;
  max_eta?: number;
  is_open?: boolean;
}