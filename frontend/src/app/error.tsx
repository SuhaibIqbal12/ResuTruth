"use client";
import { ErrorState } from "@/components/ui";
export default function Error({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main id="main" className="container coming-soon">
      <ErrorState message="This page could not be loaded." onRetry={reset} />
    </main>
  );
}
