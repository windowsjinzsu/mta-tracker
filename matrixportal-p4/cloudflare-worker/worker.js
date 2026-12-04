/**
 * Free Cloudflare Worker proxy for Bensonhurst MTA LED Matrix Tracker.
 * Fetches MTA Subway GTFS-RT (.pb) feeds (no key needed) + optional MTA Bus Time SIRI JSON
 * and returns a tiny JSON payload ideal for MatrixPortal S3 / ESP32.
 *
 * Tracked stops:
 *   - N @ Bay Pkwy: N07N (Manhattan) / N07S (Coney Island)
 *   - D @ Bay Pkwy: B21N (Manhattan) / B21S (Coney Island)
 *   - D @ 71 St:    B17N (Manhattan) / B17S (Coney Island)
 *   - B6 @ Bay Pkwy / 71 St: 300660 (Westbound) + optional Eastbound stop code
 *
 * Optional Worker environment variables:
 *   BUS_API_KEY        - Free MTA Bus Time API key (https://bustime-classic.mta.info/)
 *   BUS_STOP_WESTBOUND - Defaults to "300660"
 *   BUS_STOP_EASTBOUND - Optional 6-digit pole code across Bay Pkwy (toward East NY)
 */

const NQRW_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw";
const BDFM_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm";
const BUS_SIRI_URL = "https://bustime-classic.mta.info/api/siri/stop-monitoring.json";

const textDecoder = new TextDecoder("utf-8");

// --- Minimal zero-dependency GTFS-Realtime Protobuf parser ---

function readVarint(buf, pos) {
  let result = 0n;
  let shift = 0n;
  while (pos < buf.length) {
    const b = buf[pos++];
    result |= BigInt(b & 0x7f) << shift;
    if ((b & 0x80) === 0) {
      return [Number(result), pos];
    }
    shift += 7n;
  }
  return [Number(result), pos];
}

function skipField(buf, pos, wireType) {
  if (wireType === 0) {
    const [, next] = readVarint(buf, pos);
    return next;
  }
  if (wireType === 1) return pos + 8;
  if (wireType === 2) {
    const [len, next] = readVarint(buf, pos);
    return next + len;
  }
  if (wireType === 5) return pos + 4;
  return buf.length;
}

function parseStopTimeEvent(buf, start, end) {
  let pos = start;
  let time = 0;
  while (pos < end) {
    const [tag, next] = readVarint(buf, pos);
    pos = next;
    const field = tag >>> 3;
    const wire = tag & 7;
    if (field === 2 && wire === 0) {
      const [val, p2] = readVarint(buf, pos);
      time = val;
      pos = p2;
    } else {
      pos = skipField(buf, pos, wire);
    }
  }
  return time;
}

function parseStopTimeUpdate(buf, start, end, wantedStops, nowSec) {
  let pos = start;
  let stopId = "";
  let arrivalTime = 0;
  let departureTime = 0;

  while (pos < end) {
    const [tag, next] = readVarint(buf, pos);
    pos = next;
    const field = tag >>> 3;
    const wire = tag & 7;

    if (field === 2 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      arrivalTime = parseStopTimeEvent(buf, p2, p2 + len);
      pos = p2 + len;
    } else if (field === 3 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      departureTime = parseStopTimeEvent(buf, p2, p2 + len);
      pos = p2 + len;
    } else if (field === 4 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      stopId = textDecoder.decode(buf.subarray(p2, p2 + len));
      pos = p2 + len;
    } else {
      pos = skipField(buf, pos, wire);
    }
  }

  if (stopId && wantedStops[stopId]) {
    const ts = arrivalTime || departureTime;
    if (ts > 0) {
      const mins = Math.floor((ts - nowSec) / 60);
      if (mins >= 0) wantedStops[stopId].push(mins);
    }
  }
}

function parseTripUpdate(buf, start, end, wantedStops, nowSec) {
  let pos = start;
  while (pos < end) {
    const [tag, next] = readVarint(buf, pos);
    pos = next;
    const field = tag >>> 3;
    const wire = tag & 7;

    if (field === 2 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      parseStopTimeUpdate(buf, p2, p2 + len, wantedStops, nowSec);
      pos = p2 + len;
    } else {
      pos = skipField(buf, pos, wire);
    }
  }
}

