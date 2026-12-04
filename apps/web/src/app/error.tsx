"use client";
import { ErrorState } from "@/components/ui/states";
export default function ErrorPage({
  reset,
}: {
  error: Error;
  reset: () => void;
}) {
  return (
    <main className="standalone-error">
      <ErrorState
        error={
          new Error(
            "The workspace is temporarily unavailable or starting up. Your saved data is preserved. Please try again shortly.",
          )
        }
        retry={reset}
      />
    </main>
  );
}
