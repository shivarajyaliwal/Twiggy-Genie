"use client"

import { useState, useRef, useEffect, useCallback } from "react"
import {
  Send,
  Mic,
  MicOff,
  Sparkles,
  Terminal,
  Flame,
  Languages,
  BookOpen,
  ShoppingCart,
} from "lucide-react"
import { cn, formatCurrency, formatTime, getStatusIcon } from "@/lib/utils"
import { ToolCallDisplay } from "./ToolCallDisplay"
import { Message, ToolCall, Cart, Order, OrderPreviewData, Restaurant, Dish, User } from "@/types"
import { executeMCPTool, updateCartItemQuantity, toolDefinitions, MCPToolName } from "@/lib/mcp-client"

interface ChatProps {
  user: User
  token: string
  cart: Cart | null
  orders: Order[]
  previewData: OrderPreviewData | null
  onCartUpdate: (cart: Cart) => void
  onOrderUpdate: (order: Order) => void
  onPreviewUpdate: (preview: OrderPreviewData | null) => void
}

const SUGGESTION_CARDS = [
  {
    title: "Quick spicy meal",
    subtitle: "Under ₹300, arriving in 30 min",
    prompt: "Find spicy veg food under ₹300 in 30 min",
    icon: Flame,
    tint: "bg-orange-50 text-orange-600 dark:bg-orange-950/50 dark:text-orange-400",
  },
  {
    title: "Try Hinglish",
    subtitle: "“Kuch teekha 300 ke andar jaldi”",
    prompt: "Kuch teekha 300 ke andar jaldi",
    icon: Languages,
    tint: "bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400",
  },
  {
    title: "Explore menu R001",
    subtitle: "Filtered for your diet & allergens",
    prompt: "Show menu for R001",
    icon: BookOpen,
    tint: "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400",
  },
  {
    title: "Quick add dish",
    subtitle: "Add Mysore Masala Dosa [D0001]",
    prompt: "Add D0001 to my cart",
    icon: ShoppingCart,
    tint: "bg-rose-50 text-rose-600 dark:bg-rose-950/50 dark:text-rose-400",
  },
]

function formatRestaurants(restaurants: Restaurant[]): string {
  if (!restaurants || restaurants.length === 0) {
    return "No open restaurants matched your filters and safety constraints."
  }
  const top = restaurants.slice(0, 6)
  const lines = top.map((r, i) => {
    const price = "₹".repeat(Math.max(1, Math.min(4, r.price_band || 1)))
    const eta = r.eta_minutes != null ? ` • ~${r.eta_minutes} min` : ""
    return `${i + 1}. ${r.name} [${r.id}] — ${r.cuisine} • ⭐ ${r.rating} • ${price}${eta}`
  })
  const more = restaurants.length > 6 ? `\n\n...and ${restaurants.length - 6} more matching restaurants.` : ""
  return lines.join("\n") + more + '\n\nSay "Show menu for R001" (swap in any ID above) to see safe dishes.'
}

function formatMenu(data: { restaurant: Restaurant; dishes: Dish[] }): string {
  const { restaurant, dishes } = data
  if (!dishes || dishes.length === 0) {
    return `${restaurant.name} [${restaurant.id}] currently has no dishes matching your diet/allergen profile.`
  }
  const top = dishes.slice(0, 10)
  const lines = top.map((d) => {
    const badge = d.jain_friendly ? "🙏 Jain" : d.veg_type === "veg" ? "🌱 Veg" : d.veg_type === "egg" ? "🥚 Egg" : "🍗 Non-veg"
    const spice = "🌶️".repeat(Math.max(1, Math.min(5, d.spice_level || 1)))
    return `• ${d.name} [${d.id}] — ${formatCurrency(d.price)} • ${badge} • ${spice} • ${d.prep_minutes} min`
  })
  const more = dishes.length > 10 ? `\n\n...and ${dishes.length - 10} more safe dishes.` : ""
  return `Safe menu for ${restaurant.name} [${restaurant.id}]${restaurant.is_open ? "" : " (CLOSED)"}:\n\n${lines.join("\n")}${more}\n\nSay "Add ${top[0].id} to cart" to add a dish.`
}

