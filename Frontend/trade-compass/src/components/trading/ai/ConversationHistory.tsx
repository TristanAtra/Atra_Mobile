import { formatDistanceToNow } from "date-fns";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { ConversationSummary } from "@/types/ai";

interface ConversationHistoryProps {
  conversations: ConversationSummary[];
  currentId: string | null;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
}

export function ConversationHistory({
  conversations,
  currentId,
  onSelect,
  onDelete,
}: ConversationHistoryProps) {
  if (conversations.length === 0) {
    return (
      <p className="px-3 py-4 text-center text-xs text-muted-foreground">No conversations yet.</p>
    );
  }

  return (
    <ScrollArea className="max-h-[320px]">
      <div className="space-y-0.5 p-1">
        {conversations.map((conv) => (
          <button
            key={conv.id}
            type="button"
            onClick={() => onSelect(conv.id)}
            className={cn(
              "group flex w-full items-start gap-2 rounded-md px-2.5 py-2 text-left transition-colors hover:bg-muted/60",
              conv.id === currentId && "bg-primary/10",
            )}
          >
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-foreground">{conv.title}</p>
              <div className="mt-0.5 flex items-center gap-1.5">
                {conv.symbol && (
                  <span className="rounded bg-muted px-1 py-0.5 font-mono text-[10px] text-muted-foreground">
                    {conv.symbol}
                  </span>
                )}
                <span className="text-[10px] text-muted-foreground/70">
                  {formatDistanceToNow(new Date(conv.updated_at), { addSuffix: true })}
                </span>
              </div>
            </div>
            <Button
              variant="ghost"
              size="sm"
              className="h-6 w-6 shrink-0 p-0 opacity-0 transition-opacity group-hover:opacity-100"
              onClick={(e) => {
                e.stopPropagation();
                onDelete(conv.id);
              }}
              title="Delete conversation"
              aria-label="Delete conversation"
            >
              <Trash2 className="h-3 w-3 text-muted-foreground" />
            </Button>
          </button>
        ))}
      </div>
    </ScrollArea>
  );
}
