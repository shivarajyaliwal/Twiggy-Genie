"use client"

import { cn, formatCurrency, formatTime, getDietLabel, getStatusIcon, getStatusColor } from "@/lib/utils"
import { X, Plus, Minus, Trash2, ChefHat, Truck, MapPin, Clock, CheckCircle2 } from "lucide-react"
import { Cart, CartItem, Restaurant, Order } from "@/types"

interface CartPanelProps {
  cart: Cart | null
  onUpdateQuantity: (dishId: string, quantity: number) => void
  onRemoveItem: (dishId: string) => void
  onPreviewOrder: () => void
  onClearCart: () => void
  isLoading?: boolean
  previewData?: {
    confirmation_id: string
    total_amount: number
    eta_minutes: number
    restaurant: Restaurant
    items: Array<{ dish_id: string; quantity: number; price: number; name: string }>
  } | null
  isPreviewing?: boolean
}

export function CartPanel({
  cart,
  onUpdateQuantity,
  onRemoveItem,
  onPreviewOrder,
  onClearCart,
  isLoading,
  previewData,
  isPreviewing,
}: CartPanelProps) {
  if (!cart || cart.items.length === 0) {
    return (
      <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 p-6 text-center">
        <ChefHat className="w-12 h-12 mx-auto text-gray-300 dark:text-gray-600 mb-3" />
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white mb-1">Your cart is empty</h3>
        <p className="text-gray-500 dark:text-gray-400 text-sm">Start ordering by chatting with Genie</p>
      </div>
    )
  }

  const total = cart.items.reduce((sum, item) => sum + item.quantity * item.dish.price, 0)
  const restaurant = cart.items[0]?.dish.restaurant_id
  const restaurantName = cart.items[0]?.dish.name // We'll need to fetch restaurant name separately

  return (
    <div className="bg-white dark:bg-gray-800 rounded-xl shadow-sm border border-gray-200 dark:border-gray-700 overflow-hidden flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700">
        <div className="flex items-center gap-2">
          <ChefHat className="w-5 h-5 text-primary-500" />
          <h3 className="font-semibold text-gray-900 dark:text-white">Your Cart</h3>
          <span className="text-sm text-gray-500 dark:text-gray-400">({cart.items.length} items)</span>
        </div>
        <button
          onClick={onClearCart}
          disabled={isLoading}
          className="text-sm text-gray-500 hover:text-red-500 disabled:opacity-50 transition-colors"
        >
          Clear
        </button>
      </div>

      {/* Items */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {cart.items.map((item) => (
          <div key={item.id} className="flex gap-3 p-3 bg-gray-50 dark:bg-gray-700/50 rounded-lg">
            <div className="flex-1 min-w-0">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h4 className="font-medium text-gray-900 dark:text-white truncate">{item.dish.name}</h4>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    {getDietLabel(item.dish.veg_type)} • {formatCurrency(item.dish.price)} each
                  </p>
                  {item.dish.allergens.length > 0 && (
                    <p className="text-xs text-orange-600 dark:text-orange-400 mt-1">
                      Allergens: {item.dish.allergens.join(", ")}
                    </p>
                  )}
                </div>
                <button
                  onClick={() => onRemoveItem(item.dish_id)}
                  disabled={isLoading}
                  className="text-gray-400 hover:text-red-500 transition-colors p-1"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => onUpdateQuantity(item.dish_id, item.quantity - 1)}
                disabled={isLoading || item.quantity <= 1}
                className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-600 flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                <Minus className="w-4 h-4" />
              </button>
              <span className="w-10 text-center font-medium text-gray-900 dark:text-white">{item.quantity}</span>
              <button
                onClick={() => onUpdateQuantity(item.dish_id, item.quantity + 1)}
                disabled={isLoading}
                className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-600 flex items-center justify-center text-gray-600 dark:text-gray-300 hover:bg-gray-300 dark:hover:bg-gray-500 disabled:opacity-50 transition-colors"
              >
                <Plus className="w-4 h-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Preview Section */}
      {previewData && (
        <div className="border-t border-gray-200 dark:border-gray-700 p-4 bg-primary-50 dark:bg-primary-900/20">
          <div className="flex items-center gap-2 text-sm font-medium text-primary-700 dark:text-primary-300 mb-3">
            <CheckCircle2 className="w-4 h-4" />
            Order Preview Ready
          </div>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-gray-600 dark:text-gray-300">
              <span>Restaurant</span>
              <span className="font-medium text-gray-900 dark:text-white">{previewData.restaurant.name}</span>
            </div>
            <div className="flex justify-between text-gray-600 dark:text-gray-300">
              <span>ETA</span>
              <span className="font-medium text-gray-900 dark:text-white">{formatTime(previewData.eta_minutes)}</span>
            </div>
            <div className="flex justify-between text-gray-600 dark:text-gray-300">
              <span>Total</span>
              <span className="font-semibold text-gray-900 dark:text-white">{formatCurrency(previewData.total_amount)}</span>
            </div>
            <button
              onClick={onPreviewOrder}
              disabled={isLoading || isPreviewing}
              className="w-full mt-3 py-2 bg-primary-500 text-white rounded-lg font-medium hover:bg-primary-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
            >
              {isPreviewing ? (
                <>
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                  </svg>
                  Confirming...
                </>
              ) : (
                "Confirm & Place Order"
              )}
            </button>
          </div>
        </div>
      )}

      {/* Footer - Total */}
      {!previewData && (
        <div className="border-t border-gray-200 dark:border-gray-700 p-4">
          <div className="flex justify-between text-lg font-semibold text-gray-900 dark:text-white mb-3">
            <span>Total</span>
            <span>{formatCurrency(total)}</span>
          </div>
          <button
            onClick={onPreviewOrder}
            disabled={isLoading}
            className="w-full py-3 bg-primary-500 text-white rounded-lg font-medium hover:bg-primary-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
          >
            <Truck className="w-4 h-4" />
            Preview & Place Order
          </button>
        </div>
      )}
    </div>
  )
}