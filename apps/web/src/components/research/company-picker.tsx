"use client";
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Search, X, Plus } from "lucide-react";
import { api } from "@/lib/api";
export function CompanyPicker({
  selected,
  onChange,
}: {
  selected: string[];
  onChange: (values: string[]) => void;
}) {
  const [input, setInput] = useState(""),
    [query, setQuery] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQuery(input.trim()), 300);
    return () => clearTimeout(timer);
  }, [input]);
  const results = useQuery({
    queryKey: ["research-companies", query],
    queryFn: () => api.search(query),
    enabled: query.length > 0 && selected.length < 3,
  });
  return (
    <div className="company-picker">
      <label htmlFor="company-selection">
        COMPANIES{" "}
        <span>Up to three · optional for natural-language research</span>
      </label>
      <div className="selected-companies">
        {selected.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => onChange(selected.filter((v) => v !== t))}
          >
            {t}
            <X size={13} />
            <span className="sr-only">Remove {t}</span>
          </button>
        ))}
      </div>
      {selected.length < 3 && (
        <div className="picker-search">
          <Search size={16} />
          <input
            id="company-selection"
            placeholder="Find a company by name or ticker"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
        </div>
      )}
      {input && (
        <div className="picker-results">
          {results.isPending ? (
            <p>Searching…</p>
          ) : results.error ? (
            <p role="alert">{results.error.message}</p>
          ) : !results.data?.items.length ? (
            <p>No matching companies</p>
          ) : (
            results.data.items
              .filter((c) => !selected.includes(c.ticker))
              .slice(0, 5)
              .map((c) => (
                <button
                  type="button"
                  key={c.id}
                  onClick={() => {
                    onChange([...selected, c.ticker]);
                    setInput("");
                  }}
                >
                  <strong>{c.ticker}</strong>
                  <span>{c.name}</span>
                  <Plus size={14} />
                </button>
              ))
          )}
        </div>
      )}
    </div>
  );
}
