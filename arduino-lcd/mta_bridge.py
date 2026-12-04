import time
from datetime import datetime, timezone
import requests
import serial
from google.transit import gtfs_realtime_pb2

# === CONFIGURATION ===
SERIAL_PORT = "COM3"        # Windows: "COM3", Mac: "/dev/cu.usbmodem...", Linux/Pi: "/dev/ttyACM0"
BAUD_RATE = 9600
FETCH_INTERVAL = 30         # Poll MTA every 30 seconds (respects MTA rate limits)
SCREEN_ROTATE_SECONDS = 5   # Rotate LCD screen every 5 seconds

# Subway GTFS-RT Feeds (No API key needed)
NQRW_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw"
BDFM_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm"

# Bus Time SIRI Config (Get a free key at https://bustime-classic.mta.info/)
BUS_API_KEY = "YOUR_MTA_BUS_API_KEY"
BUS_STOP_WESTBOUND = "300660"  # Bay Pkwy / 71 St (B6 toward Bensonhurst/Cropsey Ave)
BUS_STOP_EASTBOUND = ""        # Optional: 6-digit pole code across Bay Pkwy (toward East NY)


def fetch_subway_stops(feed_url, stop_ids):
    """Fetch a GTFS-RT feed and return {stop_id: [min1, min2, ...]}."""
    results = {sid: [] for sid in stop_ids}
    resp = requests.get(feed_url, timeout=10)
    resp.raise_for_status()

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(resp.content)

    now = time.time()
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        for stu in entity.trip_update.stop_time_update:
            if stu.stop_id in results:
                ts = stu.arrival.time or stu.departure.time
                if ts:
                    mins = int((ts - now) // 60)
                    if mins >= 0:
                        results[stu.stop_id].append(mins)

    for sid in results:
        results[sid].sort()
    return results


def format_subway_row(label, times):
    if not times:
        return f"{label}:None"[:16]
    vals = ",".join(str(m) for m in times[:2])
    return f"{label}:{vals}m"[:16]


def fetch_bus_stop(stop_code, label):
    if not stop_code:
        return None
    if BUS_API_KEY == "YOUR_MTA_BUS_API_KEY":
        return f"{label}:Need Key"[:16]

    url = "https://bustime-classic.mta.info/api/siri/stop-monitoring.json"
    params = {
        "key": BUS_API_KEY,
        "MonitoringRef": stop_code,
        "version": "2",
        "MaximumStopVisits": "3",
    }
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    deliveries = data["Siri"]["ServiceDelivery"]["StopMonitoringDelivery"]
    visits = deliveries[0].get("MonitoredStopVisit", []) if deliveries else []
    if not visits:
        return f"{label}:None"[:16]

    now = datetime.now(timezone.utc)
    etas = []
    for visit in visits[:2]:
        call = visit["MonitoredVehicleJourney"].get("MonitoredCall", {})
        eta_str = call.get("ExpectedArrivalTime") or call.get("ExpectedDepartureTime")
        if eta_str:
            eta = datetime.fromisoformat(eta_str)
            mins = max(0, int((eta - now).total_seconds() // 60))
            etas.append(f"{mins}m")
        else:
            stops = call.get("Extensions", {}).get("Distances", {}).get("StopsFromCall")
            if stops is not None:
                etas.append(f"{stops}st")

    return f"{label}:{','.join(etas) if etas else 'No ETA'}"[:16]


def build_screens():
    screens = []

    # 1. N Train @ Bay Pkwy (N07)
    try:
        n_data = fetch_subway_stops(NQRW_FEED, ["N07N", "N07S"])
        screens.append((
            format_subway_row("N BayPk U", n_data["N07N"]),
            format_subway_row("N BayPk D", n_data["N07S"]),
        ))
    except Exception as e:
        print("N train error:", e)
        screens.append(("N BayPk: Error", "Check connection"))

    # 2 & 3. D Train @ Bay Pkwy (B21) and 71 St (B17)
    try:
        d_data = fetch_subway_stops(BDFM_FEED, ["B21N", "B21S", "B17N", "B17S"])
        screens.append((
            format_subway_row("D BayPk U", d_data["B21N"]),
            format_subway_row("D BayPk D", d_data["B21S"]),
        ))
        screens.append((
            format_subway_row("D 71 St U", d_data["B17N"]),
            format_subway_row("D 71 St D", d_data["B17S"]),
        ))
    except Exception as e:
        print("D train error:", e)
        screens.append(("D Train: Error", "Check connection"))

    # 4. B6 Bus @ Bay Pkwy / 71 St
    try:
        bus_wb = fetch_bus_stop(BUS_STOP_WESTBOUND, "B6 W")
        bus_eb = fetch_bus_stop(BUS_STOP_EASTBOUND, "B6 E")
        if bus_eb:
            screens.append((bus_wb, bus_eb))
        else:
            screens.append(("BayPkwy / 71 St", bus_wb))
    except Exception as e:
        print("Bus error:", e)
        screens.append(("B6 Bus: Error", "Check API key"))

    return screens


def main():
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)  # Wait for Arduino auto-reset
    print(f"Connected on {SERIAL_PORT}. Starting MTA updates...")

    screens = []
    last_fetch = 0
    idx = 0

    while True:
        now = time.time()
        if not screens or (now - last_fetch) >= FETCH_INTERVAL:
            screens = build_screens()
            last_fetch = now

        line1, line2 = screens[idx % len(screens)]
        msg = f"{line1}|{line2}\n"
        print(f"LCD -> [{line1}] / [{line2}]")
        ser.write(msg.encode("utf-8"))

        idx += 1
        time.sleep(SCREEN_ROTATE_SECONDS)


if __name__ == "__main__":
    main()