function formatCartSummary(cart: Cart): string {
  if (!cart.items || cart.items.length === 0) {
    return "Your cart is currently empty."
  }
  const total = cart.total ?? cart.items.reduce((sum, item) => sum + item.quantity * item.dish.price, 0)
  const lines = cart.items.map(
    (item) => `• ${item.dish.name} [${item.dish_id}] ×${item.quantity} — ${formatCurrency(item.quantity * item.dish.price)}`
  )
  return `Your cart:\n${lines.join("\n")}\n\nTotal: ${formatCurrency(total)}\nSay "Preview order" or "bill dikhao" when you're ready.`
}

function formatPreviewSummary(preview: OrderPreviewData): string {
  const lines = preview.items.map(
    (item) => `• ${item.name} ×${item.quantity} — ${formatCurrency(item.quantity * item.price)}`
  )
  const warning =
    preview.total_amount > 2000
      ? '\n\n⚠️ This order exceeds ₹2,000. Please confirm twice (reply "yes confirm" or click the button in your bag).'
      : '\n\nReply "yes" / "haan order kar do" or click Confirm & Place Order in your bag.'
  return `Order Preview (${preview.restaurant?.name || "Restaurant"}):\n${lines.join("\n")}\n\nTotal: ${formatCurrency(preview.total_amount)} • ETA: ${formatTime(preview.eta_minutes)}\nConfirmation ID: ${preview.confirmation_id}${warning}`
}

function formatOrderSummary(order: Order, verb: string): string {
  return `${getStatusIcon(order.status)} Order #${order.id} ${verb}!\nStatus: ${order.status.replace(/_/g, " ")}\nTotal: ${formatCurrency(order.total_amount)} • ETA: ${formatTime(order.eta_minutes)}`
}

