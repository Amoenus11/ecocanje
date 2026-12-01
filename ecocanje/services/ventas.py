"""CU-08. Ciclo de la orden; Inventario es propietario del lote."""
from ..db import uno,todos
from ..comun import auditar,cadena,entero,exigir,fecha,numero,paginar
from .inventario import ServicioInventario as Inv

class OrdenVenta:
    @staticmethod
    def validar_estado(o,*permitidos):
        exigir(o['estado'] in permitidos,'TRANSICION_NO_PERMITIDA','La operación no corresponde al estado '+o['estado']+'.',409)

    @staticmethod
    def puede_completarse(o,lineas):
        exigir(o['estado']=='RECIBIDA' and o['factura'] and o['pago'] and o['recepcion']
            and all(l['acordado'] is not None and (not l['incidencia'] or l['resuelta']) for l in lineas),
            'CIERRE_BLOQUEADO','Se requiere recepción, incidencias resueltas, factura y estado del pago.',409)

class ServicioVentas:
    @staticmethod
    def listar(c,q):
        p,n=paginar(q)
        filas=todos(c,'''SELECT o.*,c.nombre comprador_nombre FROM orden o JOIN comprador c ON c.id=o.comprador
            ORDER BY o.id DESC LIMIT ? OFFSET ?''',(n+1,(p-1)*n))
        return {'filas':filas[:n],'pagina':p,'mas':len(filas)>n}

    @staticmethod
    def orden(c,id):
        o=uno(c,'''SELECT o.*,c.nombre comprador_nombre FROM orden o JOIN comprador c ON c.id=o.comprador WHERE o.id=?''',(id,))
        exigir(o,'ORDEN_NO_EXISTE','No se encontró la orden.',404)
        return o

    @classmethod
    def detalle(cls,c,id):
        o=cls.orden(c,id)
        o['lineas']=todos(c,'''SELECT l.*,i.id incidencia,i.resolucion,i.resuelta,m.nombre material_nombre FROM linea l
            LEFT JOIN incidencia i ON i.linea=l.id JOIN lote lt ON lt.id=l.lote JOIN material m ON m.id=lt.material WHERE l.orden=? ORDER BY l.id''',(id,))
        return o

    @staticmethod
    def calcular_total(lineas):
        # Centavos, redondeando el subtotal monetario global a la unidad más cercana.
        return (sum(l['gramos']*l['precio'] for l in lineas)+500)//1000

    @classmethod
    def guardar(cls,c,u,b,id=None):
        if id is not None:
            OrdenVenta.validar_estado(cls.orden(c,id),'RECHAZADA')
        comprador=Inv.catalogo(c,'comprador',b.get('comprador'))
        condiciones=cadena(b.get('condiciones',''),'condiciones')
        data=b.get('lineas')
        exigir(isinstance(data,list) and 0<len(data)<=30,'DATO_INVALIDO','Incluya de 1 a 30 líneas de venta.')
        lineas=[]
        usados=set()
        for r in data:
            exigir(isinstance(r,dict),'DATO_INVALIDO','Línea de venta inválida.')
            l=entero(r.get('lote'),'lote')
            exigir(l not in usados,'LOTE_DUPLICADO','Use una sola línea por lote.')
            g=numero(r.get('kg'),1000,'kg')
            p=numero(r.get('precio'),100,'precio')
            Inv.disponible(c,l,g)
            usados.add(l)
            lineas.append({'lote':l,'gramos':g,'precio':p})
        total=cls.calcular_total(lineas)
        if id is None:
            id=c.execute('INSERT INTO orden(comprador,condiciones,total) VALUES (?,?,?)',(comprador,condiciones,total)).lastrowid
            accion='CREAR_ORDEN'
        else:
            c.execute("UPDATE orden SET comprador=?,condiciones=?,total=?,estado='PENDIENTE',rechazo=NULL WHERE id=?",(comprador,condiciones,total,id))
            c.execute('DELETE FROM linea WHERE orden=?',(id,))
            accion='MODIFICAR_ORDEN'
        c.executemany('INSERT INTO linea(orden,lote,gramos,precio) VALUES (?,?,?,?)',[(id,l['lote'],l['gramos'],l['precio']) for l in lineas])
        auditar(c,u,accion,'ORDEN',id,detalle=f'{len(lineas)} línea(s). Total en centavos: {total}.')
        return cls.detalle(c,id)

    @staticmethod
    def cambio(c,u,id,estado,accion,nota=''):
        c.execute('UPDATE orden SET estado=? WHERE id=?',(estado,id))
        auditar(c,u,accion,'ORDEN',id,detalle=nota)

    @classmethod
    def aceptar(cls,c,u,id):
        o=cls.detalle(c,id)
        OrdenVenta.validar_estado(o,'PENDIENTE')
        for r in o['lineas']:
            l=Inv.disponible(c,r['lote'],r['gramos'])
            Inv.estado(c,l,'RESERVADO')
            auditar(c,u,'RESERVAR_LOTE','LOTE',r['lote'],detalle=f'Orden {id}')
        cls.cambio(c,u,id,'ACEPTADA','ACEPTAR_ORDEN')
        return cls.detalle(c,id)

    @classmethod
    def rechazar(cls,c,u,id,b):
        o=cls.detalle(c,id)
        OrdenVenta.validar_estado(o,'PENDIENTE','ACEPTADA')
        motivo=cadena(b.get('motivo',''),'motivo',True)
        if o['estado']=='ACEPTADA':
            for r in o['lineas']:
                Inv.estado(c,Inv.lote(c,r['lote']),'DISPONIBLE')
                auditar(c,u,'LIBERAR_LOTE','LOTE',r['lote'],detalle=f'Orden {id}')
        c.execute('UPDATE orden SET rechazo=? WHERE id=?',(motivo,id))
        cls.cambio(c,u,id,'RECHAZADA','RECHAZAR_ORDEN',motivo)
        return cls.detalle(c,id)

    @classmethod
    def despachar(cls,c,u,id,b):
        o=cls.detalle(c,id)
        OrdenVenta.validar_estado(o,'ACEPTADA')
        f=fecha(b.get('fecha'))
        nota=cadena(b.get('nota',''),'nota')
        for r in o['lineas']:
            Inv.estado(c,Inv.lote(c,r['lote']),'DESPACHADO')
            auditar(c,u,'DESPACHAR_LOTE','LOTE',r['lote'],detalle=f'Orden {id}')
        c.execute('UPDATE orden SET despacho=?,nota_despacho=? WHERE id=?',(f,nota,id))
        cls.cambio(c,u,id,'DESPACHADA','REGISTRAR_DESPACHO')
        return cls.detalle(c,id)

    @classmethod
    def recibir(cls,c,u,id,b):
        o=cls.detalle(c,id)
        OrdenVenta.validar_estado(o,'DESPACHADA')
        r=b.get('pesos')
        exigir(isinstance(r,dict) and set(r)=={str(l['id']) for l in o['lineas']},'DATO_INVALIDO','Registre el peso recibido en todas las líneas.')
        dif=False
        for l in o['lineas']:
            g=numero(r[str(l['id'])],1000,'kg recibido',cero=True)
            igual=g==l['gramos']
            c.execute('UPDATE linea SET recibido=?,acordado=? WHERE id=?',(g,g if igual else None,l['id']))
            if not igual:
                dif=True
                inc=c.execute('INSERT INTO incidencia(linea) VALUES (?)',(l['id'],)).lastrowid
                auditar(c,u,'ABRIR_INCIDENCIA','INCIDENCIA',inc)
        c.execute('UPDATE orden SET recepcion=CURRENT_TIMESTAMP WHERE id=?',(id,))
        cls.cambio(c,u,id,'CON_INCIDENCIA' if dif else 'RECIBIDA','REGISTRAR_RECEPCION')
        return cls.detalle(c,id)

    @classmethod
    def resolver(cls,c,u,id,b):
        r=uno(c,'SELECT i.*,l.orden,l.lote FROM incidencia i JOIN linea l ON l.id=i.linea WHERE i.id=?',(id,))
        exigir(r,'INCIDENCIA_NO_EXISTE','No se encontró la incidencia.',404)
        exigir(not r['resuelta'],'INCIDENCIA_RESUELTA','Esta incidencia ya fue resuelta.',409)
        OrdenVenta.validar_estado(cls.orden(c,r['orden']),'CON_INCIDENCIA')
        nota=cadena(b.get('resolucion',''),'resolucion',True)
        g=numero(b.get('kg'),1000,'kg acordado',cero=True)
        exigir(g<=Inv.lote(c,r['lote'])['gramos'],'PESO_EXCEDE_EXISTENCIA','El peso acordado supera el lote.')
        c.execute('UPDATE linea SET acordado=? WHERE id=?',(g,r['linea']))
        c.execute('UPDATE incidencia SET resolucion=?,resuelta=CURRENT_TIMESTAMP WHERE id=?',(nota,id))
        auditar(c,u,'RESOLVER_INCIDENCIA','INCIDENCIA',id)
        o=cls.detalle(c,r['orden'])
        if all(not l['incidencia'] or l['resuelta'] for l in o['lineas']):
            cls.cambio(c,u,o['id'],'RECIBIDA','RECEPCION_CONCILIADA')
        return cls.detalle(c,o['id'])

    @classmethod
    def facturar(cls,c,u,id,b):
        o=cls.detalle(c,id)
        OrdenVenta.validar_estado(o,'RECIBIDA')
        factura=cadena(b.get('factura',''),'factura',True,80)
        exigir(not uno(c,'SELECT id FROM orden WHERE factura=? AND id<>?',(factura,id)),'FACTURA_DUPLICADA','El número de factura ya existe.',409,campo='factura')
        pago=b.get('pago')
        exigir(pago in ('PENDIENTE','PARCIAL','PAGADO'),'DATO_INVALIDO','Seleccione un estado del pago.',campo='pago')
        c.execute('UPDATE orden SET factura=?,pago=? WHERE id=?',(factura,pago,id))
        auditar(c,u,'REGISTRAR_FACTURA_PAGO','ORDEN',id)
        return cls.detalle(c,id)

    @classmethod
    def completar(cls,c,u,id):
        o=cls.detalle(c,id)
        OrdenVenta.puede_completarse(o,o['lineas'])
        for l in o['lineas']:
            Inv.registrar_salida(c,u,id,l['lote'],l['acordado'])
        cls.cambio(c,u,id,'COMPLETADA','COMPLETAR_ORDEN')
        return cls.detalle(c,id)
