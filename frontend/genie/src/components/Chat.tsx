'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import { useChat } from 'ai/react';
import { cn, formatTime, generateId } from '@/lib/utils';
import { Send, Mic, MicOff, Loader2, Sparkles } from 'lucide-react';
import { ToolCallDisplay } from './ToolCallDisplay';
import type { Message, ToolCall } from '@/types';

interface ChatProps {
  mcpToken: string;
  onCartUpdate: (cart: any) => void;
  onShowPreview: (data: any) => void;
  onHidePreview: () => void;
}

export function Chat({
  mcpToken,
  onCartUpdate,
  onShowPreview,
  onHidePreview,
}: ChatProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const { append, status } = useChat({
    api: '/api/chat',
    body: { token: mcpToken },
    onFinish: (message) => {
      setIsTyping(false);
      // Handle tool calls from the assistant response
      if (message.tool_calls && message.tool_calls.length > 0) {
        const newToolCalls: ToolCall[] = message.tool_calls.map((tc: any) => ({
          id: tc.id || generateId(),
          name: tc.name,
          arguments: tc.arguments,
          status: 'pending' as const,
        }));
        setToolCalls(prev => [...prev, ...newToolCalls]);

        // Simulate tool execution and update cart/preview
        executeToolCalls(newToolCalls);
      }
    },
    onError: (error) => {
      console.error('Chat error:', error);
      setIsTyping(false);
      addMessage('assistant', 'Sorry, I encountered an error. Please try again.');
    },
  });

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const addMessage = (role: Message['role'], content: string, tool_calls?: ToolCall[]) => {
    const newMessage: Message = {
      id: generateId(),
      role,
      content,
      tool_calls,
      timestamp: new Date(),
    };
    setMessages(prev => [...prev, newMessage]);
  };

  const executeToolCalls = async (toolCalls: ToolCall[]) => {
    // In a real implementation, this would call the MCP server
    // For now, we'll simulate the tool execution
    for (const tc of toolCalls) {
      setToolCalls(prev => prev.map(t => t.id === tc.id ? { ...t, status: 'completed' as const } : t));

      // Simulate API call delay
      await new Promise(resolve => setTimeout(resolve, 500));

      // Mock results based on tool name
      let result: any = {};
      switch (tc.name) {
        case 'search_restaurants':
          result = { restaurants: [], count: 0 };
          break;
        case 'add_to_cart':
        case 'view_cart':
          result = { items: [], total: 0, item_count: 0 };
          onCartUpdate(result);
          break;
        case 'preview_order':
          result = { confirmation_id: 'conf_mock123', total: 350, requires_confirmation: false };
          onShowPreview(result);
          break;
      }

      setToolCalls(prev => prev.map(t => t.id === tc.id ? { ...t, status: 'completed' as const, result } : t));
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget as HTMLFormElement);
    const input = formData.get('message') as string;

    if (!input.trim()) return;

    addMessage('user', input);
    setIsTyping(true);
    append({ role: 'user', content: input });

    (e.currentTarget as HTMLFormElement).reset();
  };

  return (
    <div className="flex-1 flex flex-col min-h-0">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4" role="log" aria-live="polite">
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}

        {isTyping && (
          <div className="flex items-start gap-3 animate-slide-in">
            <div className="w-8 h-8 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center flex-shrink-0">
              <Sparkles className="w-4 h-4 text-primary-600 dark:text-primary-400" />
            </div>
            <div className="bg-gray-100 dark:bg-gray-800 rounded-2xl rounded-tl-sm px-4 py-3 max-w-[70%]">
              <div className="typing-indicator flex gap-1">
                <span className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full" />
                <span className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full" />
                <span className="w-2 h-2 bg-gray-400 dark:bg-gray-500 rounded-full" />
              </div>
            </div>
          </div>
        )}

        <ToolCallDisplay toolCalls={toolCalls} />

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="p-4 border-t border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900">
        <div className="flex items-end gap-2">
          <textarea
            ref={inputRef}
            name="message"
            placeholder="Type your message... (Shift+Enter for new line)"
            className="flex-1 min-h-[44px] max-h-32 px-4 py-2.5 bg-gray-100 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-2xl text-base resize-none focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
            rows={1}
            disabled={status === 'streaming'}
            aria-label="Chat input"
          />
          <button
            type="submit"
            disabled={status === 'streaming' || !inputRef.current?.value.trim()}
            className="p-2.5 bg-primary-600 hover:bg-primary-700 text-white rounded-2xl transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex-shrink-0"
            aria-label="Send message"
          >
            <Send className="w-5 h-5" />
          </button>
        </div>
        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1 text-center">
          Press Enter to send, Shift+Enter for new line
        </p>
      </form>
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === 'user';

  return (
    <div className={cn('flex gap-3 animate-slide-in', isUser && 'flex-row-reverse')}>
      {!isUser && (
        <div className="w-8 h-8 rounded-full bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center flex-shrink-0">
          <Sparkles className="w-4 h-4 text-primary-600 dark:text-primary-400" />
        </div>
      )}
      <div className={cn(
        'max-w-[75%] rounded-2xl px-4 py-3',
        isUser
          ? 'bg-primary-600 text-white rounded-br-sm'
          : 'bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-gray-100 rounded-bl-sm'
      )}>
        <p className="whitespace-pre-wrap">{message.content}</p>
        <span className={cn('text-xs mt-1 block', isUser ? 'text-primary-100' : 'text-gray-500 dark:text-gray-400')}>
          {formatTime(message.timestamp.toISOString())}
        </span>
      </div>
      {isUser && (
        <div className="w-8 h-8 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center flex-shrink-0">
          <span className="text-xs font-medium text-gray-600 dark:text-gray-300">U</span>
        </div>
      )}
    </div>
  );
}