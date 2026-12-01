"""Catálogos y ajuste focalizado de tarifas como datos, no como código."""
from decimal import Decimal
from ..db import uno,todos
from ..comun import auditar,entero,exigir,numero,fecha

def catalogos(c,u):
    x={'materiales':todos(c,'SELECT id,codigo,nombre,minimo,maximo FROM material WHERE activo=1 ORDER BY id'),
       'puntos':todos(c,'SELECT * FROM punto ORDER BY id')}
    if 'INVENTARIO' in u['permisos']:
        for tabla,key in [('ubicacion','ubicaciones'),('comprador','compradores'),('procesadora','procesadoras')]:
            x[key]=todos(c,f'SELECT * FROM {tabla} ORDER BY id')
    if 'CONFIRMAR_PESO' in u['permisos']:
        x['ciudadanos']=todos(c,'SELECT u.id,u.nombre FROM ciudadano c JOIN usuario u ON u.id=c.id ORDER BY u.id')
    if 'CONFIGURAR' in u['permisos']:
        x['tarifas']=todos(c,'SELECT t.*,m.nombre FROM tarifa t JOIN material m ON m.id=t.material ORDER BY t.desde DESC,t.id DESC')
    return x

def tarifa(c,u,b):
    m=entero(b.get('material'),'material')
    exigir(uno(c,'SELECT id FROM material WHERE id=? AND activo=1',(m,)),'MATERIAL_NO_ACEPTADO','Material no habilitado.')
    tasa=str(Decimal(numero(b.get('tasa'),1000,'tasa'))/1000)
    modo=b.get('redondeo')
    exigir(modo in ('ABAJO','CERCANO','ARRIBA'),'DATO_INVALIDO','Seleccione un redondeo válido.')
    desde=fecha(b.get('desde'),'desde')
    hoy=uno(c,"SELECT date('now') hoy")['hoy']
    exigir(desde>=hoy,'VIGENCIA_INVALIDA','No se permite una vigencia retroactiva.')
    ult=uno(c,'SELECT * FROM tarifa WHERE material=? ORDER BY desde DESC LIMIT 1',(m,))
    if ult:
        exigir(desde>ult['desde'] and (not ult['hasta'] or desde>=ult['hasta']),'VIGENCIA_INVALIDA','La fecha debe ser posterior y no superponer vigencias.',409)
        if not ult['hasta']:
            c.execute('UPDATE tarifa SET hasta=? WHERE id=?',(desde,ult['id']))
    id=c.execute('INSERT INTO tarifa(material,tasa,redondeo,desde) VALUES (?,?,?,?)',(m,tasa,modo,desde)).lastrowid
    auditar(c,u,'NUEVA_TARIFA','TARIFA',id)
    return {'id':id}
