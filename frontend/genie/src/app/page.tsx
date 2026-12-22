'use client';

import { useState, useEffect, useCallback } from 'react';
import { cn } from '@/lib/utils';
import { Menu, X, User, LogOut, Settings, Shield } from 'lucide-react';
import { Chat } from '@/components/Chat';
import { CartPanel } from '@/components/CartPanel';
import { mcpClient } from '@/lib/mcp-client';
import type { Cart, UserProfile } from '@/types';

export default function HomePage() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [showCart, setShowCart] = useState(false);
  const [showAuth, setShowAuth] = useState(false);
  const [showMobileMenu, setShowMobileMenu] = useState(false);
  const [previewData, setPreviewData] = useState<any>(null);
  const [isPreviewing, setIsPreviewing] = useState(false);
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [authForm, setAuthForm] = useState({
    username: '',
    email: '',
    password: '',
    password_confirm: '',
    diet: 'veg',
    allergens: [] as string[],
    city: 'Bengaluru',
    address: '',
    default_budget: 500,
  });
  const [authError, setAuthError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Initialize auth from localStorage
  useEffect(() => {
    const savedToken = localStorage.getItem('twiggy_token');
    const savedUser = localStorage.getItem('twiggy_user');

    if (savedToken && savedUser) {
      setToken(savedToken);
      setUser(JSON.parse(savedUser));
      setIsAuthenticated(true);
      mcpClient.setToken(savedToken);
      fetchCart();
    }
  }, []);

  const fetchCart = async () => {
    if (!token) return;
    try {
      const cartData = await mcpClient.viewCart();
      setCart(cartData);
    } catch (error) {
      console.error('Failed to fetch cart:', error);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setAuthError('');

    try {
      const data = await mcpClient.login(authForm.email, authForm.password);
      setToken(data.access);
      setUser(data.user);
      setIsAuthenticated(true);
      localStorage.setItem('twiggy_token', data.access);
      localStorage.setItem('twiggy_user', JSON.stringify(data.user));
      mcpClient.setToken(data.access);
      setShowAuth(false);
      fetchCart();
    } catch (error: any) {
      setAuthError(error.message || 'Login failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setAuthError('');

    try {
      const data = await mcpClient.register({
        ...authForm,
        allergens: authForm.allergens.filter(Boolean),
      });
      setToken(data.access);
      setUser(data.user);
      setIsAuthenticated(true);
      localStorage.setItem('twiggy_token', data.access);
      localStorage.setItem('twiggy_user', JSON.stringify(data.user));
      mcpClient.setToken(data.access);
      setShowAuth(false);
    } catch (error: any) {
      setAuthError(error.message || 'Registration failed');
    } finally {
      setIsLoading(false);
    }
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
    setIsAuthenticated(false);
    setCart(null);
    localStorage.removeItem('twiggy_token');
    localStorage.removeItem('twiggy_user');
    mcpClient.clearToken();
  };

  const handleUpdateQuantity = (itemId: number, quantity: number) => {
    // In a real implementation, this would call the MCP server
    // For now, update local state
    setCart(prev => prev ? {
      ...prev,
      items: prev.items.map(item =>
        item.id === itemId ? { ...item, quantity, subtotal: item.dish_price * quantity } : item
      ),
      total: prev.items.reduce((sum, item) => sum + (item.id === itemId ? item.dish_price * quantity : item.subtotal), 0),
      item_count: prev.items.reduce((sum, item) => sum + (item.id === itemId ? quantity : item.quantity), 0),
    } : null);
  };

  const handleRemoveItem = (itemId: number) => {
    setCart(prev => prev ? {
      ...prev,
      items: prev.items.filter(item => item.id !== itemId),
      total: prev.items.filter(item => item.id !== itemId).reduce((sum, item) => sum + item.subtotal, 0),
      item_count: prev.items.filter(item => item.id !== itemId).reduce((sum, item) => sum + item.quantity, 0),
    } : null);
  };

  const handleClearCart = () => {
    setCart({ items: [], total: 0, item_count: 0 });
    setIsPreviewing(false);
    setPreviewData(null);
  };

  const handlePreviewOrder = () => {
    // In a real implementation, this would call the MCP server
    setIsPreviewing(true);
    setPreviewData({
      confirmation_id: 'conf_mock123',
      total: cart?.total ? cart.total * 1.05 + 30 : 0,
      estimated_delivery_time: new Date(Date.now() + 45 * 60000).toISOString(),
      requires_confirmation: (cart?.total || 0) * 1.05 + 30 > 2000,
    });
  };

  const handleConfirmOrder = async () => {
    if (!previewData) return;

    try {
      // In a real implementation, call place_order with confirmation_id
      await mcpClient.placeOrder(previewData.confirmation_id);
      setCart({ items: [], total: 0, item_count: 0 });
      setIsPreviewing(false);
      setPreviewData(null);
      alert('Order placed successfully!');
    } catch (error) {
      console.error('Failed to place order:', error);
      alert('Failed to place order. Please try again.');
    }
  };

  const handleDismissPreview = () => {
    setIsPreviewing(false);
    setPreviewData(null);
  };

  useEffect(() => {
    const handleDismiss = () => handleDismissPreview();
    window.addEventListener('dismiss-preview', handleDismiss);
    return () => window.removeEventListener('dismiss-preview', handleDismiss);
  }, []);

  if (!isAuthenticated) {
    return (
      <AuthModal
        isOpen={true}
        onClose={() => {}}
        mode={authMode}
        onModeChange={setAuthMode}
        formData={authForm}
        onFormChange={setAuthForm}
        onSubmit={authMode === 'login' ? handleLogin : handleRegister}
        error={authError}
        isLoading={isLoading}
      />
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 flex">
      {/* Sidebar on desktop */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:w-64 bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-700 z-40 flex flex-col">
        <div className="p-4 border-b border-gray-200 dark:border-gray-700">
          <h1 className="text-xl font-bold text-primary-600 dark:text-primary-400 flex items-center gap-2">
            <Sparkles className="w-6 h-6" />
            Twiggy Genie
          </h1>
        </div>

        <nav className="flex-1 p-4 space-y-2 overflow-y-auto">
          <div className="px-3 py-2">
            <p className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-2">Quick Actions</p>
            <button className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-sm text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <Shield className="w-4 h-4" />
              Guardrails Active
            </button>
          </div>

          {user && (
            <div className="pt-4 border-t border-gray-200 dark:border-gray-700">
              <p className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-2">Profile</p>
              <div className="space-y-1 text-sm">
                <p className="flex items-center gap-2 text-gray-700 dark:text-gray-300">
                  <User className="w-4 h-4" />
                  {user.username}
                </p>
                <p className="flex items-center gap-2 text-gray-700 dark:text-gray-300">
                  <Shield className="w-4 h-4" />
                  {getDietLabel(user.diet)}
                </p>
                {user.allergens.length > 0 && (
                  <p className="flex items-center gap-2 text-gray-700 dark:text-gray-300">
                    <Shield className="w-4 h-4" />
                    Allergens: {user.allergens.join(', ')}
                  </p>
                )}
                <p className="flex items-center gap-2 text-gray-700 dark:text-gray-300">
                  <Shield className="w-4 h-4" />
                  {user.city}
                </p>
              </div>
            </div>
          )}
        </nav>

        <div className="p-4 border-t border-gray-200 dark:border-gray-700">
          <button
            onClick={handleLogout}
            className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 text-sm text-gray-700 dark:text-gray-300 flex items-center gap-2"
          >
            <LogOut className="w-4 h-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 flex flex-col min-h-screen lg:ml-64">
        {/* Top bar */}
        <header className="lg:hidden fixed top-0 left-0 right-0 h-16 bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-700 z-50 flex items-center justify-between px-4">
          <button
            onClick={() => setShowMobileMenu(true)}
            className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
            aria-label="Open menu"
          >
            <Menu className="w-6 h-6" />
          </button>
          <h1 className="text-lg font-bold text-primary-600 dark:text-primary-400 flex items-center gap-2">
            <Sparkles className="w-5 h-5" />
            Twiggy Genie
          </h1>
          <div className="w-10" />
        </header>

        {/* Chat area */}
        <div className="flex-1 flex flex-col pt-16 lg:pt-0">
          <Chat
            mcpToken={token || ''}
            onCartUpdate={setCart}
            onShowPreview={handlePreviewOrder}
            onHidePreview={handleDismissPreview}
          />
        </div>
      </main>

      {/* Cart Panel */}
      {showCart && (
        <CartPanel
          cart={cart}
          onUpdateQuantity={handleUpdateQuantity}
          onRemoveItem={handleRemoveItem}
          onClearCart={handleClearCart}
          onPreviewOrder={handlePreviewOrder}
          isPreviewing={isPreviewing}
          previewData={previewData}
        />
      )}

      {/* Cart Toggle Button (mobile) */}
      <button
        onClick={() => setShowCart(!showCart)}
        className={cn(
          'fixed bottom-6 right-6 z-40 p-3 rounded-full bg-primary-600 text-white shadow-lg hover:bg-primary-700 transition-colors',
          'lg:hidden'
        )}
        aria-label={showCart ? 'Close cart' : 'Open cart'}
      >
        <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
        </svg>
        {cart && cart.item_count > 0 && (
          <span className="absolute -top-1 -right-1 bg-red-500 text-white text-xs w-5 h-5 rounded-full flex items-center justify-center">
            {cart.item_count > 9 ? '9+' : cart.item_count}
          </span>
        )}
      </button>

      {/* Mobile Menu */}
      {showMobileMenu && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setShowMobileMenu(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-white dark:bg-gray-900 shadow-xl">
            <div className="p-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
              <h2 className="text-lg font-semibold">Menu</h2>
              <button onClick={() => setShowMobileMenu(false)} className="p-2">
                <X className="w-6 h-6" />
              </button>
            </div>
            <nav className="p-4 space-y-2">
              <button
                onClick={() => { setShowCart(true); setShowMobileMenu(false); }}
                className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 flex items-center gap-2"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z" />
                </svg>
                Cart ({cart?.item_count || 0})
              </button>
              <button onClick={handleLogout} className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 flex items-center gap-2 text-red-600">
                <LogOut className="w-5 h-5" />
                Sign Out
              </button>
            </nav>
          </aside>
        </div>
      )}

      {/* Auth Modal */}
      {showAuth && (
        <AuthModal
          isOpen={showAuth}
          onClose={() => setShowAuth(false)}
          mode={authMode}
          onModeChange={setAuthMode}
          formData={authForm}
          onFormChange={setAuthForm}
          onSubmit={authMode === 'login' ? handleLogin : handleRegister}
          error={authError}
          isLoading={isLoading}
        />
      )}
    </div>
  );
}

function AuthModal({
  isOpen,
  onClose,
  mode,
  onModeChange,
  formData,
  onFormChange,
  onSubmit,
  error,
  isLoading,
}: {
  isOpen: boolean;
  onClose: () => void;
  mode: 'login' | 'register';
  onModeChange: (mode: 'login' | 'register') => void;
  formData: any;
  onFormChange: (data: any) => void;
  onSubmit: (e: React.FormEvent) => void;
  error: string;
  isLoading: boolean;
}) {
  if (!isOpen) return null;

  const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'egg', 'soy', 'gluten', 'shellfish', 'fish', 'sesame'];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white dark:bg-gray-900 rounded-2xl w-full max-w-md p-6 shadow-xl">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold">{mode === 'login' ? 'Welcome Back' : 'Create Account'}</h2>
          <button onClick={onClose} className="p-2 hover:bg-gray-100 dark:hover:bg-gray-800 rounded-lg">
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-400 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={onSubmit} className="space-y-4">
          {mode === 'register' && (
            <>
              <div>
                <label className="block text-sm font-medium mb-1">Username</label>
                <input
                  type="text"
                  value={formData.username}
                  onChange={(e) => onFormChange({ ...formData, username: e.target.value })}
                  className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  required
                />
              </div>
            </>
          )}

          <div>
            <label className="block text-sm font-medium mb-1">Email</label>
            <input
              type="email"
              value={formData.email}
              onChange={(e) => onFormChange({ ...formData, email: e.target.value })}
              className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Password</label>
            <input
              type="password"
              value={formData.password}
              onChange={(e) => onFormChange({ ...formData, password: e.target.value })}
              className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
              required
              minLength={8}
            />
          </div>

          {mode === 'register' && (
            <div>
              <label className="block text-sm font-medium mb-1">Confirm Password</label>
              <input
                type="password"
                value={formData.password_confirm}
                onChange={(e) => onFormChange({ ...formData, password_confirm: e.target.value })}
                className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                required
              />
            </div>
          )}

          {mode === 'register' && (
            <>
              <div>
                <label className="block text-sm font-medium mb-1">Diet</label>
                <select
                  value={formData.diet}
                  onChange={(e) => onFormChange({ ...formData, diet: e.target.value })}
                  className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="veg">🥗 Vegetarian</option>
                  <option value="jain">🙏 Jain</option>
                  <option value="eggetarian">🥚 Eggetarian</option>
                  <option value="nonveg">🍗 Non-Vegetarian</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Allergens</label>
                <div className="flex flex-wrap gap-2">
                  {ALLERGENS.map((allergen) => (
                    <label key={allergen} className="inline-flex items-center gap-1 px-3 py-1 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg cursor-pointer">
                      <input
                        type="checkbox"
                        checked={formData.allergens.includes(allergen)}
                        onChange={(e) => onFormChange({
                          ...formData,
                          allergens: e.target.checked
                            ? [...formData.allergens, allergen]
                            : formData.allergens.filter((a: string) => a !== allergen)
                        })}
                        className="rounded border-gray-300 text-primary-600 focus:ring-primary-500"
                      />
                      <span className="text-sm capitalize">{allergen.replace('_', ' ')}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">City</label>
                <select
                  value={formData.city}
                  onChange={(e) => onFormChange({ ...formData, city: e.target.value })}
                  className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="Bengaluru">Bengaluru</option>
                  <option value="Mumbai">Mumbai</option>
                  <option value="Delhi">Delhi</option>
                  <option value="Hyderabad">Hyderabad</option>
                  <option value="Chennai">Chennai</option>
                  <option value="Pune">Pune</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Address</label>
                <textarea
                  value={formData.address}
                  onChange={(e) => onFormChange({ ...formData, address: e.target.value })}
                  className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  rows={2}
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Default Budget (₹)</label>
                <input
                  type="number"
                  value={formData.default_budget}
                  onChange={(e) => onFormChange({ ...formData, default_budget: parseInt(e.target.value) || 0 })}
                  className="w-full px-3 py-2 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  min="100"
                />
              </div>
            </>
          )}

          <button
            type="submit"
            disabled={isLoading}
            className="w-full bg-primary-600 hover:bg-primary-700 text-white py-3 px-4 rounded-lg font-medium transition-colors disabled:opacity-50"
          >
            {isLoading ? 'Please wait...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <p className="mt-4 text-center text-sm text-gray-600 dark:text-gray-400">
          {mode === 'login' ? "Don't have an account?" : 'Already have an account?'}
          <button
            onClick={() => onModeChange(mode === 'login' ? 'register' : 'login')}
            className="ml-2 text-primary-600 hover:text-primary-700 font-medium"
          >
            {mode === 'login' ? 'Sign Up' : 'Sign In'}
          </button>
        </p>
      </div>
    </div>
  );
}

function getDietLabel(diet: string): string {
  const labels: Record<string, string> = {
    veg: '🥗 Vegetarian',
    jain: '🙏 Jain',
    eggetarian: '🥚 Eggetarian',
    nonveg: '🍗 Non-Vegetarian',
  };
  return labels[diet] || diet;
}