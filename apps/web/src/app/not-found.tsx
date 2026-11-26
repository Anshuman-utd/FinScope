import Link from "next/link";
import { Button } from "@/components/ui/button";
export default function NotFound() {
  return (
    <main className="standalone-error">
      <h1>That page isn’t in view.</h1>
      <p>The address may have changed.</p>
      <Button asChild>
        <Link href="/dashboard">Back to workspace</Link>
      </Button>
    </main>
  );
}
