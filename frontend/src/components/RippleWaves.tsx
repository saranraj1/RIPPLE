import React from "react";

export const RippleWaves: React.FC = () => (
  <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
    {/* Upper-right bioluminescent ripple wave */}
    <svg
      className="absolute -right-24 -top-16 h-[380px] w-[780px] opacity-65"
      viewBox="0 0 780 380"
      fill="none"
    >
      <defs>
        <linearGradient id="waveGradTop" x1="0%" y1="60%" x2="100%" y2="20%">
          <stop offset="0%" stopColor="#C6F94A" stopOpacity="0" />
          <stop offset="45%" stopColor="#8FD42A" stopOpacity="0.45" />
          <stop offset="72%" stopColor="#C6F94A" stopOpacity="0.85" />
          <stop offset="100%" stopColor="#1B4332" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 14 }).map((_, i) => {
        const yOff = i * 9;
        return (
          <path
            key={i}
            d={`M-40 ${250 + yOff * 0.4} C 160 ${140 + yOff}, 320 ${290 - yOff * 0.5}, 520 ${135 + yOff * 0.35} C 640 ${50 + yOff}, 740 ${110 + yOff * 0.5}, 820 ${40 + yOff * 0.6}`}
            stroke="url(#waveGradTop)"
            strokeWidth={i === 6 ? 1.8 : 0.85}
            opacity={0.18 + (i % 5) * 0.14}
          />
        );
      })}
    </svg>

    {/* Lower-left ambient ripple wave */}
    <svg
      className="absolute -bottom-24 -left-24 h-[360px] w-[520px] opacity-55"
      viewBox="0 0 520 360"
      fill="none"
    >
      <defs>
        <linearGradient id="waveGradBot" x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#C6F94A" stopOpacity="0.7" />
          <stop offset="55%" stopColor="#65A30D" stopOpacity="0.3" />
          <stop offset="100%" stopColor="#080C0B" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 11 }).map((_, i) => {
        const o = i * 10;
        return (
          <path
            key={i}
            d={`M-20 ${330 - o * 0.4} C 90 ${260 - o}, 160 ${190 + o * 0.3}, 280 ${120 - o * 0.3} C 350 ${80 + o * 0.2}, 420 ${20 + o * 0.3}, 500 ${-10 + o * 0.4}`}
            stroke="url(#waveGradBot)"
            strokeWidth={i === 4 ? 1.5 : 0.75}
            opacity={0.16 + (i % 4) * 0.14}
          />
        );
      })}
    </svg>
  </div>
);
