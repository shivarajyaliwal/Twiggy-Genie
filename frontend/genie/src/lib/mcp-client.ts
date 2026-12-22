import type {
  Restaurant,
  Dish,
  Cart,
  CartItem,
  OrderPreview,
  Order,
  TrackOrderResponse,
  SearchRestaurantsParams,
} from '@/types';

const MCP_SERVER_URL = process.env.NEXT_PUBLIC_MCP_SERVER_URL || 'http://localhost:8001';
const COMMERCE_API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || 'http://localhost:8000';

class MCPClient {
  private token: string | null = null;
  private baseUrl: string;

  constructor(baseUrl: string = MCP_SERVER_URL) {
    this.baseUrl = baseUrl;
  }

  setToken(token: string) {
    this.token = token;
  }

  clearToken() {
    this.token = null;
  }

  private async request<T>(method: string, path: string, body?: any): Promise<T> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    };

    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
  }

  // Restaurant search
  async searchRestaurants(params: SearchRestaurantsParams = {}): Promise<{ restaurants: Restaurant[]; count: number }> {
    const queryParams = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null) {
        queryParams.append(key, String(value));
      }
    });

    return this.request('GET', `/mcp/tools/search_restaurants?${queryParams.toString()}`);
  }

  async getMenu(restaurantId: string): Promise<{ restaurant_id: string; restaurant_name: string; dishes: Dish[] }> {
    return this.request('POST', '/mcp/tools/get_menu', { restaurant_id: restaurantId });
  }

  // Cart operations
  async addToCart(dishId: string, quantity: number = 1): Promise<Cart> {
    return this.request('POST', '/mcp/tools/add_to_cart', { dish_id: dishId, quantity });
  }

  async viewCart(): Promise<Cart> {
    return this.request('GET', '/mcp/tools/view_cart');
  }

  async previewOrder(): Promise<OrderPreview> {
    return this.request('POST', '/mcp/tools/preview_order');
  }

  async placeOrder(confirmationId: string): Promise<Order> {
    return this.request('POST', '/mcp/tools/place_order', { confirmation_id: confirmationId });
  }

  async trackOrder(orderId: string): Promise<TrackOrderResponse> {
    return this.request('POST', '/mcp/tools/track_order', { order_id: orderId });
  }

  async cancelOrder(orderId: string): Promise<{ message: string }> {
    return this.request('POST', '/mcp/tools/cancel_order', { order_id: orderId });
  }

  // Direct Commerce API calls for auth
  async login(email: string, password: string): Promise<{ access: string; refresh: string; user: any }> {
    const response = await fetch(`${COMMERCE_API_URL}/api/auth/login/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Login failed');
    }

    const data = await response.json();
    this.setToken(data.access);
    return data;
  }

  async register(userData: {
    username: string;
    email: string;
    password: string;
    password_confirm: string;
    diet: string;
    allergens: string[];
    city: string;
    address: string;
    default_budget: number;
  }): Promise<{ access: string; refresh: string; user: any }> {
    const response = await fetch(`${COMMERCE_API_URL}/api/auth/register/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(userData),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Registration failed');
    }

    const data = await response.json();
    this.setToken(data.access);
    return data;
  }

  async getProfile(): Promise<any> {
    return this.request('GET', '/api/auth/profile/');
  }
}

export const mcpClient = new MCPClient();