"use client"

import { cn } from "@/lib/utils"
import { ChevronDown, ChevronUp, Terminal, CheckCircle, AlertCircle } from "lucide-react"
import { ToolCall } from "@/types"

interface ToolCallDisplayProps {
  toolCalls: ToolCall[]
  isExpanded?: boolean
  onToggle?: () => void
}

export function ToolCallDisplay({ toolCalls, isExpanded = false, onToggle }: ToolCallDisplayProps) {
  if (!toolCalls || toolCalls.length === 0) return null

  return (
    <div className="bg-gray-100 dark:bg-gray-800 rounded-lg border border-gray-200 dark:border-gray-700 overflow-hidden animate-fade-in">
      <div
        className={cn(
          "flex items-center justify-between p-3 cursor-pointer",
          "bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700"
        )}
        onClick={onToggle}
      >
        <div className="flex items-center gap-2 text-sm font-medium text-gray-700 dark:text-gray-300">
          <Terminal className="w-4 h-4" />
          <span>Tool Calls ({toolCalls.length})</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500 dark:text-gray-400">
            {isExpanded ? "Collapse" : "Expand"}
          </span>
          {isExpanded ? (
            <ChevronUp className="w-4 h-4 text-gray-500" />
          ) : (
            <ChevronDown className="w-4 h-4 text-gray-500" />
          )}
        </div>
      </div>

      {isExpanded && (
        <div className="p-3 border-t border-gray-200 dark:border-gray-700">
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {toolCalls.map((call, index) => (
              <div key={`${call.id}-${index}`} className="space-y-2">
                <div className="flex items-center gap-2 text-sm">
                  <span className="font-mono text-xs text-gray-500 dark:text-gray-400 px-2 py-0.5 bg-gray-200 dark:bg-gray-700 rounded">
                    {call.name}
                  </span>
                  <span className="text-gray-500 dark:text-gray-400">→</span>
                </div>
                <div className="ml-6 space-y-1">
                  <div className="font-mono text-xs text-gray-600 dark:text-gray-300 bg-gray-50 dark:bg-gray-900 p-2 rounded">
                    {JSON.stringify(call.arguments, null, 2)}
                  </div>
                  {call.result && (
                    <div className="font-mono text-xs text-green-700 dark:text-green-300 bg-green-50 dark:bg-green-900/20 p-2 rounded border border-green-200 dark:border-green-800">
                      ✓ {call.result}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}