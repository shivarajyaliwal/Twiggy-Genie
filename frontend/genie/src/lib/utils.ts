import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCurrency(amount: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
}

export function formatDateTime(dateString: string): string {
  const date = new Date(dateString);
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
}

export function getDietLabel(diet: string): string {
  const labels: Record<string, string> = {
    veg: '🥗 Vegetarian',
    jain: '🙏 Jain',
    eggetarian: '🥚 Eggetarian',
    nonveg: '🍗 Non-Vegetarian',
  };
  return labels[diet] || diet;
}

export function getVegTypeLabel(vegType: string): string {
  const labels: Record<string, string> = {
    veg: '🥗 Veg',
    egg: '🥚 Egg',
    nonveg: '🍗 Non-Veg',
  };
  return labels[vegType] || vegType;
}

export function getSpiceLevelLabel(level: number): string {
  const peppers = '🌶️'.repeat(level);
  return `${peppers} (${level}/5)`;
}

export function getStatusColor(status: string): string {
  const colors: Record<string, string> = {
    PLACED: 'bg-blue-100 text-blue-800',
    ACCEPTED: 'bg-yellow-100 text-yellow-800',
    PREPARING: 'bg-orange-100 text-orange-800',
    OUT_FOR_DELIVERY: 'bg-purple-100 text-purple-800',
    DELIVERED: 'bg-green-100 text-green-800',
    CANCELLED: 'bg-red-100 text-red-800',
  };
  return colors[status] || 'bg-gray-100 text-gray-800';
}

export function generateId(): string {
  return Math.random().toString(36).substring(2, 15);
}