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
            "The workspace is temporarily unavailable. Check that the API and database are running.",
          )
        }
        retry={reset}
      />
    </main>
  );
}
