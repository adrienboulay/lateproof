"""Charge chaque nuit les referentiels SNCF (GTFS statique) : lignes, gares, trains prevus, calendrier.

Variable : DATABASE_URL (sans elle : telecharge et affiche un resume, sans rien ecrire).
"""
import csv, io, os, sys, time, zipfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sncf_common import http_get, parse_trip_id, uic_of, apply_schema, bulk_upsert

GTFS_URL = "https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip"


def rows(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def to_int(x):
    try: return int(x)
    except (TypeError, ValueError): return None


def to_float(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def hms(x):
    try:
        h, m, sec = (int(v) for v in x.split(":")); return h * 3600 + m * 60 + sec
    except (AttributeError, ValueError): return None


def day_stops(z, trips, calendar):
    """Horaires prevus d'aujourd'hui et de demain (heure de Paris) : (date, trip_id, seq, numero, uic, arrivee, depart).
    Le flux temps reel ne montre un train qu'environ une heure avant son depart ; ces horaires completent la recherche
    d'itineraire. Heures GTFS = minuit (Paris) du jour de service + secondes (25:10:00 est valide)."""
    tz = ZoneInfo("Europe/Paris")
    today = datetime.now(tz).date()
    days = {d.strftime("%Y%m%d"): int(datetime(d.year, d.month, d.day, tzinfo=tz).timestamp())
            for d in (today, today + timedelta(days=1))}
    running = {}
    for sid, d in calendar:
        if d in days: running.setdefault(sid, set()).add(d)
    keep = {}
    for t in trips:   # (trip_id, num, route, service_id, ...)
        for d in running.get(t[3], ()):
            keep.setdefault(t[0], []).append((d, t[1]))
    out = []
    for r in rows(z, "stop_times.txt"):
        k = keep.get(r["trip_id"])
        if not k: continue
        a, b, uic, seq = hms(r["arrival_time"]), hms(r["departure_time"]), uic_of(r["stop_id"]), to_int(r["stop_sequence"])
        for d, num in k:
            m = days[d]
            out.append((d, r["trip_id"], seq, num, uic, m + a if a is not None else None, m + b if b is not None else None))
    # Premier arret : pas d'arrivee ; dernier : pas de depart (comme le temps reel)
    first, last = {}, {}
    for i, x in enumerate(out):
        key = (x[0], x[1])
        if key not in first or x[2] < out[first[key]][2]: first[key] = i
        if key not in last or x[2] > out[last[key]][2]: last[key] = i
    for i in first.values(): out[i] = out[i][:5] + (None, out[i][6])
    for i in last.values(): out[i] = out[i][:6] + (None,)
    return out


def main():
    now = int(time.time())
    z = zipfile.ZipFile(io.BytesIO(http_get(GTFS_URL, timeout=300)))
    feed_version = next(rows(z, "feed_info.txt")).get("feed_version")

    routes = [(r["route_id"], r["agency_id"], r["route_short_name"], r["route_long_name"], to_int(r["route_type"]),
               r["route_color"], now) for r in rows(z, "routes.txt")]
    stops = [(r["stop_id"], uic_of(r["stop_id"]), r["stop_name"], to_float(r["stop_lat"]), to_float(r["stop_lon"]),
              to_int(r["location_type"]), r["parent_station"] or None, now) for r in rows(z, "stops.txt")]
    trips = []
    for r in rows(z, "trips.txt"):
        p = parse_trip_id(r["trip_id"])
        trips.append((r["trip_id"], p["num"] or r["trip_headsign"], r["route_id"], r["service_id"], r["trip_headsign"],
                      to_int(r["direction_id"]), p["mode"], p["origin_uic"], p["dest_uic"], now))
    calendar = [(r["service_id"], r["date"]) for r in rows(z, "calendar_dates.txt") if r["exception_type"] == "1"]
    print(f"GTFS {feed_version}: {len(routes)} lignes, {len(stops)} arrets, {len(trips)} trains, {len(calendar)} jours de service", flush=True)
    dstops = day_stops(z, trips, calendar)
    print(f"Horaires prevus aujourd'hui et demain : {len(dstops)} passages, {len({(x[0], x[1]) for x in dstops})} trains", flush=True)

    url = os.environ.get("DATABASE_URL")
    if not url:
        print("[test a blanc, rien enregistre]"); return
    import psycopg
    with psycopg.connect(url) as con:
        apply_schema(con)
        cur = con.cursor()
        t0 = time.time()
        bulk_upsert(cur, "ref_routes", ["route_id", "agency_id", "short_name", "long_name", "route_type", "color", "updated_at"],
                    routes, ["route_id"], {c: None for c in ["agency_id", "short_name", "long_name", "route_type", "color", "updated_at"]}, touch=False)
        bulk_upsert(cur, "ref_stops", ["stop_id", "uic", "name", "lat", "lon", "location_type", "parent_station", "updated_at"],
                    stops, ["stop_id"], {c: None for c in ["uic", "name", "lat", "lon", "location_type", "parent_station", "updated_at"]}, touch=False)
        bulk_upsert(cur, "ref_trips", ["trip_id", "train_num", "route_id", "service_id", "headsign", "direction_id", "mode",
                                       "origin_uic", "dest_uic", "updated_at"],
                    trips, ["trip_id"], {c: None for c in ["train_num", "route_id", "service_id", "headsign", "direction_id",
                                                           "mode", "origin_uic", "dest_uic", "updated_at"]}, touch=False)
        # touch=False ci-dessus : une ligne n'est reecrite que si elle change (avant, toutes les lignes l'etaient chaque nuit).
        # ref_calendar n'est plus chargee : aucune requete ne la lit (les horaires du jour sont calcules ici, dans day_stops)
        # et elle pesait plus de 100 Mo. TRUNCATE plutot que DELETE : pas de lignes mortes ni d'index qui gonflent.
        cur.execute("TRUNCATE ref_calendar")
        cur.execute("TRUNCATE ref_day_stops")
        with cur.copy("COPY ref_day_stops (service_date, trip_id, seq, train_num, uic, arr_ts, dep_ts) FROM STDIN") as cp:
            for x in dstops: cp.write_row(x)
        cur.execute("INSERT INTO ref_loads VALUES (%s,%s,%s,%s,%s,%s)", (now, feed_version, len(routes), len(stops), len(trips), len(calendar)))
        con.commit()
        print(f"Charge en {time.time() - t0:.1f} s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
