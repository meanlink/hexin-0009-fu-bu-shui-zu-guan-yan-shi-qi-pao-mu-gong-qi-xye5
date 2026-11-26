from fastapi import HTTPException

from airlock.circuits import circuit_by_code
from airlock.models import DispatchState


def dispatcher_query():
    return """SELECT d.*, c.name AS circuit_name, c.cabinet, c.demand_lpm, c.rest_hours
              FROM dispatches d JOIN air_circuits c ON c.code = d.circuit_code"""


def by_code(db, code):
    row = db.one(dispatcher_query() + " WHERE d.code = %s", (code,))
    if not row:
        raise HTTPException(404, "供气档期未登记")
    return row


def board(db):
    return db.all(dispatcher_query() + " ORDER BY d.starts DESC, d.code")


def add(db, form):
    circuit_by_code(db, form.circuit_code)
    count = db.execute(
        """INSERT INTO dispatches(code,circuit_code,title,starts,duration_hours,reserve_lpm)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (code) DO NOTHING""",
        (form.code, form.circuit_code, form.title, form.starts, form.duration_hours, form.reserve_lpm),
    )
    if not count:
        raise HTTPException(409, "档期编号重复")
    return by_code(db, form.code)


def adjust(db, code, form):
    by_code(db, code)
    count = db.execute(
        """UPDATE dispatches SET starts = %s, duration_hours = %s, reserve_lpm = %s
           WHERE code = %s AND state = %s""",
        (form.starts, form.duration_hours, form.reserve_lpm, code, DispatchState.DRAFT),
    )
    if not count:
        raise HTTPException(409, "只有未发布草稿可调整余量或档期")
    return by_code(db, code)
