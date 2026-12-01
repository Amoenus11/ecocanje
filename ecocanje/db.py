"""Conexiones, transacciones e inicialización de la base relacional."""
import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

BASE = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get('ECO_DB', BASE / 'var' / 'ecocanje.sqlite3'))

# Hash PBKDF2: la contraseña del operador NO se almacena en texto plano.
OPERADOR_CORREO = 'luispreciado@ecocanje.com'
OPERADOR_CLAVE_HASH = '582aaa5498d4c9bd3fc0033441ebbe53:b61134ff53ad937f079b5afeef14a81cbf352eb71e88c874f2fb96ff4e2f992a'

def conectar(path=None):
    c = sqlite3.connect(path or DB, isolation_level=None, timeout=4)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

@contextmanager
def transaccion(c, escritura=True):
    c.execute('BEGIN IMMEDIATE' if escritura else 'BEGIN')
    try:
        yield
        c.commit()
    except BaseException:
        c.rollback()
        raise

def iniciar(path=None):
    from .seguridad import hash_clave
    path = Path(path or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    with cierre(path) as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript((BASE/'data/schema.sql').read_text(encoding='utf-8'))
        for tabla in ('bitacora','movimiento_lote','movimiento_puntos','lectura'):
            for accion in ('UPDATE','DELETE'):
                c.execute(f"CREATE TRIGGER IF NOT EXISTS solo_insercion_{tabla}_{accion} BEFORE {accion} ON {tabla} BEGIN SELECT RAISE(ABORT,'Historial inmutable'); END")
        with transaccion(c):
            # Migración única: actualiza la cuenta demo de operador en bases existentes.
            # No sobrescribe credenciales posteriores ni crea operadores adicionales.
            c.execute('''UPDATE usuario SET correo=?, clave=?
                         WHERE id=2 AND rol='OPERADOR' AND correo='operador@ecocanje.test' ''',
                      (OPERADOR_CORREO, OPERADOR_CLAVE_HASH))
            if c.execute('SELECT 1 FROM usuario LIMIT 1').fetchone():
                return
            for sql in (BASE/'data/demo.sql').read_text(encoding='utf-8').split(';'):
                if sql.strip():
                    c.execute(sql)
            cuentas = [(1,'ciudadana','Ana (demo)','CIUDADANO'),(2,'operador','Cesar (demo)','OPERADOR'),(3,'inventario','Guillermo (demo)','INVENTARIO'),(4,'sistema','Soporte (demo)','SISTEMA'),(5,'ciudadano2','Diego (demo)','CIUDADANO')]
            c.executemany('INSERT INTO usuario VALUES (?,?,?,?,?)', [(i,OPERADOR_CORREO if r=='OPERADOR' else n+'@ecocanje.test',nom,r,OPERADOR_CLAVE_HASH if r=='OPERADOR' else hash_clave('EcoDemo26!')) for i,n,nom,r in cuentas])
            c.executemany('INSERT INTO ciudadano(id) VALUES (?)',[(1,),(5,)])

@contextmanager
def cierre(path=None):
    c = conectar(path)
    try:
        yield c
    finally:
        c.close()

def uno(c, sql, args=()):
    row = c.execute(sql,args).fetchone()
    return dict(row) if row else None

def todos(c, sql, args=()):
    return [dict(row) for row in c.execute(sql,args)]
