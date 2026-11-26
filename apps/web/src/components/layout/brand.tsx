import Link from "next/link";
import { ScanLine } from "lucide-react";
export function Brand({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="brand" aria-label="FinScope home">
      <span className="brand-mark">
        <ScanLine size={22} strokeWidth={2.2} />
      </span>
      FinScope<span className="brand-dot">.</span>
    </Link>
  );
}
