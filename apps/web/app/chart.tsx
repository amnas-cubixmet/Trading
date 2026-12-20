"use client";
import { useEffect, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  createSeriesMarkers,
  ColorType,
} from "lightweight-charts";
import type { Bar, Fill, Level, Structure } from "./stocks.types";
export const chartTime = (value: string | number) =>
  typeof value === "number" ? value + 19800 : value;
type ChartState = {
  session: string;
  bars: Bar[];
  fills: Fill[];
  levels?: Level[];
  structure?: Structure;
  qty?: number;
  target?: number;
  stop?: number;
  curve?: Record<string, number>[];
  tick?: number;
};
export function Plot({
  s,
  metric,
  overlay = true,
}: {
  s: ChartState;
  metric?: string;
  overlay?: boolean;
}) {
  const el = useRef<HTMLDivElement>(null),
    plot = useRef<any>(null);
  const priceBounds = useRef<number[]>([]);
  const label = useRef<HTMLOutputElement>(null);
  useEffect(() => {
    const chart = createChart(el.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#101925" },
        textColor: "#92a4bc",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#1a2738" },
        horzLines: { color: "#1a2738" },
      },
      timeScale: {
        borderVisible: false,
        timeVisible: typeof s.bars?.[0]?.time === "number",
        secondsVisible: false,
      },
      rightPriceScale: { borderVisible: false },
    });
    const up = "#34d399",
      down = "#fb7185";
    if (metric)
      plot.current = {
        chart,
        line: chart.addSeries(LineSeries, {
          color: metric === "equity" ? up : down,
        }),
      };
    else {
      const candles = chart.addSeries(CandlestickSeries, {
        priceFormat: { type: "price", precision: 2, minMove: 0.01 },
        autoscaleInfoProvider(original) {
          const info = original();
          if (!info?.priceRange || !priceBounds.current.length) return info;
          const { minValue, maxValue } = info.priceRange;
          return {
            ...info,
            priceRange: {
              minValue: Math.min(minValue, ...priceBounds.current),
              maxValue: Math.max(maxValue, ...priceBounds.current),
            },
          };
        },
        upColor: up,
        downColor: down,
        wickUpColor: up,
        wickDownColor: down,
        borderVisible: false,
      });
      const volume = chart.addSeries(HistogramSeries, {
        priceScaleId: "v",
        priceFormat: { type: "volume" },
        lastValueVisible: false,
        priceLineVisible: false,
      });
      volume
        .priceScale()
        .applyOptions({ scaleMargins: { top: 0.84, bottom: 0 } });
      candles
        .priceScale()
        .applyOptions({ scaleMargins: { top: 0.08, bottom: 0.21 } });
      const lines = ["#60a5fa", "#eab866"].map((color) =>
        chart.addSeries(LineSeries, {
          color,
          lineWidth: 1,
          lastValueVisible: false,
          priceLineVisible: false,
        }),
      );
      chart.subscribeCrosshairMove((param) => {
        const point = param.seriesData.get(candles);
        if (!label.current) return;
        label.current.textContent =
          point && "open" in point
            ? ["O", "H", "L", "C"]
                .map(
                  (key, i) =>
                    key +
                    " " +
                    [point.open, point.high, point.low, point.close][i].toFixed(
                      2,
                    ),
                )
                .join("  ")
            : "";
      });
      plot.current = {
        chart,
        candles,
        volume,
        markers: createSeriesMarkers(candles),
        lines,
      };
    }
    return () => {
      plot.current.disposed = true;
      chart.remove();
    };
  }, [metric, s.session]);
  useEffect(() => {
    const p = plot.current;
    if (metric)
      p.line.setData(
        s.curve.map((b: any) => ({
          time: chartTime(b.time),
          value: b[metric] / (metric === "equity" ? 100 : 1),
        })),
      );
    else {
      p.candles.setData(
        s.bars.map((b: any) => ({
          time: chartTime(b.time),
          open: b.open / 100,
          high: b.high / 100,
          low: b.low / 100,
          close: b.close / 100,
        })),
      );
      p.volume.setData(
        s.bars.map((b: any) => ({
          time: chartTime(b.time),
          value: b.volume,
          color: b.open <= b.close ? "#165148" : "#683648",
        })),
      );
      ["fast", "slow"].forEach((k, i) =>
        p.lines[i].setData(
          overlay
            ? s.bars
                .filter((b: any) => b[k] != null)
                .map((b: any) => ({
                  time: chartTime(b.time),
                  value: b[k] / 100,
                }))
            : [],
        ),
      );
      const visible = new Set(s.bars.map((b) => chartTime(b.time)));
      p.segments?.forEach((line: any) => p.chart.removeSeries(line));
      p.segments = [];
      const trace = (
        points: { time: string; price: number }[],
        color: string,
        dashed: boolean,
      ) => {
        if (
          points.length !== 2 ||
          points[0].time >= points[1].time ||
          !s.tick ||
          points.some((v) => !visible.has(v.time) || v.price % s.tick !== 0)
        )
          return;
        const line = p.chart.addSeries(LineSeries, {
          color,
          lineWidth: dashed ? 1 : 2,
          lineStyle: dashed ? 2 : 0,
          lastValueVisible: false,
          priceLineVisible: false,
          crosshairMarkerVisible: false,
        });
        line.setData(
          points.map((v) => ({ time: v.time, value: v.price / 100 })),
        );
        p.segments.push(line);
      };
      if (s.structure && s.structure.day === s.bars.at(-1)?.time) {
        const shape = s.structure;
        for (const swing of shape.swings) {
          const color = swing.name === "Demand" ? "#43dbb0" : "#ff967d";
          trace(swing.points, color, false);
          if (swing.active)
            for (const price of [swing.low, swing.high]) {
              trace(
                [
                  { time: swing.confirmed, price },
                  { time: shape.day, price },
                ],
                color,
                true,
              );
            }
        }
      }
      if (el.current) el.current.dataset.segments = String(p.segments.length);
      const levels = (s.levels || []).filter(
        (l) =>
          chartTime(l.time) === chartTime(s.bars.at(-1)?.time) &&
          s.tick &&
          l.price % s.tick === 0,
      );
      p.markers.setMarkers(
        s.fills
          .filter((f) => visible.has(chartTime(f.time)))
          .map((f) => ({
            time: chartTime(f.time),
            position: "atPriceMiddle",
            price: f.price / 100,
            shape: f.side === "Buy" ? "arrowUp" : "arrowDown",
            color: f.side === "Buy" ? "#34d399" : "#fb7185",
            text: "Sim " + f.side + " ₹" + (f.price / 100).toFixed(2),
          })),
      );
      p.guides?.forEach((l: any) => p.candles.removePriceLine(l));
      const marks = s.qty
        ? [
            { label: "Stop", price: s.stop },
            { label: "Target", price: s.target },
          ]
        : levels;
      priceBounds.current = marks.map((l) => l.price / 100);
      p.candles.applyOptions({ priceLineVisible: true });
      p.guides = marks.map(({ label, price }) =>
        p.candles.createPriceLine({
          price: price / 100,
          color:
            label === "Stop"
              ? "#fb7185"
              : label.startsWith("T")
                ? "#34d399"
                : label === "Support" || label === "Resistance"
                  ? "#92a4bc"
                  : "#eab866",
          title: label,
          lineWidth: 1,
          lineStyle: 2,
        }),
      );
      if (el.current) el.current.dataset.levels = String(marks.length);
    }
    if (!p.ready && s.bars?.length > 100 && !metric)
      p.chart.timeScale().setVisibleLogicalRange({
        from: s.bars.length - 100,
        to: s.bars.length + 6,
      });
    else if (!p.ready || metric) p.chart.timeScale().fitContent();
    p.ready = true;
    if (metric) return;
    const root = el.current;
    const report = () => {
      if (!root || !p.candles || p.disposed) return;
      const coords = priceBounds.current.map((price) =>
        p.candles.priceToCoordinate(price),
      );
      root.dataset.inBounds = String(
        coords.every((y) => y !== null && y >= 0 && y < root.clientHeight),
      );
      root.dataset.aligned = String(
        coords.every(
          (y, i) =>
            y !== null &&
            Math.abs(p.candles.coordinateToPrice(y) - priceBounds.current[i]) <
              0.0001,
        ),
      );
    };
    const after = () => requestAnimationFrame(report);
    const observer = new ResizeObserver(after);
    observer.observe(root);
    p.chart.timeScale().subscribeVisibleLogicalRangeChange(after);
    const id = after();
    return () => {
      cancelAnimationFrame(id);
      observer.disconnect();
      if (!p.disposed && plot.current === p && root.isConnected)
        p.chart.timeScale().unsubscribeVisibleLogicalRangeChange(after);
    };
  }, [s, metric, overlay]);
  return (
    <div className="chart-frame">
      <div className={metric ? "mini" : "plot"} ref={el} />
      {!metric && <output ref={label} aria-label="Crosshair OHLC" />}
    </div>
  );
}
