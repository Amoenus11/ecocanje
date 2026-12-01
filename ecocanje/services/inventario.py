"""CU-07 y operaciones de lotes utilizadas por CU-08."""
from ..db import uno,todos
from ..comun import auditar,cadena,entero,exigir,fecha,numero,paginar

OPERABLES={'ABIERTO','DISPONIBLE'}
TRANSICIONES={
 'ABIERTO':{'DISPONIBLE','EN_PROCESAMIENTO'},'DISPONIBLE':{'EN_PROCESAMIENTO','RESERVADO'},
 'EN_PROCESAMIENTO':{'DISPONIBLE'},'RESERVADO':{'DISPONIBLE','DESPACHADO'},
 'DESPACHADO':{'VENDIDO','DISPONIBLE'},'VENDIDO':set()}

class Lote:
    @staticmethod
    def puede_cambiar_a(actual,destino):
        exigir(destino in TRANSICIONES[actual],'TRANSICION_NO_PERMITIDA',f"No se permite pasar de {actual} a {destino}.",409)

    @staticmethod
    def aplicar_movimiento(peso,delta):
        exigir(peso+delta>=0,'PESO_EXCEDE_EXISTENCIA','El peso indicado supera la existencia del lote.')
        return peso+delta

class ServicioInventario:
    @staticmethod
    def pendientes(c,q):
        pagina,n=paginar(q)
        filtros=['d.estado=\'RECIBIDO\'']
        args=[]
        for campo,col in [('material','d.material'),('punto','d.punto'),('desde','date(d.fecha)'),('hasta','date(d.fecha)')]:
            if q.get(campo):
                v=q[campo]
                if campo in {'desde','hasta'}:
                    v=fecha(v,campo)
                else:
                    exigir(v.isascii() and v.isdecimal() and len(v)<=10,'DATO_INVALIDO','Filtro inválido.')
                    v=entero(int(v),campo)
                filtros.append(col+{'desde':'>=','hasta':'<='}.get(campo,'=')+'?')
                args.append(v)
        rows=todos(c,'''SELECT d.id,d.material,d.gramos,d.fecha,m.nombre material_nombre,p.nombre punto_nombre
          FROM deposito d JOIN material m ON m.id=d.material JOIN punto p ON p.id=d.punto WHERE '''+' AND '.join(filtros)+
          ' ORDER BY d.id DESC LIMIT ? OFFSET ?',(*args,n+1,(pagina-1)*n))
        return {'filas':rows[:n],'pagina':pagina,'mas':len(rows)>n}

    @staticmethod
    def listar(c,q):
        p,n=paginar(q)
        estado=q.get('estado','')
        exigir(not estado or estado in TRANSICIONES,'DATO_INVALIDO','Estado de lote no válido.')
        material=q.get('material','')
        if material:
            exigir(material.isascii() and material.isdecimal() and len(material)<=10,'DATO_INVALIDO','Material no válido.')
            material=entero(int(material),'material')
        rows=todos(c,'''SELECT l.*,m.nombre material_nombre,u.nombre ubicacion_nombre FROM lote l
          JOIN material m ON m.id=l.material JOIN ubicacion u ON u.id=l.ubicacion
          WHERE (?='' OR l.estado=?) AND (?='' OR l.material=?) ORDER BY l.id DESC LIMIT ? OFFSET ?''',(estado,estado,material,material,n+1,(p-1)*n))
        return {'filas':rows[:n],'pagina':p,'mas':len(rows)>n}

    @staticmethod
    def lote(c,id):
        l=uno(c,'SELECT * FROM lote WHERE id=?',(id,))
        exigir(l,'LOTE_NO_EXISTE','No se encontró el lote.',404)
        return l

    @classmethod
    def detalle(cls,c,id):
        l=cls.lote(c,id)
        l['movimientos']=todos(c,'''SELECT m.*,u.nombre responsable,o.nombre ubicacion_origen,d.nombre ubicacion_destino
          FROM movimiento_lote m JOIN usuario u ON u.id=m.usuario LEFT JOIN ubicacion o ON o.id=m.origen
          LEFT JOIN ubicacion d ON d.id=m.destino WHERE lote=? ORDER BY m.id DESC''',(id,))
        l['actividades']=todos(c,'''SELECT a.id,a.tipo,a.detalle,a.fecha,a.retorno,u.nombre responsable,p.nombre empresa
          FROM actividad a JOIN usuario u ON u.id=a.responsable LEFT JOIN procesadora p ON p.id=a.empresa WHERE lote=? ORDER BY a.id DESC''',(id,))
        return l

    @staticmethod
    def catalogo(c,tabla,id):
        assert tabla in {'ubicacion','material','procesadora','comprador'}
        v=entero(id,tabla)
        exigir(uno(c,f'SELECT id FROM {tabla} WHERE id=?',(v,)),'CATALOGO_INVALIDO',f"Seleccione una opción válida de {tabla}.",campo=tabla)
        return v

    @classmethod
    def crear(cls,c,u,b):
        m=cls.catalogo(c,'material',b.get('material'))
        exigir(uno(c,'SELECT id FROM material WHERE id=? AND activo=1',(m,)),'MATERIAL_NO_ACEPTADO','Material inactivo.')
        p=cls.catalogo(c,'ubicacion',b.get('ubicacion'))
        id=c.execute('INSERT INTO lote(material,ubicacion) VALUES (?,?)',(m,p)).lastrowid
        auditar(c,u,'CREAR_LOTE','LOTE',id)
        return cls.lote(c,id)

    @staticmethod
    def movimiento(c,l,u,t,g,peso,destino=None,deposito=None,orden=None,nota=''):
        c.execute('INSERT INTO movimiento_lote(lote,usuario,tipo,gramos,peso_resultante,origen,destino,deposito,orden,detalle) VALUES (?,?,?,?,?,?,?,?,?,?)',
           (l['id'],u,t,g,peso,l['ubicacion'],destino,deposito,orden,nota))

    @classmethod
    def asignar(cls,c,u,id,b):
        l=cls.lote(c,id)
        exigir(l['estado']=='ABIERTO','MATERIAL_INCOMPATIBLE','El lote no admite nuevas entradas.')
        ids=b.get('depositos')
        exigir(isinstance(ids,list) and 0<len(ids)<=100,'DATO_INVALIDO','Seleccione de 1 a 100 depósitos.')
        ids=[entero(i,'depositos') for i in ids]
        exigir(len(set(ids))==len(ids),'DEPOSITO_YA_ASIGNADO','No repita depósitos.',409)
        peso=l['gramos']
        for d in ids:
            dep=uno(c,'SELECT * FROM deposito WHERE id=?',(d,))
            exigir(dep,'DEPOSITO_NO_EXISTE','No se encontró el depósito.',404)
            exigir(dep['material']==l['material'],'MATERIAL_INCOMPATIBLE','Todos los depósitos deben ser del mismo material.')
            exigir(dep['estado']=='RECIBIDO','DEPOSITO_YA_ASIGNADO','Uno de los depósitos ya está asignado.',409)
            peso+=dep['gramos']
            c.execute("UPDATE deposito SET estado='ASIGNADO',lote=? WHERE id=?",(id,d))
            cls.movimiento(c,l,u,'ENTRADA',dep['gramos'],peso,l['ubicacion'],deposito=d)
        c.execute('UPDATE lote SET gramos=? WHERE id=?',(peso,id))
        auditar(c,u,'ASIGNAR_DEPOSITOS','LOTE',id,detalle=', '.join(map(str,ids)))
        return cls.lote(c,id)

    @classmethod
    def registrar_movimiento(cls,c,u,id,b):
        l=cls.lote(c,id)
        exigir(l['estado'] in OPERABLES,'TRANSICION_NO_PERMITIDA','Solo puede mover lotes abiertos o disponibles.',409)
        g=numero(b.get('kg'),1000,'kg')
        exigir(g<=l['gramos'],'PESO_EXCEDE_EXISTENCIA','El peso indicado supera la existencia del lote.')
        tipo=b.get('tipo')
        destino=l['ubicacion']
        peso=l['gramos']
        if tipo=='TRASLADO':
            destino=cls.catalogo(c,'ubicacion',b.get('ubicacion'))
            exigir(destino!=l['ubicacion'] and g==peso,'TRASLADO_INCOMPLETO','Traslade el peso completo a otra ubicación.')
        elif tipo=='MERMA':
            peso=Lote.aplicar_movimiento(peso,-g)
            exigir(l['estado']!='DISPONIBLE' or peso>0,'TRANSICION_NO_PERMITIDA','Un lote disponible debe conservar peso positivo.',409)
        else:
            exigir(False,'MOVIMIENTO_INVALIDO','Seleccione traslado o merma.')
        nota=cadena(b.get('nota',''),'nota',tipo=='MERMA')
        cls.movimiento(c,l,u,tipo,g,peso,destino,nota=nota)
        c.execute('UPDATE lote SET gramos=?,ubicacion=? WHERE id=?',(peso,destino,id))
        auditar(c,u,tipo,'LOTE',id)
        return cls.lote(c,id)

    @classmethod
    def procesar(cls,c,u,id,b):
        l=cls.lote(c,id)
        exigir(l['estado'] in OPERABLES and l['gramos']>0,'TRANSICION_NO_PERMITIDA','El procesamiento requiere un lote abierto o disponible con peso.',409)
        tipo=b.get('tipo')
        exigir(tipo in ('INTERNO','EXTERNO'),'DATO_INVALIDO','Seleccione un tipo de procesamiento.')
        empresa=cls.catalogo(c,'procesadora',b.get('empresa')) if tipo=='EXTERNO' else None
        nota=cadena(b.get('nota',''),'nota',True)
        c.execute('INSERT INTO actividad(lote,responsable,tipo,empresa,detalle) VALUES (?,?,?,?,?)',(id,u,tipo,empresa,nota))
        cls.movimiento(c,l,u,'ENVIO_PROCESAMIENTO' if empresa else 'PROCESAMIENTO_INTERNO',l['gramos'],l['gramos'],None if empresa else l['ubicacion'],nota=nota)
        if empresa:
            cls.estado(c,l,'EN_PROCESAMIENTO')
        auditar(c,u,'PROCESAMIENTO_'+tipo,'LOTE',id)
        return cls.lote(c,id)

    @classmethod
    def retorno(cls,c,u,id,b):
        l=cls.lote(c,id)
        Lote.puede_cambiar_a(l['estado'],'DISPONIBLE')
        a=uno(c,"SELECT id FROM actividad WHERE lote=? AND tipo='EXTERNO' AND retorno IS NULL ORDER BY id DESC LIMIT 1",(id,))
        exigir(a and l['estado']=='EN_PROCESAMIENTO','TRANSICION_NO_PERMITIDA','El lote no tiene un envío externo pendiente.',409)
        g=numero(b.get('kg'),1000,'kg')
        exigir(g<=l['gramos'],'PESO_EXCEDE_EXISTENCIA','El retorno no puede superar el peso enviado.')
        p=cls.catalogo(c,'ubicacion',b.get('ubicacion'))
        cls.movimiento(c,l,u,'RETORNO_PROCESAMIENTO',g,g,p,nota=f"Merma del proceso: {(l['gramos']-g)/1000:g} kg.")
        c.execute('UPDATE lote SET gramos=?,ubicacion=? WHERE id=?',(g,p,id))
        c.execute('UPDATE actividad SET retorno=CURRENT_TIMESTAMP WHERE id=?',(a['id'],))
        cls.estado(c,l,'DISPONIBLE')
        auditar(c,u,'RETORNO_PROCESAMIENTO','LOTE',id)
        return cls.lote(c,id)

    @staticmethod
    def estado(c,l,destino):
        Lote.puede_cambiar_a(l['estado'],destino)
        c.execute('UPDATE lote SET estado=? WHERE id=?',(destino,l['id']))

    @classmethod
    def habilitar(cls,c,u,id,b,permisos):
        l=cls.lote(c,id)
        destino=b.get('estado')
        nota=cadena(b.get('justificacion',''),'justificacion')
        if l['estado']=='DISPONIBLE' and destino=='ABIERTO':
            exigir('CORREGIR_LOTE' in permisos,'ACCESO_DENEGADO','Solo un administrador del sistema puede reabrir este lote.',403)
            exigir(nota,'DATO_INVALIDO','Indique el motivo de la reapertura.',campo='justificacion')
            c.execute("UPDATE lote SET estado='ABIERTO' WHERE id=?",(id,))
            auditar(c,u,'CORREGIR_ESTADO','LOTE',id,detalle=nota)
        else:
            exigir(destino=='DISPONIBLE' and l['estado']=='ABIERTO' and l['gramos']>0,'TRANSICION_NO_PERMITIDA','Solo se habilita un lote abierto con peso positivo. Las ventas y el retorno tienen su propio flujo.',409)
            cls.estado(c,l,destino)
            auditar(c,u,'HABILITAR_LOTE','LOTE',id,detalle=nota)
        return cls.lote(c,id)

    @classmethod
    def disponible(cls,c,id,g):
        l=cls.lote(c,id)
        exigir(l['estado']=='DISPONIBLE' and l['gramos']>=g,'LOTE_NO_DISPONIBLE',f"El lote LT-{id:04} no está disponible o no tiene peso suficiente.",409)
        return l

    @classmethod
    def registrar_salida(cls,c,u,orden,id,g):
        l=cls.lote(c,id)
        exigir(l['estado']=='DESPACHADO','TRANSICION_NO_PERMITIDA','El lote no está despachado.',409)
        peso=Lote.aplicar_movimiento(l['gramos'],-g)
        if g:
            cls.movimiento(c,l,u,'SALIDA_VENTA',g,peso,l['ubicacion'],orden=orden)
        c.execute('UPDATE lote SET gramos=? WHERE id=?',(peso,id))
        cls.estado(c,l,'DISPONIBLE' if peso else 'VENDIDO')
        auditar(c,u,'SALIDA_VENTA' if g else 'LIBERAR_SIN_SALIDA','LOTE',id,detalle=f'Orden {orden}')
