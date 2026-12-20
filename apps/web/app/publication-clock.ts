import type { Publications } from "./stocks.types";

const dayMs = 86400000;
const offset = 19800000;
export const istDay = (stamp: number) =>
  new Date(stamp + offset).toISOString().slice(0, 10);
export const untilMidnight = (stamp: number) =>
  dayMs - ((stamp + offset) % dayMs);
export function verifiedToday(data: Publications, now: number) {
  const today = istDay(now);
  if (data.date !== today) return [];
  return data.today.filter((n) => {
    const pub = Date.parse(n.published),
      received = Date.parse(n.retrieved);
    return (
      ["PRIMARY SOURCE CONFIRMED", "INDEPENDENTLY CORROBORATED"].includes(
        n.verdict,
      ) &&
      [n.published, n.retrieved].every((s) => /(Z|[+-]\d\d:\d\d)$/.test(s)) &&
      pub <= received &&
      received <= now &&
      istDay(pub) === today
    );
  });
}
