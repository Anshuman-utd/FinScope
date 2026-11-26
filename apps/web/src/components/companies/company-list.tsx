import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { Company } from "@/types/api";
import { WatchlistAction } from "./watchlist-action";
export function CompanyList({ companies }: { companies: Company[] }) {
  return (
    <div className="company-list">
      {companies.map((c) => (
        <div className="company-row" key={c.id}>
          <Link
            className="company-link"
            href={`/companies/${encodeURIComponent(c.ticker)}`}
          >
            <span className="company-monogram">{c.ticker.slice(0, 2)}</span>
            <div>
              <strong>{c.name}</strong>
              <span>
                {c.ticker} <i /> {c.exchange || "Exchange unavailable"}
              </span>
            </div>
            <ArrowUpRight size={17} />
          </Link>
          <WatchlistAction companyId={c.id} compact />
        </div>
      ))}
    </div>
  );
}
