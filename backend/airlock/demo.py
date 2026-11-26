from datetime import datetime, timedelta, timezone
from math import cos, pi, sin

from airlock.forecasting import store_fit
from airlock.telemetry import control
from airlock.versions import activate_revision

LOCAL = timezone(timedelta(hours=8))
FIRST = datetime(2026, 11, 20, 0, tzinfo=LOCAL)
CIRCUITS = [
    ("B1", "潮沟投影池", "沿岸柜 V-01", 58, 0),
    ("B3", "水母走廊气泡幕", "平台柜 V-03", 88, 1),
    ("B7", "潮汐互动帘", "潮台柜 V-07", 95, 0),
    ("B9", "深海背幕", "后厅柜 V-09", 150, 2),
]


def fixture():
    for index in range(120):
        hour = index % 24
        day = index // 24
        daily = 20 * cos((hour - 9) * pi / 12) + 11 * sin((hour - 7) * pi / 6)
        traffic = 27 if 14 <= hour <= 18 else 0
        shift = [1, -5, 2, 0, 3][day]
        cap = round(253 + daily - traffic + shift, 2)
        yield {"hour": FIRST + timedelta(hours=index), "gauge_kpa": round(170 + cap / 13, 2), "headroom_lpm": cap}


def seed(db):
    previous = control(db, lock=True)
    for circuit in CIRCUITS:
        db.execute(
            """INSERT INTO air_circuits(code,name,cabinet,demand_lpm,rest_hours) VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (code) DO NOTHING""", circuit,
        )
    samples = list(fixture())
    inserted = 0
    for row in samples:
        inserted += db.execute(
            """INSERT INTO pressure_log(hour,gauge_kpa,headroom_lpm) VALUES (%s,%s,%s)
               ON CONFLICT (hour) DO NOTHING""", (row["hour"], row["gauge_kpa"], row["headroom_lpm"]),
        )
    if inserted:
        db.execute("UPDATE feed_control SET revision = revision + %s WHERE id = 1", (inserted,))
    db.execute(
        """INSERT INTO dispatches(code,circuit_code,title,starts,duration_hours,reserve_lpm)
           VALUES ('SHIFT-25','B3','下午水母灯光讲解','2026-11-25T16:00:00+08:00',1,12)
           ON CONFLICT (code) DO NOTHING""",
    )
    if previous == 0 and inserted == len(samples):
        historic = datetime(2026, 11, 24, 16, tzinfo=LOCAL)
        store_fit(db, 96, samples[:96])
        activate_revision(db, 96)
        created = db.execute(
            """INSERT INTO dispatches(code,circuit_code,title,starts,duration_hours,reserve_lpm,
               state,published_by,published_at) VALUES ('SHIFT-24','B1','展厅预开放彩排',%s,1,12,
               'published','shift@demo.test','2026-11-24T08:00:00+08:00') ON CONFLICT (code) DO NOTHING""",
            (historic,),
        )
        if created:
            db.execute(
                """INSERT INTO dispatched_hours(dispatch_code,hour,revision,reserved_lpm)
                   VALUES ('SHIFT-24',%s,96,70)""", (historic,),
            )
    return {
        key: db.one(f"SELECT COUNT(*) AS n FROM {key}")["n"]
        for key in ("air_circuits", "pressure_log", "flow_fits", "flow_forecast", "dispatches", "dispatched_hours")
    }
