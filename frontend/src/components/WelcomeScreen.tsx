import React, { Suspense, useEffect, useRef, useState } from "react";
import { ArrowRight, Scale, ShieldCheck, X, Zap } from "lucide-react";

const WelcomeScene3D = React.lazy(() => import("./WelcomeScene3D"));

interface Props {
  onEnterDemo: () => void;
  onStartOnboarding: () => void;
  onClose?: () => void;
}

export const WelcomeScreen: React.FC<Props> = ({ onEnterDemo, onStartOnboarding, onClose }) => {
  const exitingRef = useRef(false);
  const exitTimerRef = useRef<number | null>(null);
  const onCloseRef = useRef(onClose);
  const onEnterDemoRef = useRef(onEnterDemo);
  useEffect(() => {
    onCloseRef.current = onClose;
    onEnterDemoRef.current = onEnterDemo;
  }, [onClose, onEnterDemo]);
  const [exiting, setExiting] = useState(false);

  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
      if (exitTimerRef.current !== null) {
        window.clearTimeout(exitTimerRef.current);
        exitTimerRef.current = null;
      }
    };
  }, []);

  const triggerExitRef = useRef<(cb: () => void) => void>(() => {});

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        triggerExitRef.current(onCloseRef.current ?? onEnterDemoRef.current);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const triggerExit = (cb: () => void) => {
    if (exitingRef.current) return;
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      cb();
      return;
    }
    exitingRef.current = true;
    setExiting(true);
    exitTimerRef.current = window.setTimeout(() => {
      exitTimerRef.current = null;
      cb();
    }, 480);
  };
  triggerExitRef.current = triggerExit;

  return (
    <div
      className={`fixed inset-0 z-50 overflow-y-auto bg-[#111110] text-ink transition-opacity duration-500 ${
        exiting ? "pointer-events-none opacity-0" : "opacity-100"
      }`}
      role="dialog"
      aria-modal="true"
      aria-label="Welcome to RIPPLE"
    >
      {onClose && (
        <button
          type="button"
          onClick={() => triggerExit(onClose)}
          aria-label="Close welcome dialog"
          className="fixed right-4 top-4 z-50 flex h-10 w-10 items-center justify-center rounded-lg bg-surface text-ink-muted transition hover:bg-surface-inner hover:text-ink"
        >
          <X className="h-4 w-4" />
        </button>
      )}

      <div
        className={`relative z-10 mx-auto flex w-full max-w-4xl flex-col items-center gap-12 px-4 py-5 transition-transform duration-500 sm:px-8 sm:py-6 ${
          exiting ? "scale-[1.03]" : "scale-100"
        }`}
      >
        {/* Above the fold: Hero + Centerpiece + Real Tanglish Moment + CTAs */}
        <div className="flex min-h-[90vh] w-full flex-col items-center justify-center gap-4">
          <header className="flex flex-col items-center text-center">
            <h1 className="font-display text-5xl font-extrabold tracking-tight text-ink sm:text-6xl">
              RIPPLE
            </h1>
            <p className="mt-1.5 max-w-xl text-sm font-medium leading-relaxed text-ink sm:text-base">
              Your day changes. Your workout and meals adapt together.
            </p>
          </header>

          {/* Interactive Three.js WebGL Centerpiece (South Indian steel tiffin bowl + hex dumbbell + steam + ripples) */}
          <section
            className="relative flex w-full max-w-[380px] flex-col items-center sm:max-w-[460px]"
            aria-label="Interactive 3D scene of a warm South Indian steel tiffin bowl with rising steam beside a resting dumbbell"
          >
            {/* Soft warm-amber ambient glow visible immediately while the lazy 3D scene compiles */}
            <div
              className="pointer-events-none absolute inset-0 rounded-full bg-[radial-gradient(ellipse_48%_42%_at_42%_54%,rgba(232,154,60,0.16),rgba(242,240,236,0.03)_55%,transparent_78%)]"
              aria-hidden="true"
            />
            <Suspense
              fallback={
                <div
                  className="h-[185px] w-full animate-pulse rounded-xl bg-transparent motion-reduce:animate-none sm:h-[215px]"
                  aria-hidden="true"
                />
              }
            >
              <WelcomeScene3D className="relative z-10 h-[185px] sm:h-[215px]" />
            </Suspense>
          </section>

          {/* Compact Problem + Real Tanglish Moment */}
          <section className="w-full max-w-xl space-y-4">
            <div className="rounded-xl border border-[#E89A3C]/25 bg-[#181816] px-5 py-4 text-left">
              <p className="text-xs font-medium text-[#E89A3C]">
                7:30 PM in a Chennai hostel. 5 hours of sleep. ₹70 left for dinner.
              </p>
              <div className="mt-3 space-y-2 text-sm leading-relaxed">
                <p className="text-ink-muted">
                  <span className="font-semibold text-ink">You:</span>{" "}
                  &ldquo;Slept 5h, legs sore, 30 min தான் இருக்கு, dinner ₹70 தான்.&rdquo;
                </p>
                <p className="text-ink-muted">
                  <span className="font-semibold text-[#E89A3C]">RIPPLE:</span>{" "}
                  &ldquo;No stress tonight. Lighter 30-min session, nourishing dinner inside ₹70.&rdquo;
                </p>
              </div>
            </div>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={() => triggerExit(onEnterDemo)}
                className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-lg bg-ember px-7 py-3 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover focus:outline-none focus:ring-2 focus:ring-ember/60 focus:ring-offset-2 focus:ring-offset-canvas"
              >
                <span>Try Arun&apos;s Demo</span>
                <ArrowRight className="h-4 w-4" />
              </button>

              <button
                type="button"
                onClick={() => triggerExit(onStartOnboarding)}
                className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-lg bg-surface-inner px-6 py-3 text-sm font-medium text-ink transition hover:bg-surface focus:outline-none focus:ring-2 focus:ring-ink/30"
              >
                Set up my own plan
              </button>
            </div>

            <p className="text-center text-xs text-ink-muted">
              Instant demo session · No account required · Scroll to read more
            </p>
          </section>
        </div>

        {/* Below the fold: Why Rigid Apps Fail, 3 Pillars, Is vs Is Not */}
        <section className="w-full space-y-8 pb-12" aria-labelledby="problem-heading">
          <div className="ripple-card rounded-2xl p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-wider text-ember">
              The problem we are solving
            </p>
            <h2 id="problem-heading" className="mt-2 font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl">
              Eating well and training right should not require a huge budget or a perfect day.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-ink-muted sm:text-base">
              Most fitness apps assume a textbook schedule, Western grocery prices, and unlimited energy. When you are a hostel or PG student living on ₹180 a day for food, one bad night of sleep, a packed evening, or a tight week leaves you skipping the day out of guilt. RIPPLE keeps your workout and meals linked so one small update adjusts both safely.
            </p>
          </div>

          {/* 3 Plain-Language Value Pillars */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-sage">
                <Zap className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  One update moves everything
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Change sleep, soreness, time, or budget. Both your workout and meals adjust together right away.
              </p>
            </article>

            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-ember">
                <ShieldCheck className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  You stay in control
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Speak in Tamil, English, or Tanglish. You review and approve every change before anything is saved.
              </p>
            </article>

            <article className="ripple-card rounded-xl p-4">
              <div className="mb-2 flex items-center gap-2 text-ink">
                <Scale className="h-4 w-4 shrink-0" />
                <h2 className="text-sm font-semibold text-ink">
                  Maximum nutrition per rupee
                </h2>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                Missing food details stay marked Unknown, never guessed as zero, with realistic ₹180/day meal plans.
              </p>
            </article>
          </div>

          <section className="ripple-card rounded-2xl p-5 sm:p-7">
            <h2 className="font-display text-lg font-bold text-ink sm:text-xl">
              Inside RIPPLE
            </h2>
            <p className="mt-1.5 text-xs leading-relaxed text-ink-muted sm:text-sm">
              Built for a phone screen at 7:30 PM — calm defaults, real hostel food, and 1-tap logging.
            </p>
            <div className="mt-4 overflow-hidden rounded-xl bg-rail">
              <img
                src="/mobile-showcase.jpg"
                alt="RIPPLE on mobile: welcome, living plan, train, nutrition, and profile"
                loading="lazy"
                className="w-full rounded-xl object-cover"
              />
            </div>
          </section>

          <div className="ripple-card rounded-2xl p-6 sm:p-8">
            <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              What makes it different
            </p>
            <h2 className="mt-2 font-display text-xl font-bold text-ink sm:text-2xl">
              What RIPPLE is, and what it is not
            </h2>
            <div className="mt-4 divide-y divide-hairline text-xs sm:text-sm">
              <div className="hidden grid-cols-2 gap-6 pb-2.5 sm:grid">
                <span className="font-semibold text-sage">What RIPPLE is</span>
                <span className="font-semibold text-ink-muted">What RIPPLE is not</span>
              </div>
              {(
                [
                  [
                    "A living daily planner that adapts your workout and meals together",
                    "A static logbook or a rigid chart that breaks after one busy day",
                  ],
                  [
                    "Maximum nutrition stretched from your real Indian rupee budget",
                    "Expensive imported meal plans built for Western grocery prices",
                  ],
                  [
                    "Safety-first planning that protects you when something hurts",
                    "A guessing chatbot that pushes risky workouts anyway",
                  ],
                  [
                    'Honest "Unknown" whenever food information is missing',
                    "A doctor, a diagnosis tool, or a source of fake deficiency claims",
                  ],
                ] as const
              ).map(([isText, isNotText], idx) => (
                <div key={idx} className="grid grid-cols-1 gap-2 py-3.5 sm:grid-cols-2 sm:gap-6">
                  <div>
                    <span className="mb-0.5 block text-[11px] font-semibold text-sage sm:hidden">
                      What RIPPLE is
                    </span>
                    <p className="text-ink">{isText}</p>
                  </div>
                  <div>
                    <span className="mb-0.5 block text-[11px] font-semibold text-ink-muted sm:hidden">
                      What RIPPLE is not
                    </span>
                    <p className="text-ink-muted">{isNotText}</p>
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-6 flex flex-col items-stretch justify-center gap-3 sm:flex-row sm:items-center">
              <button
                type="button"
                onClick={() => triggerExit(onEnterDemo)}
                className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-ember px-7 py-2.5 text-sm font-semibold text-[#140E05] transition hover:bg-ember-hover"
              >
                <span>See how Arun&apos;s day adapts</span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => triggerExit(onStartOnboarding)}
                className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg bg-surface-inner px-6 py-2.5 text-sm font-medium text-ink transition hover:bg-surface"
              >
                Build my own plan
              </button>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};
