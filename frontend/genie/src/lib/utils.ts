import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(amount: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount)
}

export function formatTime(minutes: number): string {
  if (minutes < 60) {
    return `${minutes} min`
  }
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  return mins > 0 ? `${hours}h ${mins}m` : `${hours}h`
}

export function getDietLabel(diet: string): string {
  const labels: Record<string, string> = {
    veg: "🌱 Vegetarian",
    nonveg: "🍗 Non-Vegetarian",
    jain: "🙏 Jain",
    eggetarian: "🥚 Eggetarian",
  }
  return labels[diet] || diet
}

export function getStatusColor(status: string): string {
  const colors: Record<string, string> = {
    PLACED: "bg-blue-100 text-blue-800",
    ACCEPTED: "bg-yellow-100 text-yellow-800",
    PREPARING: "bg-orange-100 text-orange-800",
    OUT_FOR_DELIVERY: "bg-purple-100 text-purple-800",
    DELIVERED: "bg-green-100 text-green-800",
    CANCELLED: "bg-red-100 text-red-800",
  }
  return colors[status] || "bg-gray-100 text-gray-800"
}

export function getStatusIcon(status: string): string {
  const icons: Record<string, string> = {
    PLACED: "📝",
    ACCEPTED: "✅",
    PREPARING: "👨‍🍳",
    OUT_FOR_DELIVERY: "🚚",
    DELIVERED: "🎉",
    CANCELLED: "❌",
  }
  return icons[status] || "📦"
}