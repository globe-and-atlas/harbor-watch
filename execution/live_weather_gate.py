"""Release gate: run the shipped pkjs weather code against live Open-Meteo and check each message.

python3 execution/live_weather_gate.py  -> release/<version>/live-weather-check.json (exit 1 on failure)
Places: two usually-dry cities plus whichever of a wet shortlist is raining or snowing right now.
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WET_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 71, 73, 75, 77, 85, 86, 95, 96, 99}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
SHORTLIST = {"Vancouver": (49.28, -123.12), "Bergen": (60.39, 5.32), "Moscow": (55.76, 37.62),
             "Tromso": (69.65, 18.96), "Hilo": (19.72, -155.08), "Glasgow": (55.86, -4.25),
             "Sapporo": (43.06, 141.35), "Anchorage": (61.22, -149.9), "Jakarta": (-6.2, 106.85)}
KEYS = {"WX_AT", "WX_NOW", "WX_HOUR_AT", "WX_RAIN", "WX_RAIN_AT", *[f"WX_H{i}" for i in range(8)]}


def unpack(value: int) -> dict:
    low = ((value % 16) + 16) % 16
    return {"temp_c": (value - low) / 160, "day": bool(low & 8), "condition": low & 7}


def wet_places() -> list:
    lat = ",".join(str(v[0]) for v in SHORTLIST.values())
    lon = ",".join(str(v[1]) for v in SHORTLIST.values())
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=weather_code"
    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    return [[name, *SHORTLIST[name]] for name, row in zip(SHORTLIST, data)
            if row["current"]["weather_code"] in WET_CODES][:3]


def check(r: dict) -> dict:
    m, now, c = r["message"], r["now"], r["raw"]["current"]
    checks = {"message_built": m is not None}
    if m is None:
        return checks
    hourly = r["raw"]["hourly"]
    first = hourly["time"].index(m["WX_HOUR_AT"])
    hours = [unpack(m[f"WX_H{i}"]) for i in range(8)]
    checks["all_13_keys"] = set(m) == KEYS
    checks["current_temp_matches_api"] = abs(unpack(m["WX_NOW"])["temp_c"] - c["temperature_2m"]) < 0.06
    checks["hourly_temps_match_api"] = all(abs(hours[i]["temp_c"] - hourly["temperature_2m"][first + i]) < 0.06 for i in range(8))
    checks["temps_sane"] = all(-60 < h["temp_c"] < 55 for h in hours)
    checks["hour_at_within_hour"] = 0 < m["WX_HOUR_AT"] - now <= 3600
    kind, snow = m["WX_RAIN"] & 3, bool(m["WX_RAIN"] & 4)
    quarter = r["raw"]["minutely_15"]
    ahead = [p for t, p in zip(quarter["time"], quarter["precipitation"]) if now < t <= now + 6 * 3600]
    wet_now = c["precipitation"] >= 0.1 or c["weather_code"] in WET_CODES
    checks["rain_kind_consistent"] = (kind in (1, 3)) if wet_now else (kind == 2) == any(p >= 0.1 for p in ahead) and kind in (0, 2)
    checks["snow_flag_consistent"] = snow == (c["weather_code"] in SNOW_CODES) if wet_now else True
    return checks


def main() -> None:
    version = json.loads((ROOT / "watchface/package.json").read_text())["version"]
    places = wet_places()
    raw = subprocess.run(["node", str(ROOT / "tests/live/live_weather.js"), json.dumps(places)],
                         check=True, capture_output=True, text=True).stdout
    results = []
    for r in json.loads(raw):
        checks = check(r)
        m = r["message"]
        line = None
        if m:
            kind, rel = m["WX_RAIN"] & 3, round((m["WX_RAIN_AT"] - r["now"]) / 60)
            word = "SNOW" if m["WX_RAIN"] & 4 else "RAIN"
            line = ["DRY 6H", f"{word} ENDS in {rel} min", f"{word} AT in {rel} min", f"{word} 6H+"][kind]
        results.append({"place": r["name"], "lat": r["lat"], "lon": r["lon"], "url": r["url"],
                        "http_status": r["status"], "phone_now_utc": dt.datetime.fromtimestamp(r["now"], dt.timezone.utc).isoformat(),
                        "current_api": r["raw"].get("current"), "message": m, "rain_line": line,
                        "checks": checks, "passed": all(checks.values()), "raw_response": r["raw"]})
    out = {"gate": "live-weather", "version": version,
           "code": "watchface/src/pkjs/weather.js (weatherUrl + weatherMessage, as index.js calls them)",
           "all_passed": bool(results) and all(x["passed"] for x in results), "results": results}
    target = ROOT / "release" / version / "live-weather-check.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, indent=1) + "\n")
    for x in results:
        print(x["place"], "PASS" if x["passed"] else "FAIL", x["rain_line"], [k for k, v in x["checks"].items() if not v])
    sys.exit(0 if out["all_passed"] else 1)


if __name__ == "__main__":
    main()
