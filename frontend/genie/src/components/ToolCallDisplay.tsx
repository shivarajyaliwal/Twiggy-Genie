'use client';

import { cn } from '@/lib/utils';
import {
  Search,
  Utensils,
  ShoppingCart,
  Eye,
  CheckCircle,
  Truck,
  XCircle,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import type { ToolCall } from '@/types';

const TOOL_ICONS: Record<string, any> = {
  search_restaurants: Search,
  get_menu: Utensils,
  add_to_cart: ShoppingCart,
  view_cart: ShoppingCart,
  preview_order: Eye,
  place_order: CheckCircle,
  track_order: Truck,
  cancel_order: XCircle,
};

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: 'Searching restaurants',
  get_menu: 'Fetching menu',
  add_to_cart: 'Adding to cart',
  view_cart: 'Viewing cart',
  preview_order: 'Previewing order',
  place_order: 'Placing order',
  track_order: 'Tracking order',
  cancel_order: 'Cancelling order',
};

interface ToolCallDisplayProps {
  toolCalls: ToolCall[];
  className?: string;
}

export function ToolCallDisplay({ toolCalls, className }: ToolCallDisplayProps) {
  if (toolCalls.length === 0) return null;

  return (
    <div className={cn('space-y-2', className)}>
      {toolCalls.map((toolCall) => (
        <ToolCallItem key={toolCall.id} toolCall={toolCall} />
      ))}
    </div>
  );
}

function ToolCallItem({ toolCall }: { toolCall: ToolCall }) {
  const Icon = TOOL_ICONS[toolCall.name] || Search;
  const label = TOOL_LABELS[toolCall.name] || toolCall.name;

  return (
    <div className="animate-slide-in bg-gray-50 dark:bg-gray-800 rounded-lg p-3 border border-gray-200 dark:border-gray-700">
      <div className="flex items-center gap-2 mb-2">
        <Icon className="w-4 h-4 text-primary-600 dark:text-primary-400" />
        <span className="font-medium text-sm">{label}</span>
        <StatusBadge status={toolCall.status} />
      </div>

      {toolCall.arguments && Object.keys(toolCall.arguments).length > 0 && (
        <details className="group">
          <summary className="text-xs text-gray-500 dark:text-gray-400 cursor-pointer flex items-center gap-1">
            <span>Arguments</span>
            <svg className="w-3 h-3 transition-transform group-open:rotate-90" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </summary>
          <pre className="mt-2 text-xs bg-gray-100 dark:bg-gray-900 p-2 rounded overflow-x-auto">
            {JSON.stringify(toolCall.arguments, null, 2)}
          </pre>
        </details>
      )}

      {toolCall.result && toolCall.status === 'completed' && (
        <details className="group mt-2">
          <summary className="text-xs text-gray-500 dark:text-gray-400 cursor-pointer flex items-center gap-1">
            <span>Result</span>
            <svg className="w-3 h-3 transition-transform group-open:rotate-90" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
            </svg>
          </summary>
          <pre className="mt-2 text-xs bg-green-50 dark:bg-green-900/20 p-2 rounded overflow-x-auto border border-green-200 dark:border-green-800">
            {JSON.stringify(toolCall.result, null, 2)}
          </pre>
        </details>
      )}

      {toolCall.status === 'error' && (
        <div className="mt-2 text-xs text-red-600 dark:text-red-400 flex items-center gap-1">
          <AlertCircle className="w-3 h-3" />
          <span>Tool call failed</span>
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: ToolCall['status'] }) {
  const styles: Record<string, string> = {
    pending: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400',
    completed: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400',
    error: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400',
  };

  const icons: Record<string, any> = {
    pending: Loader2,
    completed: CheckCircle,
    error: AlertCircle,
  };

  const Icon = icons[status] || Loader2;

  return (
    <span className={cn('inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium', styles[status])}>
      <Icon className="w-3 h-3" />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}