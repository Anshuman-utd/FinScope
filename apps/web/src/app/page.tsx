import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  Database,
  FileCheck2,
  Layers3,
  Search,
  ScanLine,
} from "lucide-react";
import { Brand } from "@/components/layout/brand";
import { Button } from "@/components/ui/button";
export default function Landing() {
  return (
    <div className="landing">
      <header className="landing-header">
        <Brand />
        <nav aria-label="Public navigation">
          <a href="#approach">The approach</a>
          <Link href="/login">Sign in</Link>
          <Button size="sm" asChild>
            <Link href="/signup">
              Get started
              <ArrowUpRight size={15} />
            </Link>
          </Button>
        </nav>
      </header>
      <main>
        <section className="landing-hero">
          <div className="hero-copy">
            <span className="hero-kicker">
              <span className="status-dot" /> FINANCIAL INTELLIGENCE, IN FOCUS
            </span>
            <h1>
              See the business.
              <br />
              <em>Beyond the ticker.</em>
            </h1>
            <p>
              A considered workspace for understanding public companies. Explore
              the financials, follow the evidence, and form your own view.
            </p>
            <div className="hero-actions">
              <Button asChild>
                <Link href="/signup">
                  Start your research
                  <ArrowRight size={17} />
                </Link>
              </Button>
              <Link href="/login" className="text-link">
                Open your workspace
                <ArrowUpRight size={16} />
              </Link>
            </div>
            <div className="hero-source">
              <Database size={14} />
              Built on public SEC EDGAR disclosures. Free to explore.
            </div>
          </div>
          <div
            className="landing-preview"
            aria-label="Product workflow preview without sample financial values"
          >
            <div className="preview-header">
              <ScanLine size={20} />
              <span>THE RESEARCH WORKSPACE</span>
              <span className="badge">Phase 02</span>
            </div>
            <div className="preview-search">
              <Search size={18} />
              <span>Start with a company you’re curious about</span>
            </div>
            <div className="preview-title">
              <span className="eyebrow">FROM FILING TO UNDERSTANDING</span>
              <h2>
                Every number has a story.
                <br />
                Start at the source.
              </h2>
            </div>
            <div className="evidence-flow">
              <div>
                <span>01</span>
                <strong>Company</strong>
                <small>Ticker · CIK · Exchange</small>
              </div>
              <ArrowRight size={17} />
              <div>
                <span>02</span>
                <strong>Financials</strong>
                <small>Annual · Normalized · Sourced</small>
              </div>
            </div>
            <div className="preview-row">
              <FileCheck2 size={20} />
              <div>
                <strong>Original SEC filings</strong>
                <small>Connected to the facts you’re exploring</small>
              </div>
              <ArrowUpRight size={17} />
            </div>
            <div className="preview-bottom">
              <span className="status-dot" />
              Evidence first. Perspective follows.
            </div>
          </div>
        </section>
        <section id="approach" className="landing-approach">
          <div className="section-intro">
            <span className="eyebrow">LESS NOISE. MORE UNDERSTANDING.</span>
            <h2>
              A research process
              <br />
              you can stand behind.
            </h2>
            <p>
              From the first search to the original filing, keep the important
              context close.
            </p>
          </div>
          <div className="feature-grid">
            {[
              {
                n: "01",
                icon: Search,
                title: "Find the business",
                text: "Search US public companies by name or ticker. Keep the businesses that matter to you in a personal watchlist.",
              },
              {
                n: "02",
                icon: Layers3,
                title: "Put the numbers in context",
                text: "Explore five years of annual revenue, earnings, cash flow, and calculated margins. Fiscal periods and missing data are clearly labeled.",
              },
              {
                n: "03",
                icon: FileCheck2,
                title: "Follow the evidence",
                text: "Inspect XBRL concepts, reporting periods, and calculation inputs. Open the original SEC filing when you need the full story.",
              },
            ].map(({ n, icon: Icon, title, text }) => (
              <article key={n}>
                <div>
                  <Icon size={23} />
                  <span>{n}</span>
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="landing-cta">
          <div>
            <span className="eyebrow">A FOUNDATION FOR DEEPER RESEARCH</span>
            <h2>
              Your perspective.
              <br />
              Grounded in evidence.
            </h2>
            <p>
              Use LangGraph-powered AI research and SEC filing RAG to build
              source-backed reports. New research is available when the worker
              is online; saved reports remain accessible.
            </p>
          </div>
          <Button asChild>
            <Link href="/signup">
              Create your workspace
              <ArrowRight size={17} />
            </Link>
          </Button>
        </section>
      </main>
      <footer className="landing-footer">
        <Brand />
        <p>Public data. Independent thinking.</p>
        <small>
          Source: SEC EDGAR. For research and education.
          <br />
          Not personalized investment advice.
        </small>
      </footer>
    </div>
  );
}
