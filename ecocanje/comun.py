"""Validadores y bitácora compartidos."""
from decimal import Decimal, InvalidOperation
from datetime import date

class ReglaError(Exception):
    def __init__(self,codigo,mensaje,status=422,**datos):
        super().__init__(mensaje)
        self.codigo,self.status,self.datos=codigo,status,datos

def exigir(cond,codigo,mensaje,status=422,**datos):
    if not cond:
        raise ReglaError(codigo,mensaje,status,**datos)

def numero(v, escala, campo, cero=False, codigo='DATO_INVALIDO'):
    try:
        d=Decimal(str(v))
        unidades=d*escala
        valido=d.is_finite() and (d>=0 if cero else d>0) and d<=1000000 and unidades==unidades.to_integral_value()
    except (InvalidOperation, ValueError, OverflowError):
        valido=False
    exigir(valido,codigo,'Indique un valor válido para '+campo+'.',campo=campo)
    return int(unidades)

def entero(v,campo='id'):
    exigir(type(v) is int and 0<v<=2147483647,'DATO_INVALIDO','Seleccione un valor válido.',campo=campo)
    return v

def cadena(v,campo,obligatorio=False,maximo=350):
    exigir(isinstance(v,str),'DATO_INVALIDO','Ingrese texto válido.',campo=campo)
    v=v.strip()
    exigir(len(v)<=maximo and (v or not obligatorio),'DATO_INVALIDO','Complete el campo con la longitud permitida.',campo=campo)
    return v

def fecha(v,campo='fecha'):
    try:
        d=date.fromisoformat(v)
        if str(d)==v:
            return v
    except (TypeError,ValueError):
        pass
    raise ReglaError('FECHA_INVALIDA','Use una fecha válida (AAAA-MM-DD).',campo=campo)

def auditar(c,usuario,accion,entidad,id=None,resultado='OK',detalle=''):
    c.execute('INSERT INTO bitacora(usuario,accion,entidad,entidad_id,resultado,detalle) VALUES (?,?,?,?,?,?)',(usuario,accion,entidad,id,resultado,detalle))

def paginar(q):
    def valor(k,d):
        v=str(q.get(k,d))
        exigir(v.isascii() and v.isdecimal() and 0<int(v)<=100000,'PAGINA_INVALIDA','Página o tamaño no válido.')
        return int(v)
    return valor('pagina',1),min(valor('tamano',20),50)
