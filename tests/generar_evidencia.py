"""Ejecuta un escenario limpio y exporta respuestas HTTP reales sin credenciales."""
import json
import time
from datetime import date
from pathlib import Path
from .test_flujos import Flujo

def escenario():
    pasos=[]
    def paso(nombre,c,path,b=None,status=200,m=None):
        t=time.perf_counter()
        r=f.req(c,path,b,status,m)
        pasos.append({'paso':nombre,'metodo':m or ('POST' if b is not None else 'GET'),'ruta':'/api'+path,
            'http':status,'ms':round((time.perf_counter()-t)*1000,2),'solicitud':b,'respuesta':r})
        return r
    f=Flujo()
    f.setUpClass()
    try:
        f.setUp()
        p={'material':1,'punto':1}
        lectura={**p,'ciudadano':1,'kg':'4.5','motivo':'Pesaje presencial de demostración'}
        paso('CU-03 · Ciudadano sin confirmación',f.ciu,'/depositos/previsualizacion',p,409)
        paso('CU-03 · Peso PET fuera de rango',f.op,'/depositos/confirmacion-peso',{**lectura,'kg':'0.2'},422)
        paso('CU-03 · Peso validado por operador',f.op,'/depositos/confirmacion-peso',lectura,201)
        r=paso('CU-03 · Resumen antes de acreditar',f.ciu,'/depositos/previsualizacion',p)
        d=paso('CU-03 · Acreditación del depósito',f.ciu,'/depositos',{**p,**r},201)
        assert d['saldo']==11
        paso('CU-07 · Consulta de depósitos pendientes',f.inv,'/inventario/depositos-pendientes?material=1&punto=1')
        l=paso('CU-07 · Crear lote',f.inv,'/lotes',{'material':1,'ubicacion':1},201)['id']
        camino=f'/lotes/{l}'
        paso('CU-07 · Asignar depósito',f.inv,camino+'/depositos',{'depositos':[d['id']]})
        paso('CU-07 · Peso mayor a existencia',f.inv,camino+'/movimientos',{'tipo':'MERMA','kg':'8','nota':'Prueba de peso'},422)
        paso('CU-07 · Enviar a empresa externa',f.inv,camino+'/procesamientos',{'tipo':'EXTERNO','empresa':1,'nota':'Separación de impurezas'})
        paso('CU-07 · Retorno que habilita el lote',f.inv,camino+'/retorno-procesamiento',{'kg':'4','ubicacion':2})
        datos=f.pedido(l,kg='3')
        o=paso('CU-08 · Cotizar 3 kg por B/. 1.25/kg',f.inv,'/ordenes',datos,201)
        o2=paso('CU-08 · Otra cotización sin reserva automática',f.inv,'/ordenes',datos,201)
        orden=f"/ordenes/{o['id']}"
        paso('CU-08 · Aceptar y reservar el lote completo',f.inv,orden+'/aceptacion',{})
        paso('CU-08 · Rechazar reserva duplicada',f.inv,f"/ordenes/{o2['id']}/aceptacion",{},409)
        paso('CU-08 · Documentar despacho',f.inv,orden+'/despacho',{'fecha':str(date.today())})
        r=paso('CU-08 · Registrar recepción con diferencia',f.inv,orden+'/recepcion',{'pesos':{str(o['lineas'][0]['id']):'2.75'}})
        paso('CU-08 · Bloquear cierre con incidencia',f.inv,orden+'/cierre',{},409)
        paso('CU-08 · Conciliar diferencia',f.inv,f"/incidencias/{r['lineas'][0]['incidencia']}/resolucion",
             {'kg':'2.75','resolucion':'Ambas partes concilian la entrega en 2.75 kg.'})
        paso('CU-08 · Registrar factura y pago',f.inv,orden+'/factura',{'factura':'EC-DEMO-001','pago':'PAGADO'})
        final=paso('CU-08 · Completar orden',f.inv,orden+'/cierre',{})
        assert final['estado']=='COMPLETADA'
        r=paso('CU-08 · Verificar salida y remanente',f.inv,camino)
        assert (r['estado'],r['gramos'],r['movimientos'][0]['orden'])==('DISPONIBLE',1250,o['id'])
        r=paso('RNF-05 · Consultar bitácora',f.inv,'/bitacora?tamano=50')
        assert any(x['detalle']=='CIERRE_BLOQUEADO' and x['resultado']=='RECHAZADO' for x in r['filas'])
    finally:
        f.doClassCleanups()
    out=Path(__file__).resolve().parents[1]/'docs/evidencia/transcripcion_http.json'
    out.write_text(json.dumps(pasos,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f'{len(pasos)} solicitudes HTTP reales. Depósito +11 pts; orden completada; 1.25 kg de remanente.')

if __name__=='__main__':
    escenario()
