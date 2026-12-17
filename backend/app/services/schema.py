"""Atualização leve do esquema do SQLite guardado no navegador.

`db.create_all()` cria tabelas novas, mas não acrescenta colunas novas a tabelas que já existem. Os dados de cada
pessoa ficam no navegador (e em backups antigos), então, ao abrir, acrescentamos as colunas que faltam com
ALTER TABLE ... ADD COLUMN, sem apagar nada.
"""
from sqlalchemy import inspect, text

from ..extensions import db


def upgrade_schema():
    eng = db.engine
    if eng.dialect.name != "sqlite":
        return []
    insp = inspect(eng)
    feitas = []
    for table in db.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        existentes = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in existentes:
                continue
            tipo = col.type.compile(dialect=eng.dialect)
            default = ""
            if col.default is not None and getattr(col.default, "is_scalar", False):
                v = col.default.arg
                default = f" DEFAULT {1 if v is True else 0 if v is False else repr(v)}"
            with eng.begin() as conn:
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {tipo}{default}'))
            feitas.append(f"{table.name}.{col.name}")
    return feitas
