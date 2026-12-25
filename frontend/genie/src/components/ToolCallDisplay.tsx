"use client"

import { cn } from "@/lib/utils"
import { ChevronDown, ChevronUp, Terminal, CheckCircle2, XCircle } from "lucide-react"
import { ToolCall } from "@/types"

interface ToolCallDisplayProps {
  toolCalls: ToolCall[]
  isExpanded?: boolean
  onToggle?: () => void
}

export function ToolCallDisplay({ toolCalls, isExpanded = false, onToggle }: ToolCallDisplayProps) {
  if (!toolCalls || toolCalls.length === 0) return null

  return (
    <div className="rounded-xl border border-slate-200/80 dark:border-slate-700/80 bg-slate-50/90 dark:bg-[#0d0f13] overflow-hidden animate-fade-in">
      <button
        type="button"
        onClick={onToggle}
        className="w-full flex items-center justify-between px-3 py-2 text-left hover:bg-slate-100/80 dark:hover:bg-slate-800/60 transition"
      >
        <div className="flex items-center gap-2 text-[11px] font-semibold text-slate-600 dark:text-slate-300">
          <Terminal className="w-3.5 h-3.5 text-primary-500" />
          <span>MCP Tool Trace</span>
          <span className="px-1.5 py-0.2 rounded-full bg-slate-200/80 dark:bg-slate-800 text-[10px] font-mono">
            {toolCalls.length}
          </span>
        </div>
        <div className="flex items-center gap-1 text-[11px] text-slate-400">
          <span>{isExpanded ? "Hide" : "Show"}</span>
          {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </div>
      </button>

      {isExpanded && (
        <div className="p-3 border-t border-slate-200/70 dark:border-slate-800 space-y-2.5 max-h-72 overflow-y-auto">
          {toolCalls.map((call, index) => {
            const isError = call.result?.startsWith("Error:")
            return (
              <div key={`${call.id}-${index}`} className="space-y-1.5">
                <div className="flex items-center gap-2">
                  {isError ? (
                    <XCircle className="w-3.5 h-3.5 text-red-500 flex-shrink-0" />
                  ) : (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 flex-shrink-0" />
                  )}
                  <span className="font-mono text-[11px] font-semibold text-primary-600 dark:text-primary-400 bg-primary-50 dark:bg-primary-950/50 px-2 py-0.5 rounded-md border border-primary-200/60 dark:border-primary-900/60">
                    {call.name}()
                  </span>
                </div>
                <pre className="ml-5 font-mono text-[10px] leading-relaxed text-slate-600 dark:text-slate-300 bg-white dark:bg-slate-900/80 p-2 rounded-lg border border-slate-200/60 dark:border-slate-800 overflow-x-auto">
                  {JSON.stringify(call.arguments, null, 2)}
                </pre>
                {call.result && (
                  <pre
                    className={cn(
                      "ml-5 font-mono text-[10px] leading-relaxed p-2 rounded-lg border overflow-x-auto whitespace-pre-wrap break-all",
                      isError
                        ? "text-red-700 dark:text-red-300 bg-red-50 dark:bg-red-950/30 border-red-200 dark:border-red-900/60"
                        : "text-emerald-700 dark:text-emerald-300 bg-emerald-50/70 dark:bg-emerald-950/25 border-emerald-200/80 dark:border-emerald-900/60"
                    )}
                  >
                    {call.result}
                  </pre>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
