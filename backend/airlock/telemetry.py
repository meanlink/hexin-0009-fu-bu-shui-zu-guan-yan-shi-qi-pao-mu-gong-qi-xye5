from datetime import timedelta

from fastapi import HTTPException

from airlock.models import MAX_READINGS, MIN_READINGS


def control(db, lock=False):
    query = "SELECT revision FROM feed_control WHERE id = 1"
    return db.one(query + (" FOR UPDATE" if lock else ""))["revision"]


def readings(db):
    return list(reversed(db.all(
        "SELECT * FROM pressure_log ORDER BY hour DESC LIMIT %s", (MAX_READINGS,),
    )))


def record(db, form):
    revision = control(db, lock=True)
    count = db.execute(
        """INSERT INTO pressure_log(hour, gauge_kpa, headroom_lpm) VALUES (%s,%s,%s)
           ON CONFLICT (hour) DO NOTHING""",
        (form.hour, form.gauge_kpa, form.headroom_lpm),
    )
    if not count:
        raise HTTPException(409, "该小时已入表，避免重复采样覆盖")
    db.execute("UPDATE feed_control SET revision = revision + 1 WHERE id = 1")
    # Any calculation still marked as an unpublished trial is now stale.
    db.execute(
        "UPDATE forecast_releases SET state = 'stale' WHERE state = 'trial'"
    )
    return {"revision": revision + 1, "hour": form.hour}


def check_series(rows):
    if len(rows) < MIN_READINGS:
        raise HTTPException(409, f"至少输入连续 {MIN_READINGS} 小时的余量历史")
    for left, right in zip(rows, rows[1:]):
        if right["hour"] - left["hour"] != timedelta(hours=1):
            raise HTTPException(409, f"{left['hour'].isoformat()} 后的压力记录断档，需补采样")
