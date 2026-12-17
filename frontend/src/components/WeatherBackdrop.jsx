import React from "react";

/**
 * Refined blue atmospheric sky & cloud backdrop:
 * - Deep maritime navy sky transitioning smoothly through cobalt/sky blue to airy ice-blue canvas
 * - Enhanced radial sky lighting & subtle lower-page atmospheric depth
 * - Multi-depth layered cloud banks and high-altitude cirrus wisps with gentle GPU drift
 */
export default function WeatherBackdrop() {
  return (
    <div
      aria-hidden="true"
      className="fixed inset-0 -z-10 overflow-hidden pointer-events-none select-none bg-[#eaf2fb]"
    >
      {/* Subtle full-page atmospheric blue depth */}
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse at 18% 78%, rgba(186, 230, 253, 0.45) 0%, rgba(234, 242, 251, 0) 55%), radial-gradient(ellipse at 85% 88%, rgba(125, 211, 252, 0.32) 0%, rgba(234, 242, 251, 0) 50%)",
        }}
      />

      {/* Deep navy-to-sky atmospheric dome */}
      <div
        className="absolute inset-x-0 top-0 h-[590px]"
        style={{
          background:
            "linear-gradient(180deg, #030b1a 0%, #071a36 22%, #0c315e 44%, #17548e 64%, #7dd3fc4d 84%, #eaf2fb 100%)",
        }}
      />

      {/* Enhanced upper-right sky-blue atmospheric lighting */}
      <div
        className="absolute -top-28 right-[4%] w-[840px] h-[580px] rounded-full opacity-60"
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(186, 230, 253, 0.36) 0%, rgba(56, 189, 248, 0.28) 34%, rgba(14, 165, 233, 0.1) 58%, rgba(4, 13, 29, 0) 78%)",
        }}
      />

      {/* Left cobalt-blue atmospheric glow */}
      <div
        className="absolute top-6 -left-[12%] w-[680px] h-[460px] rounded-full opacity-45"
        style={{
          background:
            "radial-gradient(circle, rgba(56, 189, 248, 0.34) 0%, rgba(12, 74, 110, 0.14) 48%, rgba(4, 13, 29, 0) 75%)",
        }}
      />

      {/* Subtle architectural radar/meridian grid in upper sky */}
      <div
        className="absolute inset-x-0 top-0 h-[360px] opacity-[0.075]"
        style={{
          backgroundImage:
            "linear-gradient(to right, rgba(186,230,253,0.5) 1px, transparent 1px), linear-gradient(to bottom, rgba(186,230,253,0.5) 1px, transparent 1px)",
          backgroundSize: "72px 72px",
          maskImage: "linear-gradient(180deg, rgba(0,0,0,0.85) 0%, transparent 100%)",
          WebkitMaskImage: "linear-gradient(180deg, rgba(0,0,0,0.85) 0%, transparent 100%)",
        }}
      />

      {/* High-altitude cirrus wisps */}
      <svg
        className="absolute top-14 left-[-5%] w-[112%] max-w-none h-44 opacity-25 animate-cloud-slow"
        viewBox="0 0 1440 200"
        fill="none"
        preserveAspectRatio="none"
      >
        <defs>
          <filter id="cirrusBlur" x="-5%" y="-20%" width="110%" height="140%">
            <feGaussianBlur stdDeviation="8" />
          </filter>
          <linearGradient id="cirrusGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#bae6fd" stopOpacity="0.12" />
            <stop offset="40%" stopColor="#e0f2fe" stopOpacity="0.88" />
            <stop offset="75%" stopColor="#bae6fd" stopOpacity="0.52" />
            <stop offset="100%" stopColor="#7dd3fc" stopOpacity="0.08" />
          </linearGradient>
        </defs>
        <path
          d="M40 95 Q240 42 460 88 T920 72 T1380 96"
          stroke="url(#cirrusGrad)"
          strokeWidth="22"
          strokeLinecap="round"
          filter="url(#cirrusBlur)"
        />
        <path
          d="M160 135 Q420 96 680 128 T1220 112"
          stroke="url(#cirrusGrad)"
          strokeWidth="14"
          strokeLinecap="round"
          filter="url(#cirrusBlur)"
        />
      </svg>

      {/* Mid-layer soft volumetric cloud bank */}
      <svg
        className="absolute top-28 left-[-4%] w-[112%] max-w-none h-72 opacity-35 animate-cloud-reverse"
        viewBox="0 0 1440 280"
        fill="none"
        preserveAspectRatio="none"
      >
        <defs>
          <filter id="midCloudBlur" x="-4%" y="-10%" width="108%" height="120%">
            <feGaussianBlur stdDeviation="6" />
          </filter>
          <linearGradient id="midCloudGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#f0f9ff" stopOpacity="0.94" />
            <stop offset="55%" stopColor="#bae6fd" stopOpacity="0.5" />
            <stop offset="100%" stopColor="#0ea5e9" stopOpacity="0.0" />
          </linearGradient>
        </defs>
        <path
          d="M0 215 C95 210 145 148 235 152 C285 95 390 88 445 135 C515 102 605 118 645 168 C730 164 785 112 875 116 C935 64 1065 68 1118 126 C1190 98 1285 122 1332 172 C1378 168 1412 186 1440 194 L1440 280 L0 280 Z"
          fill="url(#midCloudGrad)"
          filter="url(#midCloudBlur)"
        />
      </svg>

      {/* Foreground luminous horizon cloud shelf */}
      <svg
        className="absolute top-44 left-[-3%] w-[110%] max-w-none h-80 opacity-50 animate-cloud-slow"
        viewBox="0 0 1440 320"
        fill="none"
        preserveAspectRatio="none"
      >
        <defs>
          <filter id="fgCloudBlur" x="-4%" y="-10%" width="108%" height="120%">
            <feGaussianBlur stdDeviation="7" />
          </filter>
          <linearGradient id="fgCloudGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.96" />
            <stop offset="50%" stopColor="#e0f2fe" stopOpacity="0.68" />
            <stop offset="100%" stopColor="#eaf2fb" stopOpacity="0.0" />
          </linearGradient>
        </defs>
        <path
          d="M0 230 C110 225 168 170 270 176 C332 128 430 132 480 176 C552 152 636 164 682 204 C764 198 830 154 918 160 C982 118 1092 122 1146 170 C1222 146 1318 160 1368 202 C1400 198 1422 208 1440 216 L1440 320 L0 320 Z"
          fill="url(#fgCloudGrad)"
          filter="url(#fgCloudBlur)"
        />
      </svg>
    </div>
  );
}
