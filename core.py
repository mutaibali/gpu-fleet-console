"""GPU inventory, capacity allocation, and usage metering."""
import time

TITLE = "GPU Fleet Console"


def setup(db):
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS pools (
            name TEXT PRIMARY KEY, cluster TEXT NOT NULL, model TEXT NOT NULL,
            kind TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity > 0));
        CREATE TABLE IF NOT EXISTS allocations (
            id INTEGER PRIMARY KEY, pool TEXT REFERENCES pools(name) NOT NULL,
            owner TEXT NOT NULL, units INTEGER NOT NULL CHECK(units > 0),
            started REAL NOT NULL, ended REAL);
        INSERT OR IGNORE INTO pools VALUES
          ('mesa-a100', 'Mesa', 'A100', 'Bare metal', 32),
          ('mesa-h100', 'Mesa', 'H100', 'Bare metal', 24),
          ('orbit-l40s', 'Orbit', 'L40S', 'Virtual machine', 16);
        CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY);
    """)
    if db.execute("INSERT OR IGNORE INTO metadata VALUES ('seeded')").rowcount:
        db.executemany("INSERT INTO allocations(pool, owner, units, started) VALUES (?, ?, ?, ?)",
                       [(pool, owner, units, time.time()-age)
                        for pool, owner, units, age in [
                            ('mesa-a100', 'vision-training', 12, 14400),
                            ('mesa-h100', 'inference-core', 8, 7200),
                            ('orbit-l40s', 'embedding-lab', 4, 3600)]])


def snapshot(db):
    pools = db.execute("""
        SELECT p.*, COALESCE(SUM(a.units), 0) AS used FROM pools p
        LEFT JOIN allocations a ON a.pool=p.name AND a.ended IS NULL GROUP BY p.name
    """).fetchall()
    allocations = db.execute("SELECT * FROM allocations ORDER BY id DESC LIMIT 25").fetchall()
    usage = db.execute("SELECT COALESCE(SUM(units*(COALESCE(ended, ?) - started)/3600), 0) FROM allocations",
                       (time.time(),)).fetchone()[0]
    capacity = sum(p["capacity"] for p in pools)
    used = sum(p["used"] for p in pools)
    return {
        "metrics": [["Total GPUs", capacity], ["Allocated GPUs", used],
                    ["Free GPUs", capacity-used], ["GPU-hours", round(usage, 1)]],
        "tables": [
            {"title": "Node pools", "headers": ["Pool", "Cluster", "Accelerator", "Provisioning", "Allocated"],
             "rows": [[p["name"], p["cluster"], p["model"], p["kind"], f'{p["used"]} / {p["capacity"]}'] for p in pools]},
            {"title": "Allocations", "headers": ["ID", "Workload", "Pool", "GPUs", "Status"],
             "rows": [[a["id"], a["owner"], a["pool"], a["units"],
                       "Released" if a["ended"] else "Active"] for a in allocations]}]}


def change(db, data):
    action = data.get("action")
    if action == "release":
        identifier = int(data.get("id", 0))
        result = db.execute("UPDATE allocations SET ended=? WHERE id=? AND ended IS NULL",
                            (time.time(), identifier))
        return (200, {"message": "Allocation released"}) if result.rowcount else (404, {"error": "Active allocation not found"})
    if action != "allocate":
        return 400, {"error": "Unknown action"}
    pool, owner = data.get("pool"), data.get("owner")
    units = int(data.get("units", 0))
    if not isinstance(owner, str) or not owner.strip() or len(owner) > 80 or units < 1:
        return 400, {"error": "Enter a workload name and a positive GPU count"}
    row = db.execute("""
        SELECT p.capacity - COALESCE(SUM(a.units), 0) FROM pools p
        LEFT JOIN allocations a ON a.pool=p.name AND a.ended IS NULL
        WHERE p.name=? GROUP BY p.name
    """, (pool,)).fetchone()
    if row is None:
        return 404, {"error": "Pool not found"}
    if units > row[0]:
        return 409, {"error": f"Only {row[0]} GPUs available"}
    cursor = db.execute("INSERT INTO allocations(pool, owner, units, started) VALUES (?, ?, ?, ?)",
                        (pool, owner.strip(), units, time.time()))
    return 201, {"message": f"Created allocation #{cursor.lastrowid}", "id": cursor.lastrowid}
