from fastapi import APIRouter, Depends

from airlock.circuits import add_circuit, circuits
from airlock.demo import seed
from airlock.dispatch import add, adjust, board
from airlock.forecasting import calculate, current_forecast
from airlock.release import cancel, opening_card, publish
from airlock.schemas import CircuitForm, DispatchAdjustment, DispatchForm, ReadingForm
from airlock.telemetry import check_series, control, readings, record
from infra.auth import access
from infra.db import tx
from infra.queue import enqueue

router = APIRouter(dependencies=[Depends(access())])
operator = access("operator", "admin")
supervisor = access("admin")
JOBS = {"hourly-holt-winters": calculate}


@router.get("/circuits")
def circuit_index():
    with tx() as db:
        return circuits(db)


@router.post("/circuits", status_code=201, dependencies=[Depends(operator)])
def register_circuit(form: CircuitForm):
    with tx() as db:
        return add_circuit(db, form)


@router.get("/readings")
def history():
    with tx() as db:
        revision = control(db, lock=True)
        return {"revision": revision, "readings": readings(db)}


@router.post("/readings", status_code=201, dependencies=[Depends(operator)])
def add_reading(form: ReadingForm):
    with tx() as db:
        return record(db, form)


@router.get("/flow-estimate")
def flow_estimate():
    with tx() as db:
        return current_forecast(db)


@router.post("/flow-estimate", status_code=202, dependencies=[Depends(operator)])
def forecast_day():
    with tx() as db:
        revision = control(db, lock=True)
        check_series(readings(db))
    return {"job_id": enqueue("hourly-holt-winters", {"revision": revision})}


@router.get("/dispatch")
def dispatch_index():
    with tx() as db:
        return board(db)


@router.post("/dispatch", status_code=201, dependencies=[Depends(operator)])
def make_dispatch(form: DispatchForm):
    with tx() as db:
        return add(db, form)


@router.patch("/dispatch/{code}", dependencies=[Depends(operator)])
def adjust_dispatch(code: str, form: DispatchAdjustment):
    with tx() as db:
        return adjust(db, code, form)


@router.post("/dispatch/{code}/publish")
def release_dispatch(code: str, user=Depends(supervisor)):
    with tx() as db:
        return publish(db, code, user["email"])


@router.post("/dispatch/{code}/cancel", dependencies=[Depends(supervisor)])
def cancel_dispatch(code: str):
    with tx() as db:
        return cancel(db, code)


@router.get("/opening/{code}")
def read_card(code: str):
    with tx() as db:
        return opening_card(db, code)
