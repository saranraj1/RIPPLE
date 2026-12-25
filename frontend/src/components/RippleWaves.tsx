import React from "react";

/**
 * Signature upper-right sculptural ripple contour motif — warm chalk (#FAF7F2)
 * paired with subtle amber signal strands anchored in a quiet corner warmth.
 * Zero lower-left clutter behind the composer dock.
 */
export const RippleWaves: React.FC = () => (
  <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
    {/* Quiet upper-right corner atmospheric warmth (no rainbow/blob slop) */}
    <div
      className="absolute -right-32 -top-32 h-[540px] w-[760px]"
      style={{
        background:
          "radial-gradient(ellipse at 70% 25%, rgba(232, 154, 60, 0.11) 0%, rgba(232, 154, 60, 0.03) 42%, rgba(12, 12, 11, 0) 72%)",
      }}
    />

    <svg
      className="absolute -right-16 -top-8 h-[390px] w-[820px] sm:w-[920px]"
      viewBox="0 0 920 390"
      fill="none"
      style={{
        maskImage:
          "linear-gradient(to left, rgba(0,0,0,0.95) 0%, rgba(0,0,0,0.6) 52%, rgba(0,0,0,0) 100%)",
        WebkitMaskImage:
          "linear-gradient(to left, rgba(0,0,0,0.95) 0%, rgba(0,0,0,0.6) 52%, rgba(0,0,0,0) 100%)",
      }}
    >
      {Array.from({ length: 15 }).map((_, i) => {
        const yOff = i * 9.5;
        const isAmberHero = i === 6;
        const isAmberEcho = i === 4 || i === 8;
        const stroke = isAmberHero || isAmberEcho ? "#E89A3C" : "#FAF7F2";
        const strokeWidth = isAmberHero ? 1.65 : isAmberEcho ? 1.1 : 0.75;
        const strokeOpacity = isAmberHero
          ? 0.42
          : isAmberEcho
          ? 0.2
          : 0.055 + (i % 4) * 0.028;
        return (
          <path
            key={i}
            d={`M-30 ${265 + yOff * 0.42} C 190 ${140 + yOff}, 370 ${305 - yOff * 0.46}, 600 ${136 + yOff * 0.34} C 745 ${42 + yOff}, 850 ${112 + yOff * 0.46}, 960 ${32 + yOff * 0.54}`}
            stroke={stroke}
            strokeWidth={strokeWidth}
            strokeOpacity={strokeOpacity}
          />
        );
      })}
    </svg>
  </div>
);
