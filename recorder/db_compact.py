"""Nettoyage ponctuel de la base : rend au disque la place des lignes mortes (VACUUM FULL) et vide ref_calendar,
que plus rien ne lit. Ne supprime aucune donnee utile. N'affiche que des tailles (les journaux GitHub sont publics).
Chaque table est verrouillee quelques secondes ; si l'enregistreur la tient, on passe a la suivante (lock_timeout)."""
import os, time
import psycopg

SIZE = "SELECT pg_size_pretty(pg_database_size(current_database()))"
TABLES = ["ref_day_stops", "ref_trips", "ref_stops", "ref_routes", "stop_updates", "idfm_stop_updates",
          "idfm_metro_hourly", "trains", "idfm_trains", "observations", "idfm_observations", "alerts",
          "idfm_disruption_stops", "idfm_disruptions"]

# Verifie d'abord la table temporaire de bulk_upsert (ON COMMIT DELETE ROWS) : remplie, lue, puis vide apres le commit.
with psycopg.connect(os.environ["DATABASE_URL"]) as t:
    t.execute("CREATE TEMP TABLE IF NOT EXISTS tmp_check ON COMMIT DELETE ROWS AS SELECT train_num, service_date FROM trains WITH NO DATA")
    t.execute("INSERT INTO tmp_check VALUES ('x', 'y')"); n1 = t.execute("SELECT COUNT(*) FROM tmp_check").fetchone()[0]; t.commit()
    n2 = t.execute("SELECT COUNT(*) FROM tmp_check").fetchone()[0]
    print(f"test table temporaire : {n1} ligne avant commit, {n2} apres ->", "OK" if (n1, n2) == (1, 0) else "ECHEC", flush=True)
    if (n1, n2) != (1, 0): raise SystemExit(1)

con = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
con.execute("SET lock_timeout = '10s'"); con.execute("SET statement_timeout = '5min'")
print("avant :", con.execute(SIZE).fetchone()[0], flush=True)
con.execute("TRUNCATE ref_calendar"); print("ref_calendar videe (inutilisee)", flush=True)
for t in TABLES:
    before = con.execute("SELECT pg_total_relation_size(%s::regclass)", (t,)).fetchone()[0]
    t0 = time.time()
    try:
        con.execute(f"VACUUM (FULL, ANALYZE) {t}")
    except Exception as e:
        print(f"  {t:22} ignoree : {str(e).splitlines()[0][:100]}", flush=True); continue
    after = con.execute("SELECT pg_total_relation_size(%s::regclass)", (t,)).fetchone()[0]
    print(f"  {t:22} {before/1e6:6.1f} Mo -> {after/1e6:6.1f} Mo ({time.time()-t0:.1f} s)", flush=True)
print("apres :", con.execute(SIZE).fetchone()[0], flush=True)
print("tables temporaires de l'enregistreur (liberees a sa prochaine relance) :", con.execute(
    "SELECT pg_size_pretty(COALESCE(SUM(pg_total_relation_size(c.oid)), 0)) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname LIKE 'pg_temp%' AND c.relkind = 'r'").fetchone()[0])
con.close()
