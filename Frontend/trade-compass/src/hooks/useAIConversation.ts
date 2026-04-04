import { useCallback, useEffect, useRef, useState } from "react";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type {
  AgentMessage,
  AgentModelMode,
  AgentResponse,
  ChatMessage,
  ConversationSummary,
} from "@/types/ai";
import type { FullAnalysisResponse } from "@/hooks/useFullAnalysis";
import type { UserProfile } from "@/types/userProfile";
import { useConversationPersistence, toClientMessage } from "@/hooks/useConversationPersistence";

const MODEL_MODE_STORAGE_KEY = "atra-ai-chat-model-mode";

function readStoredModelMode(): AgentModelMode {
  if (typeof window === "undefined") {
    return "standard";
  }
  try {
    const raw = localStorage.getItem(MODEL_MODE_STORAGE_KEY);
    if (raw === "standard" || raw === "reasoning") {
      return raw;
    }
  } catch {
    // ignore quota / private mode
  }
  return "standard";
}

function persistModelMode(mode: AgentModelMode): void {
  if (typeof window === "undefined") {
    return;
  }
  try {
    localStorage.setItem(MODEL_MODE_STORAGE_KEY, mode);
  } catch {
    // ignore
  }
}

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
  modelMode: AgentModelMode,
): Promise<AgentResponse> {
  logger.log("=== AI AGENT REQUEST ===");
  logger.log(
    "Symbol:",
    symbol,
    "Timeframe:",
    timeframe,
    "Model:",
    modelMode,
    "Goal:",
    goal.slice(0, 80),
  );

  const response = await authFetch("/ai/agent", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      symbol,
      timeframe,
      goal,
      conversation_history: conversationHistory,
      user_profile: userProfile ?? undefined,
      model_mode: modelMode,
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

/** Extract a short title from the user's first message (up to 50 chars, word-boundary). */
function deriveTitle(text: string): string {
  const trimmed = text.trim().slice(0, 50);
  const lastSpace = trimmed.lastIndexOf(" ");
  if (trimmed.length < 50) return trimmed;
  return lastSpace > 20 ? trimmed.slice(0, lastSpace) + "…" : trimmed + "…";
}

export interface UseAIConversationReturn {
  messages: ChatMessage[];
  isLoading: boolean;
  error: Error | null;
  modelMode: AgentModelMode;
  conversationId: string | null;
  conversations: ConversationSummary[];
  setModelMode: (mode: AgentModelMode) => void;
  sendMessage: (goal: string) => Promise<void>;
  clearConversation: () => void;
  sendFeedback: (logId: string, rating: boolean) => void;
  sendFullAnalysis: (result: FullAnalysisResponse) => void;
  loadConversation: (id: string) => Promise<void>;
  refreshConversations: () => Promise<void>;
  deleteConversation: (id: string) => Promise<void>;
}

export function useAIConversation(
  symbol: string,
  timeframe: string,
  userProfile?: UserProfile | null,
): UseAIConversationReturn {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [modelMode, setModelModeState] = useState<AgentModelMode>(readStoredModelMode);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);

  const abortRef = useRef<AbortController | null>(null);
  const hasRestoredRef = useRef(false);
  const isFirstAssistantRef = useRef(true);

  const persistence = useConversationPersistence();

  // --- Restore latest conversation on mount ---
  useEffect(() => {
    if (hasRestoredRef.current) return;
    hasRestoredRef.current = true;

    persistence.fetchLatestConversation().then((detail) => {
      if (detail && detail.messages.length > 0) {
        setMessages(detail.messages.map(toClientMessage));
        isFirstAssistantRef.current = false;
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setModelMode = useCallback((mode: AgentModelMode) => {
    setModelModeState(mode);
    persistModelMode(mode);
    setError(null);
    setIsLoading(false);
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, []);

  useEffect(() => {
    // Don't clear messages on symbol change — the AI chat is independent
    // Only abort any in-flight request
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      setIsLoading(false);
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
        // Ensure a conversation exists — use returned id to avoid stale state
        let convId = persistence.conversationId;
        if (!convId) {
          convId = await persistence.createConversation(
            deriveTitle(trimmed),
            symbol,
            timeframe,
            modelMode,
          );
          isFirstAssistantRef.current = true;
        }

        // Persist user message (fire-and-forget)
        const userSeq = persistence.nextSequence();
        persistence.saveMessage(convId, userMsg, userSeq);

        const history = toAgentHistory([...messages, userMsg]);
        const result = await callAgent(
          symbol,
          timeframe,
          trimmed,
          history,
          userProfile ?? null,
          modelMode,
        );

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

        // Persist assistant message (fire-and-forget)
        const assistantSeq = persistence.nextSequence();
        persistence.saveMessage(convId, assistantMsg, assistantSeq);

        // Auto-title: after first assistant response, update title from user's message
        if (isFirstAssistantRef.current) {
          isFirstAssistantRef.current = false;
          persistence.updateConversationTitle(convId, deriveTitle(trimmed));
        }
      } catch (err) {
        const wrapped = err instanceof Error ? err : new Error(String(err));
        logger.warn("AI agent error:", wrapped.message);
        setError(wrapped);
        setMessages((prev) => prev.filter((m) => !m.isLoading));
      } finally {
        setIsLoading(false);
      }
    },
    [isLoading, messages, symbol, timeframe, userProfile, modelMode, persistence],
  );

  const clearConversation = useCallback(() => {
    setMessages([]);
    setError(null);
    setIsLoading(false);
    persistence.setConversationId(null);
    persistence.resetSequence();
    isFirstAssistantRef.current = true;
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
  }, [persistence]);

  const sendFeedback = useCallback((logId: string, rating: boolean) => {
    postFeedback(logId, rating).catch((err: unknown) => {
      logger.warn("Feedback error:", err instanceof Error ? err.message : String(err));
    });
  }, []);

  const sendFullAnalysis = useCallback(
    (result: FullAnalysisResponse) => {
      const userMsg: ChatMessage = {
        id: nextId(),
        role: "user",
        content: `Run full analysis for ${result.symbol} (${result.timeframe})`,
        timestamp: Date.now(),
      };

      const assistantMsg: ChatMessage = {
        id: nextId(),
        role: "assistant",
        content: result.analysis,
        timestamp: Date.now(),
        messageType: "full_analysis",
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);

      // Persist both messages if we have a conversation
      const convId = persistence.conversationId;
      if (convId) {
        const userSeq = persistence.nextSequence();
        persistence.saveMessage(convId, userMsg, userSeq);
        const assistantSeq = persistence.nextSequence();
        persistence.saveMessage(convId, assistantMsg, assistantSeq);
      }
    },
    [persistence],
  );

  const loadConversation = useCallback(
    async (id: string) => {
      try {
        const detail = await persistence.loadConversation(id);
        setMessages(detail.messages.map(toClientMessage));
        setError(null);
        isFirstAssistantRef.current = false;
      } catch (err) {
        const wrapped = err instanceof Error ? err : new Error(String(err));
        logger.warn("Failed to load conversation:", wrapped.message);
        setError(wrapped);
      }
    },
    [persistence],
  );

  const refreshConversations = useCallback(async () => {
    const list = await persistence.fetchConversations();
    setConversations(list);
  }, [persistence]);

  const deleteConversation = useCallback(
    async (id: string) => {
      await persistence.deleteConversation(id);
      // Refresh the list after deletion
      const list = await persistence.fetchConversations();
      setConversations(list);
    },
    [persistence],
  );

  return {
    messages,
    isLoading,
    error,
    modelMode,
    conversationId: persistence.conversationId,
    conversations,
    setModelMode,
    sendMessage,
    clearConversation,
    sendFeedback,
    sendFullAnalysis,
    loadConversation,
    refreshConversations,
    deleteConversation,
  };
}
