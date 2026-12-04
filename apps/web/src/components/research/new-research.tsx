"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BookOpenCheck,
  Layers3,
  Loader2,
  Sparkles,
} from "lucide-react";
import { z } from "zod";
import { researchApi } from "@/lib/research-api";
import { Button } from "@/components/ui/button";
import { CompanyPicker } from "./company-picker";
import {
  WorkerAvailability,
  useResearchAvailability,
} from "./worker-availability";
const suggestions = [
  {
    label: "Understand the business",
    question:
      "Analyze Apple's annual revenue, profitability and cash flow over the last three fiscal years.",
    tickers: ["AAPL"],
  },
  {
    label: "Follow the disclosures",
    question:
      "Summarize Microsoft's major risks disclosed in its latest annual report, with supporting evidence.",
    tickers: ["MSFT"],
  },
  {
    label: "Compare the fundamentals",
    question:
      "Compare Apple and Alphabet over three fiscal years. Explain revenue growth and operating margin stability.",
    tickers: ["AAPL", "GOOGL"],
  },
];
export function NewResearch() {
  const availability = useResearchAvailability();
  const [question, setQuestion] = useState(""),
    [tickers, setTickers] = useState<string[]>([]),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const router = useRouter();
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!availability.available || busy) return;
    setError("");
    const parsed = z
      .string()
      .trim()
      .min(10, "Add a little more detail to your research question.")
      .max(2000)
      .safeParse(question);
    if (!parsed.success) {
      setError(parsed.error.issues[0].message);
      return;
    }
    setBusy(true);
    try {
      const result = await researchApi.create(
        parsed.data,
        tickers,
        crypto.randomUUID(),
      );
      router.push(`/research/${result.session.id}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">EVIDENCE-LED INTELLIGENCE</span>
          <h1>A question worth investigating.</h1>
          <p>
            Turn company disclosures and financial statements into a research
            perspective.
          </p>
        </div>
        <span className="badge">
          <Sparkles size={13} />
          AI Research
        </span>
      </div>
      <WorkerAvailability availability={availability} />
      <div className="research-compose-grid">
        <section className="panel research-compose">
          <div className="research-compose-heading">
            <span className="research-symbol">
              <Sparkles size={23} />
            </span>
            <div>
              <h2>What would you like to understand?</h2>
              <p>
                Ask about financial trends, compare businesses, or investigate a
                disclosure.
              </p>
            </div>
          </div>
          <form onSubmit={submit}>
            <label className="sr-only" htmlFor="research-question">
              Research question
            </label>
            <textarea
              id="research-question"
              value={question}
              maxLength={2000}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="How has Microsoft's profitability changed, and what do its latest filings say about the risks ahead?"
            />
            <CompanyPicker selected={tickers} onChange={setTickers} />
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <div className="compose-footer">
              <small>SEC-covered US companies · Annual financial data</small>
              <Button disabled={busy || !availability.available} type="submit">
                {busy ? (
                  <Loader2 className="spin" size={16} />
                ) : (
                  <Sparkles size={16} />
                )}
                Start research
                <ArrowRight size={15} />
              </Button>
            </div>
          </form>
        </section>
        <aside className="research-principles">
          <span className="eyebrow">FROM QUESTION TO EVIDENCE</span>
          <h2>
            Research you
            <br />
            can look into.
          </h2>
          <div>
            <Layers3 size={20} />
            <strong>A visible process</strong>
            <p>
              Watch the plan, tool execution, retrieval and verification as they
              happen.
            </p>
          </div>
          <div>
            <BookOpenCheck size={20} />
            <strong>Sources within reach</strong>
            <p>
              Inspect original filing passages and the financial evidence behind
              each finding.
            </p>
          </div>
          <small>
            AI interpretations support your research. They do not replace
            reading the filings or professional advice.
          </small>
        </aside>
      </div>
      <section className="research-starters">
        <div className="section-heading">
          <h2>Start with a direction</h2>
          <span>Choose a prompt, then make it your own</span>
        </div>
        <div>
          {suggestions.map((s, i) => (
            <button
              key={s.label}
              onClick={() => {
                setQuestion(s.question);
                setTickers(s.tickers);
              }}
            >
              <span>0{i + 1}</span>
              <h3>{s.label}</h3>
              <p>{s.question}</p>
              <ArrowRight size={17} />
            </button>
          ))}
        </div>
      </section>
    </>
  );
}
