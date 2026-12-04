import time
from datetime import datetime, timezone
import requests
import serial
from google.transit import gtfs_realtime_pb2

# === CONFIGURATION ===
SERIAL_PORT = "COM3"        # Change to your Arduino Uno COM port
BAUD_RATE = 9600
FETCH_INTERVAL = 30         # Poll MTA every 30 seconds

# Subway GTFS-RT Feeds (No API key needed)
NQRW_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw"
BDFM_FEED = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm"

# Bus Time SIRI Config (Free key from https://bustime-classic.mta.info/)
BUS_API_KEY = "YOUR_MTA_BUS_API_KEY"
BUS_STOP_WESTBOUND = "300660"  # Bay Pkwy / 71 St (B6 toward Bensonhurst/Cropsey Ave)
BUS_STOP_EASTBOUND = ""        # Optional: 6-digit pole code across Bay Pkwy (toward East NY)


def fetch_subway_stops(feed_url, stop_ids):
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


def fetch_bus_stop(stop_code):
    if not stop_code or BUS_API_KEY == "YOUR_MTA_BUS_API_KEY":
        return []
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

    now = datetime.now(timezone.utc)
    mins_list = []
    for visit in visits:
        call = visit["MonitoredVehicleJourney"].get("MonitoredCall", {})
        eta_str = call.get("ExpectedArrivalTime") or call.get("ExpectedDepartureTime")
        if eta_str:
            eta = datetime.fromisoformat(eta_str)
            mins_list.append(max(0, int((eta - now).total_seconds() // 60)))

    mins_list.sort()
    return mins_list


def fmt(mins_list):
    if not mins_list:
        return "--"
    return ",".join(str(m) for m in mins_list[:2]) + "m"


def fetch_payload():
    try:
        n = fetch_subway_stops(NQRW_FEED, ["N07N", "N07S"])
    except Exception as e:
        print("N feed error:", e)
        n = {"N07N": [], "N07S": []}

    try:
        d = fetch_subway_stops(BDFM_FEED, ["B21N", "B21S", "B17N", "B17S"])
    except Exception as e:
        print("D feed error:", e)
        d = {"B21N": [], "B21S": [], "B17N": [], "B17S": []}

    try:
        b6_w = fetch_bus_stop(BUS_STOP_WESTBOUND)
        b6_e = fetch_bus_stop(BUS_STOP_EASTBOUND)
    except Exception as e:
        print("Bus error:", e)
        b6_w, b6_e = [], []

    fields = [
        fmt(n["N07N"]), fmt(n["N07S"]),
        fmt(d["B21N"]), fmt(d["B21S"]),
        fmt(d["B17N"]), fmt(d["B17S"]),
        fmt(b6_w),      fmt(b6_e),
    ]
    return "|".join(fields) + "\n"


def main():
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
    time.sleep(2)
    print(f"Connected to Arduino Uno TFT on {SERIAL_PORT}. Polling every {FETCH_INTERVAL}s...")

    while True:
        payload = fetch_payload()
        print("Sending ->", payload.strip())
        ser.write(payload.encode("utf-8"))
        time.sleep(FETCH_INTERVAL)


if __name__ == "__main__":
    main()