export function Chat({
  user,
  token,
  cart,
  orders,
  previewData,
  onCartUpdate,
  onOrderUpdate,
  onPreviewUpdate,
}: ChatProps) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [isStreaming, setIsStreaming] = useState(false)
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([])
  const [showToolCalls, setShowToolCalls] = useState(false)
  const [highValueConfirmed, setHighValueConfirmed] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [voiceSupported, setVoiceSupported] = useState(false)
  const recognitionRef = useRef<{ start: () => void; stop: () => void } | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const win = window as unknown as {
      SpeechRecognition?: new () => {
        lang: string
        interimResults: boolean
        maxAlternatives: number
        onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
        onerror: (() => void) | null
        onend: (() => void) | null
        start: () => void
        stop: () => void
      }
      webkitSpeechRecognition?: new () => {
        lang: string
        interimResults: boolean
        maxAlternatives: number
        onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
        onerror: (() => void) | null
        onend: (() => void) | null
        start: () => void
        stop: () => void
      }
    }
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition
    if (!SpeechRec) return
    setVoiceSupported(true)
    const rec = new SpeechRec()
    rec.lang = "en-IN"
    rec.interimResults = false
    rec.maxAlternatives = 1
    rec.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim()
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript))
      }
    }
    rec.onerror = () => setIsListening(false)
    rec.onend = () => setIsListening(false)
    recognitionRef.current = rec
    return () => {
      try {
        rec.stop()
      } catch {
        // Ignore cleanup errors
      }
    }
  }, [])

  const toggleVoice = () => {
    const rec = recognitionRef.current
    if (!rec) return
    if (isListening) {
      rec.stop()
      setIsListening(false)
    } else {
      try {
        rec.start()
        setIsListening(true)
      } catch {
        setIsListening(false)
      }
    }
  }

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [])

  useEffect(() => {
    scrollToBottom()
  }, [messages, scrollToBottom])

  useEffect(() => {
    setHighValueConfirmed(false)
  }, [previewData?.confirmation_id])

  const addMessage = useCallback((message: Message) => {
    setMessages((prev) => [...prev, message])
  }, [])

  const updateMessageById = useCallback((id: string, content: string, msgToolCalls?: ToolCall[]) => {
    setMessages((prev) =>
      prev.map((m) => (m.id === id ? { ...m, content, ...(msgToolCalls ? { tool_calls: msgToolCalls } : {}) } : m))
    )
  }, [])

  const executeTool = async (name: MCPToolName, args: Record<string, unknown>) => {
    const toolCallId = `call_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`
    const newToolCall: ToolCall = { id: toolCallId, name, arguments: args }

    setToolCalls((prev) => [...prev, newToolCall])

    const result = await executeMCPTool(name, args, token)
    const updatedToolCall: ToolCall = {
      ...newToolCall,
      result: result.success ? JSON.stringify(result.data).slice(0, 500) : `Error: ${result.error}`,
    }
    setToolCalls((prev) => prev.map((tc) => (tc.id === toolCallId ? updatedToolCall : tc)))
    return { result, toolCall: updatedToolCall }
  }

  const sendMessage = async (content: string) => {
    const trimmed = content.trim()
    if (!trimmed || isLoading) return

    addMessage({ id: `msg_u_${Date.now()}`, role: "user", content: trimmed })
    setInput("")
    setIsLoading(true)
    setToolCalls([])

    const assistantMsgId = `msg_a_${Date.now() + 1}`
    let addedAssistantBubble = false

    const ensureAssistantBubble = (text: string) => {
      if (!addedAssistantBubble) {
        addedAssistantBubble = true
        addMessage({ id: assistantMsgId, role: "assistant", content: text })
      } else {
        updateMessageById(assistantMsgId, text)
      }
    }

    try {
      const confirmedTwice =
        highValueConfirmed ||
        (previewData != null && previewData.total_amount > 2000 && /yes\s+confirm|confirm\s+again|confirm\s+order/i.test(trimmed))

      const lastOrderId = orders[0]?.id ?? null

      const response = await fetch(`/api/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          messages: [
            ...messages.map((m) => ({ role: m.role, content: m.content })),
            { role: "user", content: trimmed },
          ],
          tools: toolDefinitions,
          user,
          cart,
          pending_confirmation_id: previewData?.confirmation_id ?? null,
          pending_total: previewData?.total_amount ?? null,
          high_value_confirmed: confirmedTwice,
          last_order_id: lastOrderId,
        }),
      })

      if (!response.ok) throw new Error(`Chat API error: ${response.status}`)

      const reader = response.body?.getReader()
      const decoder = new TextDecoder()
      let fullContent = ""
      let pendingToolCalls: Array<{ name: string; arguments: Record<string, unknown> }> = []
      let pendingUiActions: Array<Record<string, unknown>> = []
      let buffer = ""

      if (reader) {
        setIsStreaming(true)
        while (true) {
          const { done, value } = await reader.read()
          if (done) break

          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split("\n")
          buffer = lines.pop() ?? ""

          for (const line of lines) {
            if (!line.startsWith("data: ")) continue
            const data = line.slice(6).trim()
            if (data === "[DONE]") continue

            try {
              const parsed = JSON.parse(data)
              if (parsed.content) {
                fullContent += parsed.content
                ensureAssistantBubble(fullContent)
              }
              if (parsed.tool_calls) {
                pendingToolCalls = parsed.tool_calls
              }
              if (parsed.ui_actions) {
                pendingUiActions = parsed.ui_actions
              }
            } catch {
              // Ignore malformed SSE chunks
            }
          }
        }
        setIsStreaming(false)
      }

      if (pendingToolCalls.length === 0 && previewData && previewData.total_amount > 2000 && /^yes$/i.test(trimmed)) {
        setHighValueConfirmed(true)
      }

      if (pendingToolCalls.length > 0 || pendingUiActions.length > 0) {
        const resultSections: string[] = []
        const recordedToolCalls: ToolCall[] = []
        let lastMenuDishes: Dish[] = []

        for (const call of pendingToolCalls) {
          const { result, toolCall } = await executeTool(call.name as MCPToolName, call.arguments)
          recordedToolCalls.push(toolCall)

          if (!result.success) {
            resultSections.push(`⚠️ ${call.name} failed: ${result.error || "Unknown error"}`)
            continue
          }

          if (call.name === "search_restaurants" && Array.isArray(result.data)) {
            resultSections.push(formatRestaurants(result.data as Restaurant[]))
          } else if (call.name === "get_menu" && result.data) {
            const menuData = result.data as { restaurant: Restaurant; dishes: Dish[] }
            lastMenuDishes = menuData.dishes || []
            resultSections.push(formatMenu(menuData))
          } else if (call.name === "add_to_cart" && result.data) {
            const updatedCart = result.data as Cart
            onCartUpdate(updatedCart)
            onPreviewUpdate(null)
            resultSections.push(formatCartSummary(updatedCart))
          } else if (call.name === "view_cart" && result.data) {
            const currentCart = result.data as Cart
            onCartUpdate(currentCart)
            resultSections.push(formatCartSummary(currentCart))
          } else if (call.name === "preview_order" && result.data) {
            const raw = result.data as {
              confirmation_id: string
              expires_at?: string
              order: Order
            }
            const normalized: OrderPreviewData = {
              confirmation_id: raw.confirmation_id,
              total_amount: raw.order.total_amount,
              eta_minutes: raw.order.eta_minutes,
              restaurant: raw.order.restaurant,
              expires_at: raw.expires_at,
              items: (raw.order.items || []).map((i) => ({
                dish_id: i.dish_id,
                quantity: i.quantity,
                price: i.price,
                name: i.dish?.name || i.dish_id,
              })),
            }
            onPreviewUpdate(normalized)
            resultSections.push(formatPreviewSummary(normalized))
          } else if (call.name === "place_order" && result.data) {
            const placedOrder = result.data as Order
            onOrderUpdate(placedOrder)
            onPreviewUpdate(null)
            setHighValueConfirmed(false)
            if (cart) onCartUpdate({ ...cart, items: [], total: 0 })
            resultSections.push(formatOrderSummary(placedOrder, "placed"))
          } else if (call.name === "track_order" && result.data) {
            const trackedOrder = result.data as Order
            onOrderUpdate(trackedOrder)
            resultSections.push(formatOrderSummary(trackedOrder, "status update"))
          } else if (call.name === "cancel_order" && result.data) {
            const cancelledOrder = result.data as Order
            onOrderUpdate(cancelledOrder)
            resultSections.push(formatOrderSummary(cancelledOrder, "cancelled"))
          }
        }

        // Execute multi-turn UI actions (quantity decrease or dish swap)
        for (const action of pendingUiActions) {
          if (action.type === "set_quantity") {
            const res = await updateCartItemQuantity(String(action.dish_id), Number(action.quantity), token)
            if (res.success && res.data) {
              const updatedCart = res.data as Cart
              onCartUpdate(updatedCart)
              onPreviewUpdate(null)
              resultSections.push(formatCartSummary(updatedCart))
            }
          } else if (action.type === "swap_item" && lastMenuDishes.length > 0) {
            const oldId = String(action.old_dish_id)
            const oldQty = Number(action.old_quantity || 1)
            const oldSpice = Number(action.old_spice ?? 3)
            const pref = String(action.preference || "different")
            const candidates = lastMenuDishes.filter((d) => d.id !== oldId)
            const picked =
              pref === "less_spicy"
                ? candidates.filter((d) => d.spice_level < oldSpice).sort((a, b) => a.spice_level - b.spice_level)[0] ||
                  candidates.sort((a, b) => a.spice_level - b.spice_level)[0]
                : pref === "more_spicy"
                ? candidates.filter((d) => d.spice_level > oldSpice).sort((a, b) => b.spice_level - a.spice_level)[0] ||
                  candidates.sort((a, b) => b.spice_level - a.spice_level)[0]
                : candidates[0]

            if (picked) {
              await updateCartItemQuantity(oldId, 0, token)
              const { result: addRes, toolCall } = await executeTool("add_to_cart", {
                dish_id: picked.id,
                quantity: oldQty,
              })
              recordedToolCalls.push(toolCall)
              if (addRes.success && addRes.data) {
                const updatedCart = addRes.data as Cart
                onCartUpdate(updatedCart)
                onPreviewUpdate(null)
                resultSections.push(
                  `Swapped to **${picked.name}** [${picked.id}] (spice ${picked.spice_level}/5, ${formatCurrency(picked.price)})!\n\n` +
                    formatCartSummary(updatedCart)
                )
              }
            }
          }
        }

        const combinedText = [fullContent, ...resultSections].filter(Boolean).join("\n\n")
        if (!addedAssistantBubble) {
          addMessage({ id: assistantMsgId, role: "assistant", content: combinedText, tool_calls: recordedToolCalls })
        } else {
          updateMessageById(assistantMsgId, combinedText, recordedToolCalls)
        }
      } else if (!fullContent) {
        ensureAssistantBubble("I didn't catch that. Could you tell me what cuisine or dish you're craving?")
      }
    } catch (error) {
      console.error("Chat error:", error)
      ensureAssistantBubble("Sorry, I encountered an error communicating with the server. Please try again.")
    } finally {
      setIsStreaming(false)
      setIsLoading(false)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      sendMessage(input)
    }
  }

  const firstName = (user.name || "there").split(" ")[0]

  return (
    <div className="flex flex-col h-full bg-white dark:bg-[#15171c] rounded-3xl shadow-card border border-slate-200/80 dark:border-slate-800 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-200/70 dark:border-slate-800 bg-white/80 dark:bg-[#15171c]/90 backdrop-blur">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-primary-500 to-amber-500 flex items-center justify-center shadow-glow">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900 dark:text-white leading-none">Genie AI</h2>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 capitalize">
              {user.diet} • {user.city || "Bengaluru"}
              {user.allergens.length > 0 ? ` • No ${user.allergens.join(", ")}` : ""}
            </p>
          </div>
        </div>
        <button
          onClick={() => setShowToolCalls((prev) => !prev)}
          className={cn(
            "px-3 py-1.5 rounded-full transition text-[11px] font-semibold flex items-center gap-1.5 border",
            showToolCalls
              ? "bg-primary-50 dark:bg-primary-950/50 text-primary-700 dark:text-primary-300 border-primary-200 dark:border-primary-800"
              : "bg-slate-50 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 border-slate-200/80 dark:border-slate-700 hover:border-primary-300"
          )}
          title="Toggle MCP tool call trace"
        >
          <Terminal className="w-3.5 h-3.5" />
          <span>{showToolCalls ? "Trace On" : "Tool Trace"}</span>
        </button>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-5 space-y-4">
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-center max-w-2xl mx-auto py-4">
            <div className="w-16 h-16 rounded-3xl bg-gradient-to-br from-primary-500 via-orange-500 to-amber-400 flex items-center justify-center shadow-glow mb-5 animate-float">
              <Sparkles className="w-8 h-8 text-white" />
            </div>
            <h3 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Hey {firstName}, what&apos;s cooking?
            </h3>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1.5 max-w-md">
              Ask in English, Hinglish, or tap the mic. Every search &amp; cart action automatically
              protects your <span className="font-semibold text-slate-700 dark:text-slate-200">{user.diet}</span> diet
              {user.allergens.length > 0 && (
                <>
                  {" "}
                  and blocks{" "}
                  <span className="font-semibold text-amber-600 dark:text-amber-400">
                    {user.allergens.join(", ")}
                  </span>
                </>
              )}
              .
            </p>

            <div className="grid sm:grid-cols-2 gap-3 w-full mt-7">
              {SUGGESTION_CARDS.map((card) => {
                const Icon = card.icon
                return (
                  <button
                    key={card.prompt}
                    onClick={() => sendMessage(card.prompt)}
                    className="text-left p-4 rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 hover:bg-white dark:hover:bg-slate-800 hover:border-primary-300 dark:hover:border-primary-700 hover:shadow-soft transition group flex items-start gap-3"
                  >
                    <div className={cn("w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0", card.tint)}>
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-slate-900 dark:text-white group-hover:text-primary-600 dark:group-hover:text-primary-400 transition">
                        {card.title}
                      </p>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 truncate">
                        {card.subtitle}
                      </p>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>
        )}

        {messages.map((message) => {
          const isUser = message.role === "user"
          return (
            <div
              key={message.id}
              className={cn("flex gap-3 animate-fade-in", isUser && "flex-row-reverse")}
            >
              <div
                className={cn(
                  "w-8 h-8 rounded-2xl flex items-center justify-center flex-shrink-0 text-xs font-bold",
                  isUser
                    ? "bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900"
                    : "bg-gradient-to-br from-primary-500 to-amber-500 text-white shadow-sm"
                )}
              >
                {isUser ? (user.name || "U")[0].toUpperCase() : <Sparkles className="w-4 h-4" />}
              </div>

              <div className={cn("max-w-[82%] space-y-2", isUser && "items-end flex flex-col")}>
                <div
                  className={cn(
                    "px-4 py-3 text-[13px] leading-relaxed shadow-soft",
                    isUser
                      ? "bg-gradient-to-br from-primary-500 to-orange-600 text-white rounded-2xl rounded-tr-sm"
                      : "bg-slate-50 dark:bg-slate-800/70 text-slate-800 dark:text-slate-100 border border-slate-200/70 dark:border-slate-700/70 rounded-2xl rounded-tl-sm"
                  )}
                >
                  <p className="whitespace-pre-wrap">{message.content}</p>
                </div>
                {showToolCalls && message.tool_calls && message.tool_calls.length > 0 && (
                  <ToolCallDisplay
                    toolCalls={message.tool_calls}
                    isExpanded={showToolCalls}
                    onToggle={() => setShowToolCalls((prev) => !prev)}
                  />
                )}
              </div>
            </div>
          )
        })}

        {isStreaming && (
          <div className="flex gap-3 animate-fade-in">
            <div className="w-8 h-8 rounded-2xl bg-gradient-to-br from-primary-500 to-amber-500 flex items-center justify-center flex-shrink-0">
              <Sparkles className="w-4 h-4 text-white animate-pulse-soft" />
            </div>
            <div className="px-4 py-3 bg-slate-50 dark:bg-slate-800/70 border border-slate-200/70 dark:border-slate-700/70 rounded-2xl rounded-tl-sm flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: "0ms" }} />
              <span className="w-1.5 h-1.5 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: "150ms" }} />
              <span className="w-1.5 h-1.5 rounded-full bg-primary-400 animate-bounce" style={{ animationDelay: "300ms" }} />
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Latest live tool trace bar */}
      {toolCalls.length > 0 && showToolCalls && (
        <div className="px-5 pb-2">
          <ToolCallDisplay
            toolCalls={toolCalls}
            isExpanded={showToolCalls}
            onToggle={() => setShowToolCalls((prev) => !prev)}
          />
        </div>
      )}

      {/* Pill Composer */}
      <div className="px-4 pb-4 pt-2 border-t border-slate-200/60 dark:border-slate-800/80 bg-white/80 dark:bg-[#15171c]/90">
        <div className="flex items-end gap-2 p-1.5 rounded-2xl bg-slate-100/90 dark:bg-slate-900 border border-slate-200/80 dark:border-slate-700/80 focus-within:ring-2 focus-within:ring-primary-500/30 focus-within:border-primary-400 transition">
          <button
            type="button"
            onClick={toggleVoice}
            disabled={isLoading || !voiceSupported}
            className={cn(
              "p-2.5 rounded-xl transition flex-shrink-0 disabled:opacity-40 disabled:cursor-not-allowed",
              isListening
                ? "bg-red-500 text-white animate-pulse shadow-sm"
                : "text-slate-500 dark:text-slate-400 hover:bg-white dark:hover:bg-slate-800 hover:text-primary-500"
            )}
            title={
              !voiceSupported
                ? "Voice input not supported in this browser"
                : isListening
                ? "Stop listening"
                : "Voice ordering (en-IN / Hinglish)"
            }
          >
            {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>

          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            placeholder={
              isListening
                ? "Listening in English / Hinglish..."
                : "Order in English or Hinglish… (e.g. 'kuch teekha 300 ke andar')"
            }
            className="flex-1 bg-transparent py-2.5 px-1 text-sm text-slate-900 dark:text-white placeholder-slate-400 focus:outline-none resize-none min-h-[40px] max-h-28"
            rows={1}
          />

          <button
            onClick={() => sendMessage(input)}
            disabled={isLoading || !input.trim()}
            className="p-2.5 rounded-xl bg-gradient-to-r from-primary-500 to-orange-600 text-white shadow-glow hover:brightness-105 active:scale-95 disabled:opacity-40 disabled:shadow-none transition flex-shrink-0"
            title="Send message"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
