'use client';

import { cn, formatCurrency, getVegTypeLabel, getSpiceLevelLabel } from '@/lib/utils';
import { X, Plus, Minus, Trash2, CheckCircle, AlertTriangle } from 'lucide-react';
import type { Cart, CartItem } from '@/types';

interface CartPanelProps {
  cart: Cart | null;
  onUpdateQuantity: (itemId: number, quantity: number) => void;
  onRemoveItem: (itemId: number) => void;
  onClearCart: () => void;
  onPreviewOrder: () => void;
  isPreviewing?: boolean;
  previewData?: any;
  className?: string;
}

export function CartPanel({
  cart,
  onUpdateQuantity,
  onRemoveItem,
  onClearCart,
  onPreviewOrder,
  isPreviewing,
  previewData,
  className,
}: CartPanelProps) {
  if (!cart || cart.items.length === 0) {
    return (
      <div className={cn('fixed inset-y-0 right-0 w-80 bg-white dark:bg-gray-900 border-l border-gray-200 dark:border-gray-700 shadow-xl z-50 flex flex-col', className)}>
        <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Your Cart</h2>
          <button onClick={onClearCart} className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="flex-1 flex items-center justify-center p-4">
          <div className="text-center text-gray-500 dark:text-gray-400">
            <ShoppingCart className="w-12 h-12 mx-auto mb-2 opacity-50" />
            <p>Your cart is empty</p>
            <p className="text-sm mt-1">Start ordering by chatting with Genie!</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={cn('fixed inset-y-0 right-0 w-80 bg-white dark:bg-gray-900 border-l border-gray-200 dark:border-gray-700 shadow-xl z-50 flex flex-col', className)}>
      <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
        <h2 className="text-lg font-semibold">Your Cart ({cart.item_count} items)</h2>
        <button onClick={onClearCart} className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300">
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {cart.items.map((item) => (
          <CartItemComponent
            key={item.id}
            item={item}
            onUpdateQuantity={onUpdateQuantity}
            onRemoveItem={onRemoveItem}
          />
        ))}

        {cart.restaurant_name && (
          <div className="pt-2 border-t border-gray-200 dark:border-gray-700">
            <p className="text-sm text-gray-500 dark:text-gray-400">
              From: <span className="font-medium">{cart.restaurant_name}</span>
            </p>
          </div>
        )}
      </div>

      <div className="p-4 border-t border-gray-200 dark:border-gray-700 space-y-3">
        <div className="flex justify-between text-sm">
          <span className="text-gray-600 dark:text-gray-400">Subtotal</span>
          <span className="font-medium">{formatCurrency(cart.total)}</span>
        </div>
        <div className="flex justify-between text-sm">
          <span className="text-gray-600 dark:text-gray-400">Delivery Fee</span>
          <span className="font-medium">₹30.00</span>
        </div>
        <div className="flex justify-between text-sm">
          <span className="text-gray-600 dark:text-gray-400">Tax (5%)</span>
          <span className="font-medium">{formatCurrency(cart.total * 0.05)}</span>
        </div>
        <div className="flex justify-between text-lg font-semibold border-t border-gray-200 dark:border-gray-700 pt-2">
          <span>Total</span>
          <span>{formatCurrency(cart.total * 1.05 + 30)}</span>
        </div>

        {isPreviewing && previewData && (
          <OrderPreviewBanner data={previewData} onConfirm={onPreviewOrder} />
        )}

        {!isPreviewing && (
          <button
            onClick={onPreviewOrder}
            disabled={cart.items.length === 0}
            className="w-full bg-primary-600 hover:bg-primary-700 text-white py-3 px-4 rounded-lg font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Preview Order
          </button>
        )}
      </div>
    </div>
  );
}

function CartItemComponent({
  item,
  onUpdateQuantity,
  onRemoveItem,
}: {
  item: CartItem;
  onUpdateQuantity: (itemId: number, quantity: number) => void;
  onRemoveItem: (itemId: number) => void;
}) {
  return (
    <div className="bg-gray-50 dark:bg-gray-800 rounded-lg p-3 border border-gray-200 dark:border-gray-700">
      <div className="flex gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between">
            <h4 className="font-medium truncate">{item.dish_name}</h4>
            <button
              onClick={() => onRemoveItem(item.id)}
              className="text-gray-400 hover:text-red-500 p-1"
              aria-label="Remove item"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
          <div className="flex items-center gap-2 mt-1 text-xs text-gray-500 dark:text-gray-400">
            <span className="px-1.5 py-0.5 bg-gray-200 dark:bg-gray-700 rounded">{getVegTypeLabel(item.dish_veg_type)}</span>
            {item.dish_jain_friendly && (
              <span className="px-1.5 py-0.5 bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 rounded">🙏 Jain</span>
            )}
            <span>{getSpiceLevelLabel(item.dish_spice_level)}</span>
          </div>
          {item.dish_allergens.length > 0 && (
            <div className="mt-1 flex flex-wrap gap-1">
              {item.dish_allergens.map((allergen) => (
                <span
                  key={allergen}
                  className="px-1.5 py-0.5 bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-400 rounded text-xs"
                >
                  ⚠ {allergen}
                </span>
              ))}
            </div>
          )}
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="flex items-center gap-2">
            <button
              onClick={() => onUpdateQuantity(item.id, item.quantity - 1)}
              disabled={item.quantity <= 1}
              className="w-8 h-8 rounded-lg bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 disabled:opacity-50 flex items-center justify-center"
              aria-label="Decrease quantity"
            >
              <Minus className="w-4 h-4" />
            </button>
            <span className="w-8 text-center font-medium">{item.quantity}</span>
            <button
              onClick={() => onUpdateQuantity(item.id, item.quantity + 1)}
              className="w-8 h-8 rounded-lg bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 flex items-center justify-center"
              aria-label="Increase quantity"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>
          <div className="text-right">
            <p className="font-semibold">{formatCurrency(item.subtotal)}</p>
            <p className="text-xs text-gray-500 dark:text-gray-400">{formatCurrency(item.dish_price)} each</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function OrderPreviewBanner({
  data,
  onConfirm,
}: {
  data: any;
  onConfirm: () => void;
}) {
  return (
    <div className="bg-primary-50 dark:bg-primary-900/30 border border-primary-200 dark:border-primary-800 rounded-lg p-3 space-y-2">
      <div className="flex items-center gap-2 text-primary-700 dark:text-primary-300">
        <AlertTriangle className="w-5 h-5" />
        <span className="font-medium">Confirm your order</span>
      </div>
      <p className="text-sm text-primary-600 dark:text-primary-400">
        Total: <span className="font-bold">{formatCurrency(data.total)}</span>
      </p>
      <p className="text-sm text-primary-600 dark:text-primary-400">
        Est. delivery: {new Date(data.estimated_delivery_time).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
      </p>
      {data.requires_confirmation && (
        <p className="text-sm text-primary-600 dark:text-primary-400">
          ⚠ Order exceeds ₹2,000 - confirmation required
        </p>
      )}
      <div className="flex gap-2 pt-2">
        <button
          onClick={onConfirm}
          className="flex-1 bg-primary-600 hover:bg-primary-700 text-white py-2 px-3 rounded-lg font-medium text-sm transition-colors"
        >
          Yes, Place Order
        </button>
        <button
          onClick={() => window.dispatchEvent(new CustomEvent('dismiss-preview'))}
          className="flex-1 bg-white dark:bg-gray-800 border border-primary-300 dark:border-primary-700 text-primary-700 dark:text-primary-300 py-2 px-3 rounded-lg font-medium text-sm transition-colors"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}

import { ShoppingCart } from 'lucide-react';