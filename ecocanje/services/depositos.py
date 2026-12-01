"""CU-03. Peso autorizado, recompensa y acreditación atómica."""
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP, ROUND_CEILING
from typing import Protocol
from ..db import uno,todos
from ..comun import auditar,cadena,entero,exigir,numero

class IFuentePeso(Protocol):
    def obtener_peso(self,c,ciudadano,punto,material): ...

class ConfirmacionManualPeso:
    def obtener_peso(self,c,ciudadano,punto,material):
        return uno(c,"""SELECT l.* FROM lectura l WHERE ciudadano=? AND punto=? AND material=?
            AND origen='MANUAL' AND fecha>=datetime('now','-30 minutes')
            AND NOT EXISTS(SELECT 1 FROM lectura x WHERE x.ciudadano=l.ciudadano AND x.punto=l.punto
              AND x.material=l.material AND x.origen=l.origen AND x.id>l.id)
            AND NOT EXISTS(SELECT 1 FROM deposito d WHERE d.lectura=l.id) LIMIT 1""",(ciudadano,punto,material))

class ValidadorDeposito:
    @staticmethod
    def material(c,id):
        m=uno(c,'SELECT * FROM material WHERE id=? AND activo=1',(id,))
        exigir(m,'MATERIAL_NO_ACEPTADO','Ese material no está habilitado.',campo='material')
        return m

    @staticmethod
    def peso(m,g):
        exigir(m['minimo']<=g<=m['maximo'],'PESO_INVALIDO',f"El peso de {m['nombre']} debe estar entre {m['minimo']/1000:g} y {m['maximo']/1000:g} kg.",campo='kg')

class CalculadoraRecompensa:
    @staticmethod
    def calcular(g,t):
        modos={'ABAJO':ROUND_FLOOR,'CERCANO':ROUND_HALF_UP,'ARRIBA':ROUND_CEILING}
        return int((Decimal(g)*Decimal(t['tasa'])/1000).to_integral_value(rounding=modos[t['redondeo']]))

