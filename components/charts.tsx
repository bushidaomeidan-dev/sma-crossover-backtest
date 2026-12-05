"use client";

import { useId, useState, type PointerEvent } from "react";

import { formatNumber, formatPct } from "@/lib/format";
import type { Copy } from "@/lib/copy";

type Series = {
  name: string;
  values: number[];
  color: string;
  dashed?: boolean;
};

type Props = {
  dates: string[];
  series: Series[];
  yMin: number;
  yMax: number;
  ariaLabel: string;
  formatY: (value: number) => string;
  copy: Copy;
};

const W = 760;
const H = 288;
const PAD = { l: 52, r: 12, t: 14, b: 28 };

function ticks(min: number, max: number, count = 4): number[] {
  if (!(max > min)) return [min];
  const rough = (max - min) / (count - 1);
  const pow = 10 ** Math.floor(Math.log10(rough));
  const scaled = rough / pow;
  const nice = scaled >= 7.5 ? 10 : scaled >= 3.5 ? 5 : scaled >= 1.5 ? 2 : 1;
  const step = nice * pow;
  const start = Math.ceil((min - step * 1e-6) / step) * step;
  const out: number[] = [];
  for (let value = start; value <= max + step * 0.01; value += step) {
    if (value >= min - step * 0.05) out.push(Number(value.toFixed(6)));
    if (out.length > 6) break;
  }
  return out.length ? out : [min, max];
}

export function DualLineChart({ dates, series, yMin, yMax, ariaLabel, formatY, copy }: Props) {
  const [hover, setHover] = useState<number | null>(null);
  const clipId = useId();
  const n = dates.length;
  if (n < 2 || series.some((item) => item.values.length !== n)) {
    return <p className="text-sm text-muted">{copy.chartEmpty}</p>;
  }

  const innerW = W - PAD.l - PAD.r;
  const innerH = H - PAD.t - PAD.b;
  const x = (index: number) => PAD.l + (index / (n - 1)) * innerW;
  const y = (value: number) => PAD.t + ((yMax - value) / (yMax - yMin || 1)) * innerH;
  const yTicks = ticks(yMin, yMax);
  const shown = hover ?? n - 1;
  const labelIndexes = [0, Math.floor((n - 1) / 2), n - 1];

  function onMove(event: PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const rel = (event.clientX - rect.left) / rect.width;
    const plotL = PAD.l / W;
    const plotR = (W - PAD.r) / W;
    const scaled = (rel - plotL) / (plotR - plotL);
    const index = Math.round(scaled * (n - 1));
    setHover(index >= 0 && index < n ? index : null);
  }

  return (
    <div>
      <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {series.map((item) => (
          <span key={item.name} className="inline-flex items-center gap-2">
            <svg width="22" height="8" aria-hidden="true">
              <line
                x1="0"
                y1="4"
                x2="22"
                y2="4"
                stroke={item.color}
                strokeWidth="2"
                strokeDasharray={item.dashed ? "4 3" : undefined}
              />
            </svg>
            {item.name}
          </span>
        ))}
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-auto min-h-[220px] w-full touch-pan-y sm:min-h-0"
        role="img"
        aria-label={ariaLabel}
        onPointerMove={onMove}
        onPointerLeave={() => setHover(null)}
      >
        <title>{ariaLabel}</title>
        {yTicks.map((tick) => (
          <g key={tick}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(tick)} y2={y(tick)} stroke="#c9bfb0" strokeWidth="1" />
            <text x={PAD.l - 8} y={y(tick) + 4} textAnchor="end" fill="#5e584e" fontSize="11" fontFamily="IBM Plex Mono, ui-monospace, monospace">
              {formatY(tick)}
            </text>
          </g>
        ))}
        <clipPath id={clipId}>
          <rect x={PAD.l} y={PAD.t} width={innerW} height={innerH} />
        </clipPath>
        <g clipPath={`url(#${clipId})`}>
          {series.map((item) => (
            <path
              key={item.name}
              d={item.values.map((value, index) => `${index === 0 ? "M" : "L"}${x(index).toFixed(2)} ${y(value).toFixed(2)}`).join(" ")}
              fill="none"
              stroke={item.color}
              strokeWidth={item.dashed ? 1.5 : 1.8}
              strokeDasharray={item.dashed ? "5 4" : undefined}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          ))}
        </g>
        {hover != null ? (
          <line x1={x(hover)} x2={x(hover)} y1={PAD.t} y2={H - PAD.b} stroke="#1c1916" strokeOpacity="0.35" />
        ) : null}
        {labelIndexes.map((index) => (
          <text
            key={dates[index]}
            x={x(index)}
            y={H - 8}
            textAnchor={index === 0 ? "start" : index === n - 1 ? "end" : "middle"}
            fill="#5e584e"
            fontSize="11"
            fontFamily="IBM Plex Mono, ui-monospace, monospace"
          >
            {dates[index].slice(0, 7)}
          </text>
        ))}
      </svg>
      <p className="num mt-1 text-sm text-ink">
        <span className="text-muted">{dates[shown]}</span>
        {series.map((item) => (
          <span key={item.name}>
            {" · "}
            {item.name} {formatY(item.values[shown])}
          </span>
        ))}
      </p>
      <p className="text-xs text-muted">{copy.hoverIdle}</p>
    </div>
  );
}

export function equityDomain(values: number[]): { min: number; max: number } {
  const lo = Math.min(...values, 100);
  const hi = Math.max(...values, 100);
  const span = hi - lo || 1;
  return {
    min: Math.max(0, lo - span * 0.06),
    max: hi + span * 0.08,
  };
}

export function drawdownDomain(values: number[]): { min: number; max: number } {
  const lo = Math.min(...values, 0);
  return { min: lo === 0 ? -1 : lo * 1.08, max: 0 };
}

export function indexLabel(value: number): string {
  return formatNumber(value, value >= 100 ? 0 : 1).replace("+", "");
}

export function percentAxis(value: number): string {
  return formatPct(value / 100, 1, true);
}
