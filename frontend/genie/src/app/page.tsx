"use client"

import { useState, useEffect, useCallback } from "react"
import { Chat } from "@/components/Chat"
import { CartPanel } from "@/components/CartPanel"
import { cn, formatCurrency, formatTime } from "@/lib/utils"
import { User, Cart, Order, Restaurant } from "@/types"
import { Menu, X, MapPin, User as UserIcon, LogOut, RefreshCw } from "lucide-react"

const API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || "http://localhost:8000"

export default function Home() {
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [cart, setCart] = useState<Cart | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [showLogin, setShowLogin] = useState(false)
  const [loginEmail, setLoginEmail] = useState("")
  const [loginPassword, setLoginPassword] = ""
  const [isLoading, setIsLoading] = useState(false)

  // Load user from localStorage on mount
  useEffect(() => {
    const savedToken = localStorage.getItem("twiggy_token")
    const savedUser = localStorage.getItem("twiggy_user")
    if (savedToken && savedUser) {
      setToken(savedToken)
      setUser(JSON.parse(savedUser))
      fetchCart()
      fetchOrders()
    } else {
      setShowLogin(true)
    }
  }, [])

  const fetchCart = useCallback(async () => {
    if (!token) return
    try {
      const response = await fetch(`${API_URL}/api/cart`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setCart(data.cart)
      }
    } catch (error) {
      console.error("Failed to fetch cart:", error)
    }
  }, [token])

  const fetchOrders = useCallback(async () => {
    if (!token) return
    try {
      const response = await fetch(`${API_URL}/api/cart/orders`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const data = await response.json()
        setOrders(data)
      }
    } catch (error) {
      console.error("Failed to fetch orders:", error)
    }
  }, [token])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsLoading(true)
    try {
      const response = await fetch(`${API_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      })
      if (response.ok) {
        const data = await response.json()
        const userResponse = await fetch(`${API_URL}/api/auth/me`, {
          headers: { Authorization: `Bearer ${data.access_token}` },
        })
        if (userResponse.ok) {
          const userData = await userResponse.json()
          setToken(data.access_token)
          setUser(userData)
          localStorage.setItem("twiggy_token", data.access_token)
          localStorage.setItem("twiggy_user", JSON.stringify(userData))
          setShowLogin(false)
          fetchCart()
          fetchOrders()
        }
      } else {
        alert("Invalid credentials")
      }
    } catch (error) {
      alert("Login failed")
    } finally {
      setIsLoading(false)
    }
  }

  const handleSignup = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsLoading(true)
    try {
      const response = await fetch(`${API_URL}/api/auth/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: loginEmail,
          password: loginPassword,
          name: "User",
          diet: "veg",
          allergens: [],
          budget: 500,
        }),
      })
      if (response.ok) {
        await handleLogin(e)
      } else {
        alert("Signup failed")
      }
    } catch (error) {
      alert("Signup failed")
    } finally {
      setIsLoading(false)
    }
  }

  const handleLogout = () => {
    setUser(null)
    setToken(null)
    setCart(null)
    setOrders([])
    localStorage.removeItem("twiggy_token")
    localStorage.removeItem("twiggy_user")
    setShowLogin(true)
  }

  const handleCartUpdate = (newCart: Cart) => {
    setCart(newCart)
  }

  const handleOrderUpdate = (order: Order) => {
    setOrders((prev) => [order, ...prev.filter((o) => o.id !== order.id)])
  }

  const handlePreviewOrder = async () => {
    // This is handled by the Chat component via tool calls
  }

  if (showLogin || !user || !token) {
    return (
      <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white dark:bg-gray-800 rounded-xl shadow-lg p-8">
          <div className="text-center mb-8">
            <div className="w-16 h-16 rounded-2xl bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center mx-auto mb-4">
              <UserIcon className="w-8 h-8 text-primary-600 dark:text-primary-400" />
            </div>
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Welcome to Twiggy Genie</h1>
            <p className="text-gray-500 dark:text-gray-400 mt-2">Order food with AI</p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Email</label>
              <input
                type="email"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                required
                className="w-full px-4 py-2.5 bg-gray-100 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">Password</label>
              <input
                type="password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                required
                className="w-full px-4 py-2.5 bg-gray-100 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg text-gray-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
            <button
              type="submit"
              disabled={isLoading}
              className="w-full py-2.5 bg-primary-500 text-white rounded-lg font-medium hover:bg-primary-600 disabled:opacity-50 transition-colors"
            >
              {isLoading ? "Signing in..." : "Sign In"}
            </button>
            <p className="text-center text-sm text-gray-500 dark:text-gray-400">
              Don't have an account?{" "}
              <button
                type="button"
                onClick={handleSignup}
                className="text-primary-500 hover:underline"
              >
                Sign up
              </button>
            </p>
          </form>

          <div className="mt-6 pt-6 border-t border-gray-200 dark:border-gray-700">
            <p className="text-center text-sm text-gray-500 dark:text-gray-400 mb-3">Or create a test user for evaluation</p>
            <button
              onClick={async () => {
                setIsLoading(true)
                try {
                  const response = await fetch(`${API_URL}/api/eval/token`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                      diet: "veg",
                      allergens: ["peanut"],
                      city: "Bengaluru",
                      budget: 500,
                    }),
                  })
                  if (response.ok) {
                    const data = await response.json()
                    const userResponse = await fetch(`${API_URL}/api/auth/me`, {
                      headers: { Authorization: `Bearer ${data.token}` },
                    })
                    if (userResponse.ok) {
                      const userData = await userResponse.json()
                      setToken(data.token)
                      setUser(userData)
                      localStorage.setItem("twiggy_token", data.token)
                      localStorage.setItem("twiggy_user", JSON.stringify(userData))
                      setShowLogin(false)
                      fetchCart()
                      fetchOrders()
                    }
                  }
                } catch (error) {
                  alert("Failed to create test user")
                } finally {
                  setIsLoading(false)
                }
              }}
              disabled={isLoading}
              className="w-full py-2.5 bg-gray-100 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600 disabled:opacity-50 transition-colors"
            >
              Create Test User (Veg, No Peanuts, Bengaluru)
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      {/* Mobile menu button */}
      <div className="lg:hidden fixed top-4 left-4 z-50">
        <button
          onClick={() => setIsSidebarOpen(true)}
          className="p-2 bg-white dark:bg-gray-800 rounded-lg shadow-lg border border-gray-200 dark:border-gray-700"
        >
          <Menu className="w-6 h-6 text-gray-700 dark:text-gray-300" />
        </button>
      </div>

      {/* Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-72 bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 transform transition-transform duration-300 lg:translate-x-0",
          isSidebarOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex flex-col h-full">
          {/* Header */}
          <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center">
                <UserIcon className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              </div>
              <div>
                <h2 className="font-semibold text-gray-900 dark:text-white">{user.name}</h2>
                <p className="text-xs text-gray-500 dark:text-gray-400">{user.email}</p>
              </div>
            </div>
            <button
              onClick={() => setIsSidebarOpen(false)}
              className="lg:hidden p-2 text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Profile */}
          <div className="p-4 border-b border-gray-200 dark:border-gray-700 space-y-3">
            <div className="flex items-center gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
              <MapPin className="w-5 h-5 text-gray-500" />
              <div className="flex-1">
                <p className="text-xs text-gray-500 dark:text-gray-400">Location</p>
                <p className="text-sm font-medium text-gray-900 dark:text-white">
                  {user.city || "Not set"}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
              <UserIcon className="w-5 h-5 text-gray-500" />
              <div className="flex-1">
                <p className="text-xs text-gray-500 dark:text-gray-400">Diet</p>
                <p className="text-sm font-medium text-gray-900 dark:text-white capitalize">{user.diet}</p>
              </div>
            </div>
            {user.allergens.length > 0 && (
              <div className="flex items-center gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
                <AlertCircle className="w-5 h-5 text-orange-500" />
                <div className="flex-1">
                  <p className="text-xs text-gray-500 dark:text-gray-400">Allergens</p>
                  <p className="text-sm font-medium text-gray-900 dark:text-white">
                    {user.allergens.join(", ")}
                  </p>
                </div>
              </div>
            )}
            <div className="flex items-center gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
              <RefreshCw className="w-5 h-5 text-gray-500" />
              <div className="flex-1">
                <p className="text-xs text-gray-500 dark:text-gray-400">Budget</p>
                <p className="text-sm font-medium text-gray-900 dark:text-white">
                  {formatCurrency(user.budget)}
                </p>
              </div>
            </div>
          </div>

          {/* Orders */}
          <div className="flex-1 overflow-y-auto p-4">
            <h3 className="font-semibold text-gray-900 dark:text-white mb-3">Recent Orders</h3>
            {orders.length === 0 ? (
              <p className="text-gray-500 dark:text-gray-400 text-sm text-center py-8">No orders yet</p>
            ) : (
              <div className="space-y-2">
                {orders.slice(0, 5).map((order) => (
                  <div
                    key={order.id}
                    className="p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg border border-gray-200 dark:border-gray-600"
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-medium text-sm text-gray-900 dark:text-white">
                        Order #{order.id}
                      </span>
                      <span className={cn("text-xs px-2 py-0.5 rounded-full", getStatusColor(order.status))}>
                        {getStatusIcon(order.status)} {order.status}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-xs text-gray-500 dark:text-gray-400">
                      <span>{formatCurrency(order.total_amount)}</span>
                      <span>•</span>
                      <span>{formatTime(order.eta_minutes)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Logout */}
          <div className="p-4 border-t border-gray-200 dark:border-gray-700">
            <button
              onClick={handleLogout}
              className="w-full py-2 px-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 text-red-600 dark:text-red-400 rounded-lg font-medium hover:bg-red-100 dark:hover:bg-red-900/30 transition-colors flex items-center justify-center gap-2"
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </button>
          </div>
        </div>
      </aside>

      {/* Overlay */}
      {isSidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setIsSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <main className="lg:ml-72 min-h-screen">
        <div className="max-w-6xl mx-auto p-4 lg:p-6">
          {/* Header */}
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-2xl lg:text-3xl font-bold text-gray-900 dark:text-white">Genie</h1>
              <p className="text-gray-500 dark:text-gray-400">Your AI food ordering assistant</p>
            </div>
            <button
              onClick={() => setIsSidebarOpen(true)}
              className="lg:hidden p-2 bg-white dark:bg-gray-800 rounded-lg shadow border border-gray-200 dark:border-gray-700"
            >
              <Menu className="w-6 h-6 text-gray-700 dark:text-gray-300" />
            </button>
          </div>

          {/* Layout */}
          <div className="grid lg:grid-cols-4 gap-6">
            {/* Chat */}
            <div className="lg:col-span-3 h-[calc(100vh-200px)] min-h-[500px]">
              <Chat
                userId={user.id}
                token={token}
                cart={cart}
                onCartUpdate={handleCartUpdate}
                onOrderUpdate={handleOrderUpdate}
              />
            </div>

            {/* Cart Panel */}
            <div className="lg:col-span-1">
              <CartPanel
                cart={cart}
                onUpdateQuantity={async (dishId, quantity) => {
                  try {
                    const response = await fetch(`${API_URL}/api/cart/items`, {
                      method: "POST",
                      headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`,
                      },
                      body: JSON.stringify({ dish_id: dishId, quantity }),
                    })
                    if (response.ok) {
                      const data = await response.json()
                      setCart(data.cart)
                    }
                  } catch (error) {
                    console.error("Failed to update cart:", error)
                  }
                }}
                onRemoveItem={async (dishId) => {
                  try {
                    const response = await fetch(`${API_URL}/api/cart/items/${dishId}`, {
                      method: "DELETE",
                      headers: { Authorization: `Bearer ${token}` },
                    })
                    if (response.ok) {
                      const data = await response.json()
                      setCart(data.cart)
                    }
                  } catch (error) {
                    console.error("Failed to remove item:", error)
                  }
                }}
                onPreviewOrder={handlePreviewOrder}
                onClearCart={async () => {
                  try {
                    const response = await fetch(`${API_URL}/api/cart`, {
                      method: "DELETE",
                      headers: { Authorization: `Bearer ${token}` },
                    })
                    if (response.ok) {
                      setCart({ ...cart!, items: [] })
                    }
                  } catch (error) {
                    console.error("Failed to clear cart:", error)
                  }
                }}
              />
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}