class ServicioDepositos:
    fuente: IFuentePeso=ConfirmacionManualPeso()

    @staticmethod
    def contexto(c,u):
        return {'saldo':uno(c,'SELECT saldo FROM ciudadano WHERE id=?',(u,))['saldo'],
          'historial':todos(c,'''SELECT d.id,d.gramos,d.puntos,d.estado,d.fecha,m.nombre material,l.origen FROM deposito d
          JOIN material m ON m.id=d.material JOIN lectura l ON l.id=d.lectura WHERE d.ciudadano=? ORDER BY d.id DESC LIMIT 30''',(u,)),
          'fuente':'CONFIRMACION_MANUAL',
          'solicitudes':todos(c,'''SELECT s.id,s.estado,s.fecha,s.lectura,s.material,s.punto,m.nombre material_nombre,p.nombre punto_nombre FROM solicitud_peso s JOIN material m ON m.id=s.material JOIN punto p ON p.id=s.punto WHERE s.ciudadano=? ORDER BY s.id DESC LIMIT 12''',(u,))}

    @staticmethod
    def solicitar_peso(c,u,b):
        m=ValidadorDeposito.material(c,entero(b.get('material'),'material'))
        p=entero(b.get('punto'),'punto')
        exigir(uno(c,'SELECT id FROM punto WHERE id=?',(p,)),'PUNTO_INVALIDO','Seleccione un punto de recepción.')
        actual=uno(c,"SELECT id FROM solicitud_peso WHERE ciudadano=? AND material=? AND punto=? AND estado='PENDIENTE'",(u,m['id'],p))
        exigir(not actual,'SOLICITUD_DUPLICADA','Ya existe una solicitud pendiente para este material y punto.',409)
        solicitud=c.execute('INSERT INTO solicitud_peso(ciudadano,punto,material) VALUES (?,?,?)',(u,p,m['id'])).lastrowid
        auditar(c,u,'SOLICITAR_PESO','SOLICITUD_PESO',solicitud)
        return {'id':solicitud,'estado':'PENDIENTE'}

    @staticmethod
    def solicitudes_pendientes(c):
        return {'filas':todos(c,'''SELECT s.id,s.ciudadano,s.material,s.punto,s.fecha,u.nombre ciudadano_nombre,m.nombre material_nombre,p.nombre punto_nombre FROM solicitud_peso s JOIN usuario u ON u.id=s.ciudadano JOIN material m ON m.id=s.material JOIN punto p ON p.id=s.punto WHERE s.estado='PENDIENTE' ORDER BY s.id ASC LIMIT 50''')}

    @staticmethod
    def confirmar_peso(c,u,b):
        solicitud=None
        if b.get('solicitud') is not None:
            sid=entero(b.get('solicitud'),'solicitud')
            solicitud=uno(c,"SELECT * FROM solicitud_peso WHERE id=? AND estado='PENDIENTE'",(sid,))
            exigir(solicitud,'SOLICITUD_NO_DISPONIBLE','Esta solicitud ya fue atendida o no existe.',409)
        ciudadano=solicitud['ciudadano'] if solicitud else entero(b.get('ciudadano'),'ciudadano')
        exigir(uno(c,'SELECT id FROM ciudadano WHERE id=?',(ciudadano,)),'CIUDADANO_NO_EXISTE','Seleccione un ciudadano.')
        m=ValidadorDeposito.material(c,solicitud['material'] if solicitud else entero(b.get('material'),'material'))
        p=solicitud['punto'] if solicitud else entero(b.get('punto'),'punto')
        exigir(uno(c,'SELECT id FROM punto WHERE id=?',(p,)),'PUNTO_INVALIDO','Seleccione un punto de recepción.')
        g=numero(b.get('kg'),1000,'kg',codigo='PESO_INVALIDO')
        ValidadorDeposito.peso(m,g)
        motivo=cadena(b.get('motivo',''),'motivo',True)
        id=c.execute("INSERT INTO lectura(ciudadano,punto,material,gramos,origen,operador,motivo) VALUES (?,?,?,?,'MANUAL',?,?)",(ciudadano,p,m['id'],g,u,motivo)).lastrowid
        if solicitud:
            c.execute("UPDATE solicitud_peso SET estado='CONFIRMADA',lectura=?,confirmada=CURRENT_TIMESTAMP WHERE id=?",(id,solicitud['id']))
        auditar(c,u,'CONFIRMAR_PESO','LECTURA',id)
        return {'id':id,'gramos':g,'origen':'MANUAL'}

    @classmethod
    def previsualizar(cls,c,u,b):
        m=ValidadorDeposito.material(c,entero(b.get('material'),'material'))
        p=entero(b.get('punto'),'punto')
        exigir(uno(c,'SELECT id FROM punto WHERE id=?',(p,)),'PUNTO_INVALIDO','Seleccione un punto de recepción.')
        l=cls.fuente.obtener_peso(c,u,p,m['id'])
        exigir(l,'CONFIRMACION_REQUERIDA','Solicite al operador un peso confirmado para este material y punto.',409)
        ValidadorDeposito.peso(m,l['gramos'])
        t=uno(c,"SELECT * FROM tarifa WHERE material=? AND desde<=date('now') AND (hasta IS NULL OR hasta>date('now'))",(m['id'],))
        exigir(t,'TARIFA_NO_VIGENTE','El material no tiene una tarifa vigente.',409)
        return {'lectura':l['id'],'gramos':l['gramos'],'origen':l['origen'],'tarifa':t['id'],'tasa':t['tasa'],'redondeo':t['redondeo'],'puntos':CalculadoraRecompensa.calcular(l['gramos'],t)}

    @classmethod
    def confirmar_deposito(cls,c,u,b):
        exigir(not uno(c,'SELECT id FROM deposito WHERE ciudadano=? AND lectura=?',(u,entero(b.get('lectura'),'lectura'))),'LECTURA_UTILIZADA','Esta lectura ya se utilizó en un depósito.',409)
        r=cls.previsualizar(c,u,b)
        # El resumen del cliente confirma lo mostrado, nunca determina peso ni puntos.
        exigir(all(b.get(k)==r[k] for k in r),'RESUMEN_CAMBIO','Cambió la lectura o tarifa. Revise el nuevo resumen antes de registrar.',409,resumen=r)
        nota=cadena(b.get('nota',''),'nota')
        id=c.execute('INSERT INTO deposito(ciudadano,lectura,punto,material,gramos,tarifa,tasa,redondeo,puntos,nota) VALUES (?,?,?,?,?,?,?,?,?,?)',
            (u,r['lectura'],b['punto'],b['material'],r['gramos'],r['tarifa'],r['tasa'],r['redondeo'],r['puntos'],nota)).lastrowid
        c.execute('UPDATE ciudadano SET saldo=saldo+? WHERE id=?',(r['puntos'],u))
        saldo=uno(c,'SELECT saldo FROM ciudadano WHERE id=?',(u,))['saldo']
        c.execute('INSERT INTO movimiento_puntos(ciudadano,deposito,puntos,saldo) VALUES (?,?,?,?)',(u,id,r['puntos'],saldo))
        auditar(c,u,'REGISTRAR_DEPOSITO','DEPOSITO',id)
        return {'id':id,'puntos':r['puntos'],'saldo':saldo,'gramos':r['gramos']}
