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
export function Plot({
  s,
  metric,
  overlay = true,
}: {
  s: any;
  metric?: string;
  overlay?: boolean;
}) {
  const el = useRef<HTMLDivElement>(null),
    plot = useRef<any>(null);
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
      plot.current = {
        chart,
        candles,
        volume,
        markers: createSeriesMarkers(candles),
        lines,
      };
    }
    return () => chart.remove();
  }, [metric, s.session]);
  useEffect(() => {
    const p = plot.current;
    if (metric)
      p.line.setData(
        s.curve.map((b: any) => ({
          time: typeof b.time === "number" ? b.time + 19800 : b.time,
          value: b[metric] / (metric === "equity" ? 100 : 1),
        })),
      );
    else {
      p.candles.setData(
        s.bars.map((b: any) => ({
          time: typeof b.time === "number" ? b.time + 19800 : b.time,
          open: b.open / 100,
          high: b.high / 100,
          low: b.low / 100,
          close: b.close / 100,
        })),
      );
      p.volume.setData(
        s.bars.map((b: any) => ({
          time: typeof b.time === "number" ? b.time + 19800 : b.time,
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
                  time: typeof b.time === "number" ? b.time + 19800 : b.time,
                  value: b[k] / 100,
                }))
            : [],
        ),
      );
      p.markers.setMarkers(
        s.fills.map((f: any) =>
          f.side === "Buy"
            ? {
                time: f.time,
                position: "belowBar",
                shape: "arrowUp",
                color: "#34d399",
              }
            : {
                time: f.time,
                position: "aboveBar",
                shape: "arrowDown",
                color: "#fb7185",
              },
        ),
      );
      p.guides?.forEach((l: any) => p.candles.removePriceLine(l));
      p.guides = s.qty
        ? ["stop", "target"].map((k, i) =>
            p.candles.createPriceLine({
              price: s[k] / 100,
              color: i ? "#34d399" : "#fb7185",
              title: k,
            }),
          )
        : [];
    }
    if (!p.ready || metric) p.chart.timeScale().fitContent();
    p.ready = true;
  }, [s, metric, overlay]);
  return <div className={metric ? "mini" : "plot"} ref={el} />;
}
