from datetime import timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from airlock.dispatch import by_code
from airlock.forecasting import load_at
from airlock.models import DispatchState
from airlock.telemetry import control


def circuit_spacing(db, dispatch):
    starts = dispatch["starts"]
    ends = starts + timedelta(hours=dispatch["duration_hours"])
    rest = timedelta(hours=dispatch["rest_hours"])
    other_orders = db.all(
        """SELECT code, starts, duration_hours FROM dispatches
           WHERE circuit_code = %s AND state = 'published'
           ORDER BY starts, code""", (dispatch["circuit_code"],),
    )
    within_rest = False
    for other in other_orders:
        other_end = other["starts"] + timedelta(hours=other["duration_hours"])
        if starts < other_end and other["starts"] < ends:
            raise HTTPException(409, f"同一回路已有开阀令（{other['code']}）")
        if starts < other_end + rest and other["starts"] < ends + rest:
            within_rest = True
    if within_rest:
        raise HTTPException(409, f"同一回路需保留 {dispatch['rest_hours']} 小时停阀复位")


def publish(db, code, actor):
    revision = control(db, lock=True)
    db.one("SELECT code FROM dispatches WHERE code = %s FOR UPDATE", (code,))
    dispatch = by_code(db, code)
    if dispatch["state"] != DispatchState.DRAFT:
        raise HTTPException(409, "此档期已经签发或撤销")
    circuit_spacing(db, dispatch)
    claimed = dispatch["demand_lpm"] + dispatch["reserve_lpm"]
    hours = [dispatch["starts"] + timedelta(hours=i) for i in range(dispatch["duration_hours"])]
    for hour in hours:
        forecast = db.one(
            "SELECT headroom_lpm FROM flow_forecast WHERE revision = %s AND hour = %s", (revision, hour),
        )
        clock = hour.astimezone(ZoneInfo("Asia/Shanghai")).strftime("%m-%d %H:%M")
        if not forecast:
            raise HTTPException(409, f"{clock} 暂无当前版本的预测，请先刷新预测或调整档期")
        bookings = load_at(db, hour)
        free = max(0, forecast["headroom_lpm"] - sum(item["reserved_lpm"] for item in bookings))
        if claimed > free:
            raise HTTPException(409, f"{clock} 总管仅剩 {free} L/min，档期需要 {claimed} L/min")
    for hour in hours:
        db.execute(
            "INSERT INTO dispatched_hours(dispatch_code,hour,revision,reserved_lpm) VALUES (%s,%s,%s,%s)",
            (code, hour, revision, claimed),
        )
    db.execute(
        "UPDATE dispatches SET state = %s, published_by = %s, published_at = CURRENT_TIMESTAMP WHERE code = %s",
        (DispatchState.PUBLISHED, actor, code),
    )
    return by_code(db, code)


def cancel(db, code):
    control(db, lock=True)
    by_code(db, code)
    count = db.execute(
        """UPDATE dispatches SET state = %s, canceled_at = CURRENT_TIMESTAMP
           WHERE code = %s AND state = %s""",
        (DispatchState.CANCELED, code, DispatchState.PUBLISHED),
    )
    if not count:
        raise HTTPException(409, "只有已发布档期可以撤销并释放供气预算")
    return by_code(db, code)


def opening_card(db, code):
    dispatch = by_code(db, code)
    if dispatch["state"] == DispatchState.DRAFT:
        raise HTTPException(409, "班前卡需先完成档期发布")
    hours = db.all(
        """SELECT h.*, f.headroom_lpm FROM dispatched_hours h
           JOIN flow_forecast f ON f.revision = h.revision AND f.hour = h.hour
           WHERE h.dispatch_code = %s ORDER BY h.hour""",
        (code,),
    )
    return {"dispatch": dispatch, "hours": hours}
