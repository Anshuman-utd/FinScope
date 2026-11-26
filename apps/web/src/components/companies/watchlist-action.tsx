"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, BookmarkCheck, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
export function WatchlistAction({
  companyId,
  compact = false,
}: {
  companyId: string;
  compact?: boolean;
}) {
  const client = useQueryClient(),
    list = useQuery({ queryKey: ["watchlist"], queryFn: api.watchlist });
  const saved = list.data?.some((c) => c.id === companyId) || false;
  const mutation = useMutation({
    mutationFn: () => (saved ? api.remove(companyId) : api.save(companyId)),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["watchlist"] });
      toast.success(saved ? "Removed from watchlist" : "Added to watchlist");
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <Button
      variant="outline"
      size={compact ? "icon" : "default"}
      disabled={mutation.isPending || !list.data}
      aria-label={saved ? "Remove from watchlist" : "Add to watchlist"}
      aria-pressed={saved}
      onClick={() => mutation.mutate()}
    >
      {mutation.isPending ? (
        <Loader2 size={17} className="spin" />
      ) : saved ? (
        <BookmarkCheck size={17} />
      ) : (
        <Bookmark size={17} />
      )}
      {!compact && (saved ? "Saved to watchlist" : "Add to watchlist")}
    </Button>
  );
}
