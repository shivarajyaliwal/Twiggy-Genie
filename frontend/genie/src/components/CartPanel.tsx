"use client"

import { cn, formatCurrency, formatTime } from "@/lib/utils"
import { Plus, Minus, Trash2, ShoppingBag, Truck, CheckCircle2, AlertTriangle, X, Clock, Store } from "lucide-react"
import { Cart, OrderPreviewData } from "@/types"

interface CartPanelProps {
  cart: Cart | null
  onUpdateQuantity: (dishId: string, quantity: number) => void
  onRemoveItem: (dishId: string) => void
  onPreviewOrder: () => void
  onConfirmOrder: () => void
  onCancelPreview: () => void
  onClearCart: () => void
  isLoading?: boolean
  previewData?: OrderPreviewData | null
  isPreviewing?: boolean
  needsSecondConfirm?: boolean
}

function VegDot({ vegType }: { vegType: string }) {
  const color =
    vegType === "veg"
      ? "border-emerald-600 text-emerald-600"
      : vegType === "egg"
      ? "border-amber-500 text-amber-500"
      : "border-rose-600 text-rose-600"
  const fill =
    vegType === "veg" ? "bg-emerald-600" : vegType === "egg" ? "bg-amber-500" : "bg-rose-600"
  return (
    <span className={cn("inline-flex items-center justify-center w-3.5 h-3.5 rounded-[4px] border-[1.5px] flex-shrink-0", color)}>
      <span className={cn("w-1.5 h-1.5 rounded-full", fill)} />
    </span>
  )
}

