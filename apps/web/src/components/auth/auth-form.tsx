"use client";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Loader2,
  Check,
  ArrowUpRight,
} from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Brand } from "@/components/layout/brand";
const schema = z.object({
  name: z.string().max(100).optional(),
  email: z.email("Enter a valid email address"),
  password: z
    .string()
    .min(1, "Enter your password")
    .max(128, "Use 128 characters or fewer"),
});
type FormValues = z.infer<typeof schema>;
export function AuthForm({ signup = false }: { signup?: boolean }) {
  const router = useRouter();
  const [show, setShow] = useState(false),
    [error, setError] = useState("");
  const {
    register,
    handleSubmit,
    setError: fieldError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });
  async function submit(values: FormValues) {
    setError("");
    if (signup && !values.name?.trim()) {
      fieldError("name", { message: "Enter your name" });
      return;
    }
    if (signup && values.password.length < 12) {
      fieldError("password", { message: "Use at least 12 characters" });
      return;
    }
    try {
      if (signup) await api.register({ ...values, name: values.name!.trim() });
      else await api.login(values);
      router.replace("/dashboard");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <div className="auth-page">
      <section className="auth-story">
        <Brand />
        <div>
          <span className="eyebrow">A CLEARER PERSPECTIVE</span>
          <h1>
            Good research
            <br />
            starts with
            <br />
            <em>good evidence.</em>
          </h1>
          <p>
            Get beyond the headlines. Explore the financials, trace the source,
            and build your own perspective.
          </p>
          <ul>
            {[
              "Annual financials, normalized with care",
              "Every number connected to its source",
              "Your companies, in one workspace",
            ].map((t) => (
              <li key={t}>
                <Check size={16} />
                {t}
              </li>
            ))}
          </ul>
        </div>
        <small>
          Built on public SEC EDGAR disclosures.
          <br />
          Designed for independent research.
        </small>
      </section>
      <section className="auth-form-side">
        <Link className="back-link" href="/">
          Back to FinScope <ArrowUpRight size={15} />
        </Link>
        <div className="auth-form-wrap">
          <span className="eyebrow">YOUR RESEARCH WORKSPACE</span>
          <h2>{signup ? "Start with a clear view." : "Welcome back."}</h2>
          <p>
            {signup
              ? "Create an account to put company fundamentals in focus."
              : "Sign in to pick up your research."}
          </p>
          <form onSubmit={handleSubmit(submit)} noValidate>
            {signup && (
              <div className="field">
                <label htmlFor="name">Full name</label>
                <input
                  id="name"
                  autoComplete="name"
                  placeholder="Your name"
                  aria-invalid={!!errors.name}
                  {...register("name")}
                />
                {errors.name && (
                  <small role="alert">{errors.name.message}</small>
                )}
              </div>
            )}
            <div className="field">
              <label htmlFor="email">Email address</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                aria-invalid={!!errors.email}
                {...register("email")}
              />
              {errors.email && (
                <small role="alert">{errors.email.message}</small>
              )}
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <div className="password-input">
                <input
                  id="password"
                  type={show ? "text" : "password"}
                  autoComplete={signup ? "new-password" : "current-password"}
                  placeholder={
                    signup ? "At least 12 characters" : "Your password"
                  }
                  aria-invalid={!!errors.password}
                  {...register("password")}
                />
                <button
                  type="button"
                  aria-label={show ? "Hide password" : "Show password"}
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              {errors.password && (
                <small role="alert">{errors.password.message}</small>
              )}
            </div>
            {error && (
              <div className="form-error" role="alert">
                {error}
              </div>
            )}
            <Button
              disabled={isSubmitting}
              type="submit"
              className="auth-submit"
            >
              {isSubmitting ? <Loader2 className="spin" size={18} /> : null}
              {signup ? "Create your account" : "Sign in"}
              <ArrowRight size={17} />
            </Button>
          </form>
          <p className="auth-switch">
            {signup ? "Already have an account?" : "New to FinScope?"}{" "}
            <Link href={signup ? "/login" : "/signup"}>
              {signup ? "Sign in" : "Create an account"}
            </Link>
          </p>
          <p className="auth-disclaimer">
            For financial research and education.
            <br />
            FinScope does not provide personalized investment advice.
          </p>
        </div>
      </section>
    </div>
  );
}
