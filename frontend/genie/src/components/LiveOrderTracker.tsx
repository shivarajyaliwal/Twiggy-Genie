"use client"

import { useEffect, useState } from "react"
import { Radio, Check, ChefHat, Bike, PackageCheck } from "lucide-react"
import { cn, formatTime } from "@/lib/utils"
import { Order } from "@/types"

const API_URL = process.env.NEXT_PUBLIC_COMMERCE_API_URL || "http://localhost:8000"

const STEPS: Array<{ key: Order["status"]; label: string; icon: typeof Check }> = [
  { key: "ACCEPTED", label: "Accepted", icon: Check },
  { key: "PREPARING", label: "Cooking", icon: ChefHat },
  { key: "OUT_FOR_DELIVERY", label: "On way", icon: Bike },
  { key: "DELIVERED", label: "Done", icon: PackageCheck },
]

interface LiveOrderTrackerProps {
  order: Order
  token: string
  onStatusChange: (orderId: number, status: Order["status"]) => void
}

export function LiveOrderTracker({ order, token, onStatusChange }: LiveOrderTrackerProps) {
  const [status, setStatus] = useState<Order["status"]>(order.status)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    setStatus(order.status)
  }, [order.id, order.status])

  useEffect(() => {
    if (order.status === "DELIVERED" || order.status === "CANCELLED") {
      setConnected(false)
      return
    }

    const url = `${API_URL}/api/cart/orders/${order.id}/stream?token=${encodeURIComponent(token)}`
    const es = new EventSource(url)

    es.onopen = () => setConnected(true)

    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as { status?: Order["status"] }
        if (data.status) {
          setStatus(data.status)
          if (data.status !== order.status) {
            onStatusChange(order.id, data.status)
          }
          if (data.status === "DELIVERED" || data.status === "CANCELLED") {
            setConnected(false)
            es.close()
          }
        }
      } catch {
        // Ignore keep-alive comments
      }
    }

    es.addEventListener("done", () => {
      setConnected(false)
      es.close()
    })

    es.onerror = () => setConnected(false)

    return () => {
      setConnected(false)
      es.close()
    }
  }, [order.id, order.status, token, onStatusChange])

  if (status === "CANCELLED") return null

  const currentIdx = Math.max(
    0,
    STEPS.findIndex((s) => s.key === status)
  )

  return (
    <div className="mb-3 p-3.5 rounded-2xl bg-gradient-to-br from-primary-50 via-orange-50/70 to-amber-50 dark:from-primary-950/50 dark:via-slate-900 dark:to-amber-950/20 border border-primary-200/80 dark:border-primary-800/60 shadow-soft">
      <div className="flex items-center justify-between mb-3">
        <div>
          <span className="text-xs font-bold text-slate-900 dark:text-white block leading-none">
            Order #{order.id}
          </span>
          <span className="text-[11px] text-slate-500 dark:text-slate-400">
            ETA ~{formatTime(order.eta_minutes)}
          </span>
        </div>
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-100/90 dark:bg-emerald-950/60 text-[10px] font-bold text-emerald-700 dark:text-emerald-300 tracking-wide">
          <Radio className={cn("w-3 h-3", connected && "animate-pulse")} />
          {connected ? "LIVE" : status === "DELIVERED" ? "DONE" : "SYNC"}
        </span>
      </div>

      <div className="grid grid-cols-4 gap-1.5">
        {STEPS.map((step, idx) => {
          const Icon = step.icon
          const done = idx <= currentIdx
          const current = idx === currentIdx && status !== "DELIVERED"
          return (
            <div key={step.key} className="flex flex-col items-center gap-1.5">
              <div
                className={cn(
                  "w-7 h-7 rounded-full flex items-center justify-center transition-all duration-300",
                  done
                    ? "bg-primary-500 text-white shadow-sm"
                    : "bg-white dark:bg-slate-800 text-slate-400 border border-slate-200 dark:border-slate-700",
                  current && "ring-4 ring-primary-500/20"
                )}
              >
                <Icon className="w-3.5 h-3.5" />
              </div>
              <span
                className={cn(
                  "text-[9px] font-semibold text-center leading-none",
                  done ? "text-primary-700 dark:text-primary-300" : "text-slate-400"
                )}
              >
                {step.label}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
