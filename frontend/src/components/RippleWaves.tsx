import React from "react";

/**
 * Signature upper-right flowing contour motif — monochrome warm chalk (#F2F0EC)
 * fading softly into the #111110 graphite canvas. Echoes the RIPPLE logo mark
 * without green/gold gradients or lower-left clutter behind the composer dock.
 */
export const RippleWaves: React.FC = () => (
  <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
    <svg
      className="absolute -right-20 -top-12 h-[360px] w-[760px] opacity-60 sm:w-[860px]"
      viewBox="0 0 860 360"
      fill="none"
      style={{
        maskImage: "linear-gradient(to left, rgba(0,0,0,1) 0%, rgba(0,0,0,0.45) 55%, rgba(0,0,0,0) 100%)",
        WebkitMaskImage: "linear-gradient(to left, rgba(0,0,0,1) 0%, rgba(0,0,0,0.45) 55%, rgba(0,0,0,0) 100%)",
      }}
    >
      {Array.from({ length: 14 }).map((_, i) => {
        const yOff = i * 9;
        const isPrimary = i === 6;
        return (
          <path
            key={i}
            d={`M-40 ${245 + yOff * 0.42} C 180 ${135 + yOff}, 350 ${285 - yOff * 0.48}, 560 ${130 + yOff * 0.34} C 700 ${42 + yOff}, 810 ${108 + yOff * 0.48}, 900 ${36 + yOff * 0.55}`}
            stroke={isPrimary ? "#E89A3C" : "#F2F0EC"}
            strokeWidth={isPrimary ? 1.15 : 0.7}
            strokeOpacity={isPrimary ? 0.16 : 0.03 + (i % 4) * 0.018}
          />
        );
      })}
    </svg>
  </div>
);