export function CartPanel({
  cart,
  onUpdateQuantity,
  onRemoveItem,
  onPreviewOrder,
  onConfirmOrder,
  onCancelPreview,
  onClearCart,
  isLoading,
  previewData,
  isPreviewing,
  needsSecondConfirm,
}: CartPanelProps) {
  if (!cart || cart.items.length === 0) {
    return (
      <div className="h-full bg-white dark:bg-[#15171c] rounded-3xl shadow-card border border-slate-200/80 dark:border-slate-800 p-6 flex flex-col items-center justify-center text-center">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-orange-50 to-amber-100 dark:from-slate-800 dark:to-slate-800/50 flex items-center justify-center mb-4">
          <ShoppingBag className="w-7 h-7 text-primary-400" />
        </div>
        <h3 className="text-base font-bold text-slate-900 dark:text-white mb-1">Your bag is empty</h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-[200px] leading-relaxed">
          Chat with Genie to search dishes and add your favorites here.
        </p>
      </div>
    )
  }

  const total = cart.total ?? cart.items.reduce((sum, item) => sum + item.quantity * item.dish.price, 0)
  const itemCount = cart.items.reduce((sum, item) => sum + item.quantity, 0)
  const isHighValue = previewData ? previewData.total_amount > 2000 : total > 2000

  return (
    <div className="h-full bg-white dark:bg-[#15171c] rounded-3xl shadow-card border border-slate-200/80 dark:border-slate-800 overflow-hidden flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-200/70 dark:border-slate-800">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-primary-50 dark:bg-primary-950/50 flex items-center justify-center">
            <ShoppingBag className="w-4 h-4 text-primary-600 dark:text-primary-400" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white leading-none">Your Bag</h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
              {itemCount} {itemCount === 1 ? "item" : "items"}
            </p>
          </div>
        </div>
        <button
          onClick={onClearCart}
          disabled={isLoading || isPreviewing}
          className="text-xs font-semibold text-slate-400 hover:text-red-500 disabled:opacity-50 transition px-2 py-1 rounded-lg hover:bg-red-50 dark:hover:bg-red-950/30"
        >
          Clear
        </button>
      </div>

      {/* Items */}
      <div className="flex-1 overflow-y-auto p-4 space-y-2.5">
        {cart.items.map((item) => (
          <div
            key={item.id}
            className="p-3 rounded-2xl bg-slate-50/90 dark:bg-slate-800/50 border border-slate-200/60 dark:border-slate-700/60 transition hover:border-slate-300 dark:hover:border-slate-600"
          >
            <div className="flex items-start justify-between gap-2 mb-2.5">
              <div className="flex items-start gap-2 min-w-0">
                <div className="mt-1">
                  <VegDot vegType={item.dish.veg_type} />
                </div>
                <div className="min-w-0">
                  <h4 className="font-semibold text-xs text-slate-900 dark:text-white leading-snug line-clamp-2">
                    {item.dish.name}
                  </h4>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    {formatCurrency(item.dish.price)} each
                  </p>
                </div>
              </div>
              <button
                onClick={() => onRemoveItem(item.dish_id)}
                disabled={isLoading || isPreviewing}
                className="text-slate-400 hover:text-red-500 transition p-1 rounded-lg hover:bg-red-50 dark:hover:bg-red-950/30 flex-shrink-0"
                title="Remove item"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>

            {item.dish.allergens.length > 0 && (
              <div className="flex flex-wrap gap-1 mb-2.5">
                {item.dish.allergens.map((a) => (
                  <span
                    key={a}
                    className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-amber-100/80 dark:bg-amber-950/50 text-amber-800 dark:text-amber-300"
                  >
                    {a}
                  </span>
                ))}
              </div>
            )}

            <div className="flex items-center justify-between">
              <div className="inline-flex items-center rounded-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 p-0.5 shadow-soft">
                <button
                  onClick={() => onUpdateQuantity(item.dish_id, item.quantity - 1)}
                  disabled={isLoading || isPreviewing}
                  className="w-6 h-6 rounded-full flex items-center justify-center text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 transition"
                >
                  <Minus className="w-3 h-3" />
                </button>
                <span className="w-7 text-center text-xs font-bold text-slate-900 dark:text-white">
                  {item.quantity}
                </span>
                <button
                  onClick={() => onUpdateQuantity(item.dish_id, item.quantity + 1)}
                  disabled={isLoading || isPreviewing}
                  className="w-6 h-6 rounded-full flex items-center justify-center text-primary-600 dark:text-primary-400 hover:bg-primary-50 dark:hover:bg-primary-950/40 disabled:opacity-40 transition"
                >
                  <Plus className="w-3 h-3" />
                </button>
              </div>
              <span className="text-xs font-bold text-slate-900 dark:text-white">
                {formatCurrency(item.quantity * item.dish.price)}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Preview / Checkout Footer */}
      {previewData ? (
        <div className="border-t border-primary-200/70 dark:border-primary-900/60 p-4 bg-gradient-to-b from-primary-50/80 to-orange-50/60 dark:from-primary-950/35 dark:to-slate-900/60">
          <div className="flex items-center justify-between mb-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-primary-700 dark:text-primary-300">
              <CheckCircle2 className="w-4 h-4" />
              Ready to Confirm
            </span>
            <button
              onClick={onCancelPreview}
              className="p-1 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
              title="Cancel preview"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>

          {isHighValue && (
            <div className="flex items-start gap-2 p-2.5 mb-3 bg-amber-100/90 dark:bg-amber-950/50 border border-amber-300/80 dark:border-amber-800 rounded-xl text-[11px] font-medium text-amber-900 dark:text-amber-200">
              <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5 text-amber-600" />
              <span>Total exceeds ₹2,000. Please confirm explicitly before ordering.</span>
            </div>
          )}

          <div className="space-y-1.5 text-xs mb-3.5">
            <div className="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Store className="w-3.5 h-3.5 text-slate-400" /> Restaurant
              </span>
              <span className="font-semibold text-slate-900 dark:text-white truncate max-w-[130px]">
                {previewData.restaurant?.name || "Restaurant"}
              </span>
            </div>
            <div className="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-slate-400" /> Est. Delivery
              </span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {formatTime(previewData.eta_minutes)}
              </span>
            </div>
            <div className="pt-2 mt-2 border-t border-dashed border-primary-200 dark:border-primary-800 flex items-center justify-between">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Grand Total</span>
              <span className="text-base font-bold text-slate-900 dark:text-white">
                {formatCurrency(previewData.total_amount)}
              </span>
            </div>
          </div>

          <button
            onClick={onConfirmOrder}
            disabled={isLoading || isPreviewing}
            className="w-full py-3 bg-gradient-to-r from-primary-500 to-orange-600 text-white rounded-xl text-xs font-bold shadow-glow hover:brightness-105 active:scale-[0.99] disabled:opacity-50 transition"
          >
            {isPreviewing
              ? "Placing Order..."
              : needsSecondConfirm
              ? "Confirm High-Value Order"
              : "Confirm & Place Order"}
          </button>
        </div>
      ) : (
        <div className="border-t border-slate-200/70 dark:border-slate-800 p-4 bg-slate-50/60 dark:bg-slate-900/40">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">Item Total</span>
            <span className="text-lg font-bold text-slate-900 dark:text-white">{formatCurrency(total)}</span>
          </div>
          <button
            onClick={onPreviewOrder}
            disabled={isLoading || isPreviewing}
            className="w-full py-3 bg-gradient-to-r from-primary-500 to-orange-600 text-white rounded-xl text-xs font-bold shadow-glow hover:brightness-105 active:scale-[0.99] disabled:opacity-50 transition flex items-center justify-center gap-2"
          >
            <Truck className="w-4 h-4" />
            {isPreviewing ? "Preparing Preview..." : "Preview & Place Order"}
          </button>
        </div>
      )}
    </div>
  )
}
