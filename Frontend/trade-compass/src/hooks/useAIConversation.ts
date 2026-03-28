import { useCallback, useEffect, useRef, useState } from "react";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type { AgentMessage, AgentResponse, ChatMessage } from "@/types/ai";
import type { UserProfile } from "@/types/userProfile";

async function postFeedback(logId: string, rating: boolean): Promise<void> {
  const response = await authFetch("/ai/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ log_id: logId, rating }),
  });
  if (!response.ok && response.status !== 204) {
    logger.warn("Feedback submission failed:", response.status);
  }
}

let messageCounter = 0;
function nextId(): string {
  messageCounter += 1;
  return `msg-${Date.now()}-${messageCounter}`;
}

async function callAgent(
  symbol: string,
  timeframe: string,
  goal: string,
  conversationHistory: AgentMessage[],
  userProfile: UserProfile | null,
): Promise<AgentResponse> {
  logger.log("=== AI AGENT REQUEST ===");
  logger.log("Symbol:", symbol, "Timeframe:", timeframe, "Goal:", goal.slice(0, 80));

  const response = await authFetch("/ai/agent", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      symbol,
      timeframe,
      goal,
      conversation_history: conversationHistory,
      user_profile: userProfile ?? undefined,
    }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: response.statusText }));
    const detail = errorData?.detail ?? `AI agent request failed (${response.status})`;
    throw new Error(detail);
  }

  const result: AgentResponse = await response.json();
  logger.log("=== AI AGENT RESULT ===");
  logger.log(
    "Iterations:",
    result.iterations,
    "Tools:",
    result.tool_calls_made.length,
    "Backtests:",
    result.backtest_results.length,
  );
  return result;
}

function toAgentHistory(messages: ChatMessage[]): AgentMessage[] {
  return messages.filter((m) => !m.isLoading).map((m) => ({ role: m.role, content: m.content }));
}

interface UseAIConversationReturn {
  messages: ChatMessage[];
  isLoading: boolean;
  error: Error | null;
  sendMessage: (goal: string) => Promise<void>;
  clearConversation: () => void;
  sendFeedback: (logId: string, rating: boolean) => void;
}

export function useAIConversation(
  symbol: string,
  timeframe: string,
  userProfile?: UserProfile | null,
): UseAIConversationReturn {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const abortRef = useRef<AbortController | null>(null);

  // Clear conversation when symbol or timeframe changes
  useEffect(() => {
    setMessages([]);
    setError(null);
    setIsLoading(false);
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, [symbol, timeframe]);

  const sendMessage = useCallback(
    async (goal: string) => {
      const trimmed = goal.trim();
      if (!trimmed || isLoading) return;

      setError(null);

      const userMsg: ChatMessage = {
        id: nextId(),
        role: "user",
        content: trimmed,
        timestamp: Date.now(),
      };

      const loadingMsg: ChatMessage = {
        id: nextId(),
        role: "assistant",
        content: "",
        timestamp: Date.now(),
        isLoading: true,
      };

      setMessages((prev) => [...prev, userMsg, loadingMsg]);
      setIsLoading(true);

      try {
        const history = toAgentHistory([...messages, userMsg]);
        const result = await callAgent(symbol, timeframe, trimmed, history, userProfile ?? null);

        const assistantMsg: ChatMessage = {
          id: nextId(),
          role: "assistant",
          content: result.response,
          timestamp: Date.now(),
          toolCalls: result.tool_calls_made.length > 0 ? result.tool_calls_made : undefined,
          backtestResults: result.backtest_results.length > 0 ? result.backtest_results : undefined,
          iterations: result.iterations,
          logId: result.log_id ?? undefined,
        };

        setMessages((prev) => prev.filter((m) => !m.isLoading).concat(assistantMsg));
      } catch (err) {
        const wrapped = err instanceof Error ? err : new Error(String(err));
        logger.warn("AI agent error:", wrapped.message);
        setError(wrapped);
        setMessages((prev) => prev.filter((m) => !m.isLoading));
      } finally {
        setIsLoading(false);
      }
    },
    [isLoading, messages, symbol, timeframe, userProfile],
  );

  const clearConversation = useCallback(() => {
    setMessages([]);
    setError(null);
    setIsLoading(false);
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, []);

  const sendFeedback = useCallback((logId: string, rating: boolean) => {
    postFeedback(logId, rating).catch((err: unknown) => {
      logger.warn("Feedback error:", err instanceof Error ? err.message : String(err));
    });
  }, []);

  return { messages, isLoading, error, sendMessage, clearConversation, sendFeedback };
}
