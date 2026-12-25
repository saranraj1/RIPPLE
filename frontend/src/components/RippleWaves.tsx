import React from "react";

export const RippleWaves: React.FC = () => (
  <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
    {/* Subtle upper-right editorial sage & champagne topographic wave */}
    <svg
      className="absolute -right-24 -top-16 h-[380px] w-[780px] opacity-45"
      viewBox="0 0 780 380"
      fill="none"
    >
      <defs>
        <linearGradient id="waveGradTop" x1="0%" y1="60%" x2="100%" y2="20%">
          <stop offset="0%" stopColor="#8AB870" stopOpacity="0" />
          <stop offset="45%" stopColor="#8AB870" stopOpacity="0.4" />
          <stop offset="72%" stopColor="#EAD8B7" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#E6A44C" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 13 }).map((_, i) => {
        const yOff = i * 9;
        return (
          <path
            key={i}
            d={`M-40 ${250 + yOff * 0.4} C 160 ${140 + yOff}, 320 ${290 - yOff * 0.5}, 520 ${135 + yOff * 0.35} C 640 ${50 + yOff}, 740 ${110 + yOff * 0.5}, 820 ${40 + yOff * 0.6}`}
            stroke="url(#waveGradTop)"
            strokeWidth={i === 6 ? 1.5 : 0.75}
            opacity={0.14 + (i % 5) * 0.1}
          />
        );
      })}
    </svg>

    {/* Subtle lower-left warm ambient ripple wave */}
    <svg
      className="absolute -bottom-24 -left-24 h-[360px] w-[520px] opacity-35"
      viewBox="0 0 520 360"
      fill="none"
    >
      <defs>
        <linearGradient id="waveGradBot" x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#E6A44C" stopOpacity="0.45" />
          <stop offset="55%" stopColor="#8AB870" stopOpacity="0.25" />
          <stop offset="100%" stopColor="#070E0B" stopOpacity="0" />
        </linearGradient>
      </defs>
      {Array.from({ length: 10 }).map((_, i) => {
        const o = i * 10;
        return (
          <path
            key={i}
            d={`M-20 ${330 - o * 0.4} C 90 ${260 - o}, 160 ${190 + o * 0.3}, 280 ${120 - o * 0.3} C 350 ${80 + o * 0.2}, 420 ${20 + o * 0.3}, 500 ${-10 + o * 0.4}`}
            stroke="url(#waveGradBot)"
            strokeWidth={i === 4 ? 1.3 : 0.65}
            opacity={0.12 + (i % 4) * 0.1}
          />
        );
      })}
    </svg>
  </div>
);
