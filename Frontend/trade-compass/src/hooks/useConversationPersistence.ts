import { useCallback, useRef, useState } from "react";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type {
  AgentModelMode,
  ConversationDetail,
  ConversationSummary,
  ChatMessage,
  PersistedMessage,
} from "@/types/ai";

/** Convert a PersistedMessage from the API into a ChatMessage for the UI. */
export function toClientMessage(pm: PersistedMessage): ChatMessage {
  return {
    id: pm.id,
    role: pm.role,
    content: pm.content,
    timestamp: new Date(pm.created_at).getTime(),
    messageType: pm.message_type,
    toolCalls: pm.tool_calls ?? undefined,
    backtestResults: pm.backtest_results ?? undefined,
    iterations: pm.iterations ?? undefined,
    logId: pm.log_id,
  };
}

interface UseConversationPersistenceReturn {
  conversationId: string | null;
  sequence: number;
  nextSequence: () => number;
  setConversationId: (id: string | null) => void;
  resetSequence: () => void;
  createConversation: (
    title: string,
    symbol: string,
    timeframe: string,
    modelMode: AgentModelMode,
  ) => Promise<string>;
  saveMessage: (conversationId: string, msg: ChatMessage, seq: number) => void;
  fetchLatestConversation: () => Promise<ConversationDetail | null>;
  fetchConversations: () => Promise<ConversationSummary[]>;
  loadConversation: (id: string) => Promise<ConversationDetail>;
  deleteConversation: (id: string) => Promise<void>;
  updateConversationTitle: (id: string, title: string) => void;
}

export function useConversationPersistence(): UseConversationPersistenceReturn {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const sequenceRef = useRef(0);

  const nextSequence = useCallback((): number => {
    sequenceRef.current += 1;
    return sequenceRef.current;
  }, []);

  const resetSequence = useCallback(() => {
    sequenceRef.current = 0;
  }, []);

  const createConversation = useCallback(
    async (
      title: string,
      symbol: string,
      timeframe: string,
      modelMode: AgentModelMode,
    ): Promise<string> => {
      const response = await authFetch("/ai/conversations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          symbol,
          timeframe,
          model_mode: modelMode,
        }),
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(err?.detail ?? "Failed to create conversation");
      }

      const data: ConversationSummary = await response.json();
      setConversationId(data.id);
      return data.id;
    },
    [],
  );

  const saveMessage = useCallback((convId: string, msg: ChatMessage, seq: number): void => {
    // Fire-and-forget — don't block the UI on persistence
    const payload: Record<string, unknown> = {
      role: msg.role,
      content: msg.content,
      message_type: msg.messageType ?? "chat",
      sequence: seq,
    };
    if (msg.toolCalls) payload.tool_calls = msg.toolCalls;
    if (msg.backtestResults) payload.backtest_results = msg.backtestResults;
    if (msg.iterations != null) payload.iterations = msg.iterations;
    if (msg.logId) payload.log_id = msg.logId;

    authFetch(`/ai/conversations/${convId}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch((err: unknown) => {
      logger.warn(
        "Failed to persist message (seq=%d, conv=%s):",
        seq,
        convId,
        err instanceof Error ? err.message : String(err),
      );
    });
  }, []);

  const fetchLatestConversation = useCallback(async (): Promise<ConversationDetail | null> => {
    try {
      const listResp = await authFetch("/ai/conversations");
      if (!listResp.ok) return null;

      const conversations: ConversationSummary[] = await listResp.json();
      if (conversations.length === 0) return null;

      const latest = conversations[0];
      const detailResp = await authFetch(`/ai/conversations/${latest.id}`);
      if (!detailResp.ok) return null;

      const detail: ConversationDetail = await detailResp.json();
      setConversationId(detail.id);
      sequenceRef.current = detail.messages.length;
      return detail;
    } catch (err: unknown) {
      logger.warn(
        "Failed to fetch latest conversation:",
        err instanceof Error ? err.message : String(err),
      );
      return null;
    }
  }, []);

  const fetchConversations = useCallback(async (): Promise<ConversationSummary[]> => {
    try {
      const response = await authFetch("/ai/conversations");
      if (!response.ok) return [];
      return await response.json();
    } catch (err: unknown) {
      logger.warn(
        "Failed to fetch conversations:",
        err instanceof Error ? err.message : String(err),
      );
      return [];
    }
  }, []);

  const loadConversation = useCallback(async (id: string): Promise<ConversationDetail> => {
    const response = await authFetch(`/ai/conversations/${id}`);
    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(err?.detail ?? "Failed to load conversation");
    }

    const detail: ConversationDetail = await response.json();
    setConversationId(detail.id);
    sequenceRef.current = detail.messages.length;
    return detail;
  }, []);

  const deleteConversation = useCallback(
    async (id: string): Promise<void> => {
      const response = await authFetch(`/ai/conversations/${id}`, { method: "DELETE" });
      if (!response.ok && response.status !== 204) {
        const err = await response.json().catch(() => ({ detail: response.statusText }));
        throw new Error(err?.detail ?? "Failed to delete conversation");
      }
      // If we deleted the current conversation, clear the id
      if (id === conversationId) {
        setConversationId(null);
        sequenceRef.current = 0;
      }
    },
    [conversationId],
  );

  const updateConversationTitle = useCallback((id: string, title: string): void => {
    // Fire-and-forget title update — reuse the save pattern
    authFetch(`/ai/conversations/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    }).catch((err: unknown) => {
      logger.warn(
        "Failed to update conversation title (conv=%s):",
        id,
        err instanceof Error ? err.message : String(err),
      );
    });
  }, []);

  return {
    conversationId,
    sequence: sequenceRef.current,
    nextSequence,
    setConversationId,
    resetSequence,
    createConversation,
    saveMessage,
    fetchLatestConversation,
    fetchConversations,
    loadConversation,
    deleteConversation,
    updateConversationTitle,
  };
}