function parseFeedEntity(buf, start, end, wantedStops, nowSec) {
  let pos = start;
  while (pos < end) {
    const [tag, next] = readVarint(buf, pos);
    pos = next;
    const field = tag >>> 3;
    const wire = tag & 7;

    if (field === 3 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      parseTripUpdate(buf, p2, p2 + len, wantedStops, nowSec);
      pos = p2 + len;
    } else {
      pos = skipField(buf, pos, wire);
    }
  }
}

async function fetchSubwayStops(feedUrl, stopIds) {
  const wantedStops = {};
  for (const sid of stopIds) wantedStops[sid] = [];

  const resp = await fetch(feedUrl);
  if (!resp.ok) throw new Error(`MTA feed HTTP ${resp.status}`);
  const buf = new Uint8Array(await resp.arrayBuffer());

  const nowSec = Math.floor(Date.now() / 1000);
  let pos = 0;
  while (pos < buf.length) {
    const [tag, next] = readVarint(buf, pos);
    pos = next;
    const field = tag >>> 3;
    const wire = tag & 7;

    if (field === 2 && wire === 2) {
      const [len, p2] = readVarint(buf, pos);
      parseFeedEntity(buf, p2, p2 + len, wantedStops, nowSec);
      pos = p2 + len;
    } else {
      pos = skipField(buf, pos, wire);
    }
  }

  for (const sid of stopIds) {
    wantedStops[sid].sort((a, b) => a - b);
    wantedStops[sid] = wantedStops[sid].slice(0, 3);
  }
  return wantedStops;
}

async function fetchBusStop(apiKey, stopCode) {
  if (!apiKey || !stopCode) return [];
  const url = `${BUS_SIRI_URL}?key=${encodeURIComponent(apiKey)}&MonitoringRef=${encodeURIComponent(stopCode)}&version=2&MaximumStopVisits=3`;
  const resp = await fetch(url);
  if (!resp.ok) return [];
  const data = await resp.json();

  const deliveries = data?.Siri?.ServiceDelivery?.StopMonitoringDelivery || [];
  const visits = deliveries[0]?.MonitoredStopVisit || [];
  const nowMs = Date.now();
  const minsList = [];

  for (const visit of visits) {
    const call = visit?.MonitoredVehicleJourney?.MonitoredCall || {};
    const etaStr = call.ExpectedArrivalTime || call.ExpectedDepartureTime;
    if (etaStr) {
      const etaMs = Date.parse(etaStr);
      if (!Number.isNaN(etaMs)) {
        minsList.push(Math.max(0, Math.floor((etaMs - nowMs) / 60000)));
      }
    }
  }
  minsList.sort((a, b) => a - b);
  return minsList.slice(0, 3);
}

export default {
  async fetch(request, env) {
    const busKey = env.BUS_API_KEY || "";
    const busWbStop = env.BUS_STOP_WESTBOUND || "300660";
    const busEbStop = env.BUS_STOP_EASTBOUND || "";

    const [nData, dData, b6W, b6E] = await Promise.all([
      fetchSubwayStops(NQRW_FEED, ["N07N", "N07S"]).catch(() => ({ N07N: [], N07S: [] })),
      fetchSubwayStops(BDFM_FEED, ["B21N", "B21S", "B17N", "B17S"]).catch(() => ({
        B21N: [], B21S: [], B17N: [], B17S: [],
      })),
      fetchBusStop(busKey, busWbStop).catch(() => []),
      fetchBusStop(busKey, busEbStop).catch(() => []),
    ]);

    const payload = {
      n_baypk: { u: nData.N07N, d: nData.N07S },
      d_baypk: { u: dData.B21N, d: dData.B21S },
      d_71st:  { u: dData.B17N, d: dData.B17S },
      b6:      { w: b6W, e: b6E },
      ts: Math.floor(Date.now() / 1000),
    };

    return new Response(JSON.stringify(payload), {
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "public, max-age=25",
        "Access-Control-Allow-Origin": "*",
      },
    });
  },
};
