from fastapi import HTTPException


def circuits(db):
    return db.all("SELECT * FROM air_circuits ORDER BY code")


def circuit_by_code(db, code):
    row = db.one("SELECT * FROM air_circuits WHERE code = %s", (code,))
    if not row:
        raise HTTPException(404, "演示回路未登记")
    return row


def add_circuit(db, form):
    count = db.execute(
        """INSERT INTO air_circuits(code,name,cabinet,demand_lpm,rest_hours) VALUES (%s,%s,%s,%s,%s)
           ON CONFLICT (code) DO NOTHING""",
        (form.code, form.name, form.cabinet, form.demand_lpm, form.rest_hours),
    )
    if not count:
        raise HTTPException(409, "演示回路编号已登记")
    return circuit_by_code(db, form.code)
