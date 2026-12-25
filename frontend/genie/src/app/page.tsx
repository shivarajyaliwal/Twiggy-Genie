"use client"

import { useState, useEffect, useCallback } from "react"
import { Chat } from "@/components/Chat"
import { CartPanel } from "@/components/CartPanel"
import { LiveOrderTracker } from "@/components/LiveOrderTracker"
import { cn, formatCurrency, formatTime, getStatusColor, getStatusIcon } from "@/lib/utils"
import { User, Cart, Order, OrderPreviewData } from "@/types"
import {
  Menu,
  X,
  MapPin,
  LogOut,
  RefreshCw,
  ShieldAlert,
  Wallet,
  Sparkles,
  Sun,
  Moon,
  Leaf,
  Mic,
  Radio,
  Cpu,
  UtensilsCrossed,
  ArrowRight,
  ShoppingBag,
} from "lucide-react"

const API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || "http://localhost:8000"

export default function Home() {
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [cart, setCart] = useState<Cart | null>(null)
  const [orders, setOrders] = useState<Order[]>([])
  const [previewData, setPreviewData] = useState<OrderPreviewData | null>(null)
  const [isPreviewing, setIsPreviewing] = useState(false)
  const [needsSecondConfirm, setNeedsSecondConfirm] = useState(false)
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [showLogin, setShowLogin] = useState(false)
  const [authMode, setAuthMode] = useState<"login" | "signup">("login")
  const [loginEmail, setLoginEmail] = useState("")
  const [loginPassword, setLoginPassword] = useState("")
  const [signupCity, setSignupCity] = useState("Bengaluru")
  const [signupDiet, setSignupDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg")
  const [signupAllergens, setSignupAllergens] = useState("")
  const [signupBudget, setSignupBudget] = useState(500)
  const [signupAddress, setSignupAddress] = useState("")
  const [authError, setAuthError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [darkMode, setDarkMode] = useState(false)
  const [mobileTab, setMobileTab] = useState<"chat" | "cart">("chat")

  // Theme initialization
  useEffect(() => {
    const savedTheme = localStorage.getItem("twiggy_theme")
    const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches
    const useDark = savedTheme ? savedTheme === "dark" : prefersDark
    setDarkMode(useDark)
    document.documentElement.classList.toggle("dark", useDark)
  }, [])

  const toggleTheme = () => {
    setDarkMode((prev) => {
      const next = !prev
      document.documentElement.classList.toggle("dark", next)
      localStorage.setItem("twiggy_theme", next ? "dark" : "light")
      return next
    })
  }

  const fetchCart = useCallback(async (authToken: string) => {
    try {
      const response = await fetch(`${API_URL}/api/cart`, {
        headers: { Authorization: `Bearer ${authToken}` },
      })
      if (response.ok) {
        const data: Cart = await response.json()
        setCart(data)
      }
    } catch (error) {
      console.error("Failed to fetch cart:", error)
    }
  }, [])

  const fetchOrders = useCallback(async (authToken: string) => {
    try {
      const response = await fetch(`${API_URL}/api/cart/orders`, {
        headers: { Authorization: `Bearer ${authToken}` },
      })
      if (response.ok) {
        const data: Order[] = await response.json()
        setOrders(data)
      }
    } catch (error) {
      console.error("Failed to fetch orders:", error)
    }
  }, [])

  // Load saved session on mount
  useEffect(() => {
    const savedToken = localStorage.getItem("twiggy_token")
    const savedUser = localStorage.getItem("twiggy_user")
    if (savedToken && savedUser) {
      try {
        setToken(savedToken)
        setUser(JSON.parse(savedUser))
      } catch {
        localStorage.removeItem("twiggy_token")
        localStorage.removeItem("twiggy_user")
        setShowLogin(true)
      }
    } else {
      setShowLogin(true)
    }
  }, [])

  useEffect(() => {
    if (token) {
      fetchCart(token)
      fetchOrders(token)
    }
  }, [token, fetchCart, fetchOrders])

  useEffect(() => {
    setNeedsSecondConfirm(Boolean(previewData && previewData.total_amount > 2000))
  }, [previewData])

  const completeAuth = async (accessToken: string) => {
    const userResponse = await fetch(`${API_URL}/api/auth/me`, {
      headers: { Authorization: `Bearer ${accessToken}` },
    })
    if (!userResponse.ok) throw new Error("Failed to load user profile")
    const userData: User = await userResponse.json()
    setToken(accessToken)
    setUser(userData)
    localStorage.setItem("twiggy_token", accessToken)
    localStorage.setItem("twiggy_user", JSON.stringify(userData))
    setShowLogin(false)
    setAuthError(null)
  }

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setAuthError(null)
    if (authMode === "signup" && loginPassword.length < 8) {
      setAuthError("Password must be at least 8 characters long.")
      return
    }
    setIsLoading(true)
    try {
      if (authMode === "signup") {
        const signupResp = await fetch(`${API_URL}/api/auth/signup`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: loginEmail,
            password: loginPassword,
            name: loginEmail.split("@")[0] || "User",
            address: signupAddress || `${signupCity} City Center`,
            city: signupCity,
            diet: signupDiet,
            allergens: signupAllergens
              .split(",")
              .map((a) => a.trim().toLowerCase())
              .filter(Boolean),
            budget: Number(signupBudget) || 500,
          }),
        })
        if (!signupResp.ok) {
          const err = await signupResp.json().catch(() => ({ detail: "Signup failed" }))
          setAuthError(err.detail || "Signup failed")
          return
        }
      }

      const response = await fetch(`${API_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      })
      if (response.ok) {
        const data = await response.json()
        await completeAuth(data.access_token)
      } else {
        const err = await response.json().catch(() => ({ detail: "Invalid email or password" }))
        setAuthError(err.detail || "Invalid email or password")
      }
    } catch {
      setAuthError("Could not reach the Commerce API server at " + API_URL)
    } finally {
      setIsLoading(false)
    }
  }

  const handleTestUser = async () => {
    setAuthError(null)
    setIsLoading(true)
    try {
      const response = await fetch(`${API_URL}/api/auth/eval/token`, {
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
        await completeAuth(data.token)
      } else {
        const err = await response.json().catch(() => ({ detail: "Failed to create test user" }))
        setAuthError(err.detail || "Failed to create test user")
      }
    } catch {
      setAuthError("Could not reach the Commerce API server at " + API_URL)
    } finally {
      setIsLoading(false)
    }
  }

  const handleLogout = () => {
    setUser(null)
    setToken(null)
    setCart(null)
    setOrders([])
    setPreviewData(null)
    localStorage.removeItem("twiggy_token")
    localStorage.removeItem("twiggy_user")
    setShowLogin(true)
  }

  const handleOrderUpdate = (order: Order) => {
    setOrders((prev) => [order, ...prev.filter((o) => o.id !== order.id)])
  }

  const handleLiveOrderStatus = useCallback((orderId: number, status: Order["status"]) => {
    setOrders((prev) => prev.map((o) => (o.id === orderId ? { ...o, status } : o)))
  }, [])

  const activeOrder = orders.find((o) => o.status !== "DELIVERED" && o.status !== "CANCELLED") || null
  const cartItemCount = cart?.items.reduce((sum, i) => sum + i.quantity, 0) || 0

  const handlePreviewOrder = async () => {
    if (!token) return
    setIsPreviewing(true)
    try {
      const response = await fetch(`${API_URL}/api/cart/preview`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const raw = await response.json()
        setPreviewData({
          confirmation_id: raw.confirmation_id,
          expires_at: raw.expires_at,
          total_amount: raw.order.total_amount,
          eta_minutes: raw.order.eta_minutes,
          restaurant: raw.order.restaurant,
          items: (raw.order.items || []).map(
            (i: { dish_id: string; quantity: number; price: number; dish?: { name?: string } }) => ({
              dish_id: i.dish_id,
              quantity: i.quantity,
              price: i.price,
              name: i.dish?.name || i.dish_id,
            })
          ),
        })
      } else {
        const err = await response.json().catch(() => ({ detail: "Failed to preview order" }))
        alert(err.detail || "Failed to preview order")
      }
    } catch (error) {
      console.error("Failed to preview order:", error)
    } finally {
      setIsPreviewing(false)
    }
  }

  const handleConfirmOrder = async () => {
    if (!token || !previewData) return
    if (needsSecondConfirm) {
      setNeedsSecondConfirm(false)
      return
    }
    setIsPreviewing(true)
    try {
      const response = await fetch(`${API_URL}/api/cart/place`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ confirmation_id: previewData.confirmation_id }),
      })
      if (response.ok) {
        const order: Order = await response.json()
        handleOrderUpdate(order)
        setPreviewData(null)
        await fetchCart(token)
      } else {
        const err = await response.json().catch(() => ({ detail: "Failed to place order" }))
        alert(err.detail || "Failed to place order")
      }
    } catch (error) {
      console.error("Failed to place order:", error)
    } finally {
      setIsPreviewing(false)
    }
  }

  const handleCancelOrderFromSidebar = async (orderId: number) => {
    if (!token) return
    try {
      const response = await fetch(`${API_URL}/api/cart/orders/${orderId}/cancel`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      })
      if (response.ok) {
        const updated: Order = await response.json()
        handleOrderUpdate(updated)
      }
    } catch (error) {
      console.error("Failed to cancel order:", error)
    }
  }

  /* ============================ AUTH SCREEN ============================ */
  if (showLogin || !user || !token) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 lg:p-8">
        <button
          onClick={toggleTheme}
          className="fixed top-5 right-5 z-20 p-2.5 rounded-full bg-white/80 dark:bg-slate-900/80 backdrop-blur border border-slate-200/80 dark:border-slate-700/80 text-slate-600 dark:text-slate-300 shadow-soft hover:scale-105 transition"
          title="Toggle theme"
        >
          {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
        </button>

        <div className="w-full max-w-5xl grid lg:grid-cols-12 rounded-3xl overflow-hidden bg-white dark:bg-[#15171c] shadow-card border border-slate-200/70 dark:border-slate-800">
          {/* Left Hero Showcase */}
          <div className="hidden lg:flex lg:col-span-6 relative flex-col justify-between p-10 bg-gradient-to-br from-[#f96316] via-[#ea580c] to-[#b8320f] text-white overflow-hidden">
            <div className="absolute -top-24 -right-24 w-72 h-72 rounded-full bg-amber-300/25 blur-3xl" />
            <div className="absolute -bottom-28 -left-20 w-80 h-80 rounded-full bg-rose-500/25 blur-3xl" />

            <div className="relative z-10 flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-white/20 backdrop-blur-md flex items-center justify-center ring-1 ring-white/30">
                <UtensilsCrossed className="w-5 h-5 text-white" />
              </div>
              <div>
                <span className="text-lg font-bold tracking-tight block leading-none">Twiggy Genie</span>
                <span className="text-[11px] text-orange-100/90 font-medium">AI Food Ordering over MCP</span>
              </div>
            </div>

            <div className="relative z-10 space-y-6 my-8">
              <h1 className="text-4xl font-bold tracking-tight leading-[1.12]">
                Craving something?
                <br />
                <span className="text-amber-100">Just say it out loud.</span>
              </h1>
              <p className="text-orange-50/90 text-sm leading-relaxed max-w-sm">
                Order from 120 restaurants across 6 cities in English or Hinglish — with hard allergen
                guardrails, diet enforcement, and live SSE delivery tracking.
              </p>

              {/* Floating Preview Cards */}
              <div className="space-y-3 pt-2 animate-float">
                <div className="max-w-xs ml-auto rounded-2xl rounded-br-sm bg-white/15 backdrop-blur-md px-4 py-2.5 text-xs font-medium ring-1 ring-white/25">
                  &ldquo;Kuch teekha 300 ke andar jaldi, no peanuts!&rdquo;
                </div>
                <div className="max-w-xs rounded-2xl rounded-bl-sm bg-white text-slate-900 px-4 py-3 shadow-lg">
                  <div className="flex items-center gap-2 text-[11px] font-semibold text-primary-600 mb-1">
                    <Sparkles className="w-3.5 h-3.5" />
                    Genie found 14 safe matches
                  </div>
                  <p className="text-xs text-slate-600">Chaat Hub 1 • ⭐ 4.7 • ~22 min • 100% Peanut-free</p>
                </div>
              </div>
            </div>

            <div className="relative z-10 flex flex-wrap gap-2">
              {[
                { icon: ShieldAlert, label: "Allergen Shield" },
                { icon: Mic, label: "Voice (en-IN)" },
                { icon: Radio, label: "Live SSE Tracking" },
                { icon: Cpu, label: "8 MCP Tools" },
              ].map(({ icon: Icon, label }) => (
                <span
                  key={label}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white/15 backdrop-blur-sm text-[11px] font-medium ring-1 ring-white/20"
                >
                  <Icon className="w-3.5 h-3.5" />
                  {label}
                </span>
              ))}
            </div>
          </div>

          {/* Right Form Card */}
          <div className="lg:col-span-6 p-7 sm:p-10 flex flex-col justify-center">
            <div className="lg:hidden flex items-center gap-2.5 mb-6">
              <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-primary-500 to-orange-600 flex items-center justify-center shadow-glow">
                <UtensilsCrossed className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight">Twiggy Genie</h1>
                <p className="text-xs text-slate-500 dark:text-slate-400">Order food with AI over MCP</p>
              </div>
            </div>

            <div className="mb-6">
              <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                {authMode === "login" ? "Welcome back" : "Create your account"}
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                {authMode === "login"
                  ? "Sign in to chat with Genie and track live orders."
                  : "Set up a fresh profile in seconds."}
              </p>
            </div>

            {/* Segmented tabs */}
            <div className="grid grid-cols-2 p-1 rounded-xl bg-slate-100 dark:bg-slate-800/80 mb-5">
              {(["login", "signup"] as const).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => {
                    setAuthMode(mode)
                    setAuthError(null)
                  }}
                  className={cn(
                    "py-2 text-xs font-semibold rounded-lg transition-all",
                    authMode === mode
                      ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-soft"
                      : "text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
                  )}
                >
                  {mode === "login" ? "Sign In" : "Sign Up"}
                </button>
              ))}
            </div>

            {authError && (
              <div className="mb-4 p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 text-xs font-medium text-red-700 dark:text-red-300">
                {authError}
              </div>
            )}

            <form onSubmit={handleAuthSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Email address
                </label>
                <input
                  type="email"
                  value={loginEmail}
                  onChange={(e) => setLoginEmail(e.target.value)}
                  required
                  placeholder="you@example.com"
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary-500/40 focus:border-primary-500 transition"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Password
                </label>
                <input
                  type="password"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  required
                  minLength={8}
                  placeholder="At least 8 characters"
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary-500/40 focus:border-primary-500 transition"
                />
              </div>
              {authMode === "signup" && (
                <div className="space-y-3 pt-1">
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                        City
                      </label>
                      <select
                        value={signupCity}
                        onChange={(e) => setSignupCity(e.target.value)}
                        className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500/40"
                      >
                        {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                        Diet
                      </label>
                      <select
                        value={signupDiet}
                        onChange={(e) => setSignupDiet(e.target.value as typeof signupDiet)}
                        className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500/40"
                      >
                        <option value="veg">Vegetarian</option>
                        <option value="jain">Jain</option>
                        <option value="eggetarian">Eggetarian</option>
                        <option value="nonveg">Non-Vegetarian</option>
                      </select>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                        Allergens (comma-sep)
                      </label>
                      <input
                        type="text"
                        value={signupAllergens}
                        onChange={(e) => setSignupAllergens(e.target.value)}
                        placeholder="peanut, dairy"
                        className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary-500/40"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                        Default Budget (₹)
                      </label>
                      <input
                        type="number"
                        min={100}
                        value={signupBudget}
                        onChange={(e) => setSignupBudget(Number(e.target.value))}
                        className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary-500/40"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Delivery Address
                    </label>
                    <input
                      type="text"
                      value={signupAddress}
                      onChange={(e) => setSignupAddress(e.target.value)}
                      placeholder="Indiranagar, Bengaluru"
                      className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary-500/40"
                    />
                  </div>
                </div>
              )}
              <button
                type="submit"
                disabled={isLoading}
                className="w-full py-3 bg-gradient-to-r from-primary-500 to-orange-600 text-white rounded-xl text-sm font-semibold shadow-glow hover:brightness-105 active:scale-[0.99] disabled:opacity-50 transition flex items-center justify-center gap-2"
              >
                {isLoading ? "Please wait..." : authMode === "login" ? "Sign In" : "Create Account"}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            <div className="my-6 flex items-center gap-3 text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              <div className="flex-1 h-px bg-slate-200 dark:bg-slate-800" />
              <span>or quick demo</span>
              <div className="flex-1 h-px bg-slate-200 dark:bg-slate-800" />
            </div>

            <button
              onClick={handleTestUser}
              disabled={isLoading}
              className="w-full py-3 px-4 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/80 dark:bg-slate-800/60 hover:bg-primary-50 dark:hover:bg-primary-950/30 hover:border-primary-300 dark:hover:border-primary-800 transition text-left flex items-center justify-between gap-3 group disabled:opacity-50"
            >
              <div>
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-100 group-hover:text-primary-600 dark:group-hover:text-primary-400">
                  Continue as Demo User
                </p>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Veg • No Peanuts • Bengaluru • ₹500 budget
                </p>
              </div>
              <Sparkles className="w-4 h-4 text-primary-500 flex-shrink-0" />
            </button>
          </div>
        </div>
      </div>
    )
  }

  /* ============================ MAIN APP SHELL ============================ */
  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 w-[300px] bg-white/90 dark:bg-[#14161b]/95 backdrop-blur-xl border-r border-slate-200/80 dark:border-slate-800/90 transform transition-transform duration-300 ease-out lg:translate-x-0 flex flex-col",
          isSidebarOpen ? "translate-x-0 shadow-2xl" : "-translate-x-full"
        )}
      >
        {/* Brand */}
        <div className="px-5 py-4 border-b border-slate-200/70 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-primary-500 to-orange-600 flex items-center justify-center shadow-glow flex-shrink-0">
              <UtensilsCrossed className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="font-bold text-slate-900 dark:text-white leading-none tracking-tight">
                Twiggy Genie
              </h2>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                MCP Connected
              </p>
            </div>
          </div>
          <button
            onClick={() => setIsSidebarOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* User Profile Summary */}
        <div className="p-4 border-b border-slate-200/70 dark:border-slate-800 space-y-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-amber-100 to-orange-200 dark:from-primary-900/50 dark:to-orange-900/40 text-primary-700 dark:text-primary-300 flex items-center justify-center font-bold text-sm flex-shrink-0">
              {(user.name || user.email || "U")[0].toUpperCase()}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">{user.name}</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">{user.email}</p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/60 dark:border-slate-700/60">
              <div className="flex items-center gap-1 text-[10px] font-medium text-slate-400 uppercase tracking-wide">
                <MapPin className="w-3 h-3" /> City
              </div>
              <p className="text-xs font-semibold text-slate-800 dark:text-slate-100 mt-0.5 truncate">
                {user.city || "Bengaluru"}
              </p>
            </div>
            <div className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/60 dark:border-slate-700/60">
              <div className="flex items-center gap-1 text-[10px] font-medium text-slate-400 uppercase tracking-wide">
                <Leaf className="w-3 h-3 text-emerald-500" /> Diet
              </div>
              <p className="text-xs font-semibold text-slate-800 dark:text-slate-100 mt-0.5 capitalize">
                {user.diet}
              </p>
            </div>
            <div className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/60 dark:border-slate-700/60">
              <div className="flex items-center gap-1 text-[10px] font-medium text-slate-400 uppercase tracking-wide">
                <Wallet className="w-3 h-3" /> Budget
              </div>
              <p className="text-xs font-semibold text-slate-800 dark:text-slate-100 mt-0.5">
                {formatCurrency(user.budget)}
              </p>
            </div>
            <div className="px-3 py-2 rounded-xl bg-amber-50/80 dark:bg-amber-950/30 border border-amber-200/70 dark:border-amber-900/60">
              <div className="flex items-center gap-1 text-[10px] font-medium text-amber-600 dark:text-amber-400 uppercase tracking-wide">
                <ShieldAlert className="w-3 h-3" /> Avoid
              </div>
              <p className="text-xs font-semibold text-amber-900 dark:text-amber-200 mt-0.5 truncate capitalize">
                {user.allergens.length > 0 ? user.allergens.join(", ") : "None"}
              </p>
            </div>
          </div>
        </div>

        {/* Orders + Live SSE Tracker */}
        <div className="flex-1 overflow-y-auto p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Orders
            </h3>
            <button
              onClick={() => fetchOrders(token)}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              title="Refresh orders"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>

          {activeOrder && (
            <LiveOrderTracker order={activeOrder} token={token} onStatusChange={handleLiveOrderStatus} />
          )}

          {orders.length === 0 ? (
            <div className="text-center py-8 px-4 rounded-2xl border border-dashed border-slate-200 dark:border-slate-700/80">
              <ShoppingBag className="w-7 h-7 mx-auto text-slate-300 dark:text-slate-600 mb-2" />
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400">No orders yet</p>
              <p className="text-[11px] text-slate-400 mt-0.5">Your live tracking will appear here</p>
            </div>
          ) : (
            <div className="space-y-2">
              {orders.slice(0, 8).map((order) => (
                <div
                  key={order.id}
                  className="p-3 rounded-xl bg-slate-50/90 dark:bg-slate-800/50 border border-slate-200/70 dark:border-slate-700/60 hover:border-primary-300 dark:hover:border-primary-800/70 transition"
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="font-semibold text-xs text-slate-900 dark:text-white">
                      Order #{order.id}
                    </span>
                    <span
                      className={cn(
                        "text-[10px] px-2 py-0.5 rounded-full font-semibold whitespace-nowrap",
                        getStatusColor(order.status)
                      )}
                    >
                      {getStatusIcon(order.status)} {order.status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                    <span>
                      {formatCurrency(order.total_amount)} • {formatTime(order.eta_minutes)}
                    </span>
                    {order.status !== "DELIVERED" && order.status !== "CANCELLED" && (
                      <button
                        onClick={() => handleCancelOrderFromSidebar(order.id)}
                        className="text-red-500 hover:text-red-600 font-semibold hover:underline"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-200/70 dark:border-slate-800">
          <button
            onClick={handleLogout}
            className="w-full py-2.5 px-4 rounded-xl text-xs font-semibold text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-slate-800/70 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition flex items-center justify-center gap-2"
          >
            <LogOut className="w-4 h-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Mobile Sidebar Overlay */}
      {isSidebarOpen && (
        <div
          className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs z-30 lg:hidden"
          onClick={() => setIsSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <div className="flex-1 lg:ml-[300px] min-h-screen flex flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 px-4 lg:px-6 h-16 bg-[#faf7f4]/80 dark:bg-[#0e0f12]/80 backdrop-blur-xl border-b border-slate-200/60 dark:border-slate-800/80 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsSidebarOpen(true)}
              className="lg:hidden p-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-200"
              title="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h1 className="text-base sm:text-lg font-bold tracking-tight text-slate-900 dark:text-white leading-none">
                Order Assistant
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 hidden sm:block">
                Natural language • Hinglish • Voice • Guardrails enforced
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Mobile Chat/Cart switcher */}
            <div className="flex lg:hidden p-1 rounded-xl bg-slate-200/70 dark:bg-slate-800">
              <button
                onClick={() => setMobileTab("chat")}
                className={cn(
                  "px-3 py-1 rounded-lg text-xs font-semibold transition",
                  mobileTab === "chat"
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-soft"
                    : "text-slate-500"
                )}
              >
                Chat
              </button>
              <button
                onClick={() => setMobileTab("cart")}
                className={cn(
                  "px-3 py-1 rounded-lg text-xs font-semibold transition flex items-center gap-1",
                  mobileTab === "cart"
                    ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-soft"
                    : "text-slate-500"
                )}
              >
                Cart
                {cartItemCount > 0 && (
                  <span className="px-1.5 py-0.2 rounded-full bg-primary-500 text-white text-[10px]">
                    {cartItemCount}
                  </span>
                )}
              </button>
            </div>

            <span className="hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200/80 dark:border-emerald-900 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
              Allergen Shield Active
            </span>

            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:border-primary-300 dark:hover:border-primary-700 transition"
              title="Toggle light/dark mode"
            >
              {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        {/* Workspace */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">
          <div className="grid lg:grid-cols-12 gap-5 h-[calc(100vh-112px)] min-h-[540px]">
            <div className={cn("lg:col-span-8 xl:col-span-9 h-full min-h-0", mobileTab !== "chat" && "hidden lg:block")}>
              <Chat
                user={user}
                token={token}
                cart={cart}
                orders={orders}
                previewData={previewData}
                onCartUpdate={(updated) => setCart(updated)}
                onOrderUpdate={handleOrderUpdate}
                onPreviewUpdate={setPreviewData}
              />
            </div>

            <div className={cn("lg:col-span-4 xl:col-span-3 h-full min-h-0", mobileTab !== "cart" && "hidden lg:block")}>
              <CartPanel
                cart={cart}
                previewData={previewData}
                isPreviewing={isPreviewing}
                needsSecondConfirm={needsSecondConfirm}
                onUpdateQuantity={async (dishId, quantity) => {
                  try {
                    const response = await fetch(`${API_URL}/api/cart/items/${dishId}`, {
                      method: "PUT",
                      headers: {
                        "Content-Type": "application/json",
                        Authorization: `Bearer ${token}`,
                      },
                      body: JSON.stringify({ quantity }),
                    })
                    if (response.ok) {
                      const data: Cart = await response.json()
                      setCart(data)
                      setPreviewData(null)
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
                      const data: Cart = await response.json()
                      setCart(data)
                      setPreviewData(null)
                    }
                  } catch (error) {
                    console.error("Failed to remove item:", error)
                  }
                }}
                onPreviewOrder={handlePreviewOrder}
                onConfirmOrder={handleConfirmOrder}
                onCancelPreview={() => setPreviewData(null)}
                onClearCart={async () => {
                  try {
                    const response = await fetch(`${API_URL}/api/cart`, {
                      method: "DELETE",
                      headers: { Authorization: `Bearer ${token}` },
                    })
                    if (response.ok) {
                      const data: Cart = await response.json()
                      setCart(data)
                      setPreviewData(null)
                    }
                  } catch (error) {
                    console.error("Failed to clear cart:", error)
                  }
                }}
              />
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}
