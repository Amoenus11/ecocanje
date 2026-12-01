"""Pruebas reproducibles de extremo a extremo por HTTP con SQLite temporal."""
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import build_opener,HTTPCookieProcessor,Request
from urllib.error import HTTPError
from ecocanje.db import cierre

RAIZ=Path(__file__).resolve().parents[1]

class Flujo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.db=Path(cls.tmp.name)/'pruebas.sqlite3'
        cls.server=subprocess.Popen([sys.executable,'-m','ecocanje.api','--port','0'],cwd=RAIZ,
            env={**os.environ,'ECO_DB':str(cls.db)},stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        cls.addClassCleanup(cls.parar)
        cls.url=cls.server.stdout.readline().strip().split()[-1]+'/api'

    @classmethod
    def parar(cls):
        cls.server.terminate()
        cls.server.wait(timeout=8)
        cls.server.stdout.close()

    def setUp(self):
        self.ciu=self.login('ciudadana')
        self.op=self.login('operador')
        self.inv=self.login('inventario')

    def req(self,c,path,b=None,status=200,m=None):
        q=Request(self.url+path,None if b is None else json.dumps(b).encode(),{'Content-Type':'application/json'},method=m)
        try:
            with c.open(q,timeout=8) as r:
                code,d=r.status,json.load(r)
        except HTTPError as r:
            code,d=r.code,json.load(r)
        self.assertEqual(code,status,d)
        return d

    def login(self,cuenta):
        client=build_opener(HTTPCookieProcessor(CookieJar()))
        self.req(client,'/login',{'correo':'luispreciado@ecocanje.com' if cuenta=='operador' else cuenta+'@ecocanje.test','clave':'Belieber01**' if cuenta=='operador' else 'EcoDemo26!'})
        return client

    def lectura(self,kg='4.5',material=1,punto=1):
        return self.req(self.op,'/depositos/confirmacion-peso',{'ciudadano':1,'punto':punto,'material':material,'kg':kg,'motivo':'Prueba de pesaje'},201)

    def deposito(self,kg='4.5',material=1,punto=1):
        self.lectura(kg,material,punto)
        b={'punto':punto,'material':material}
        b.update(self.req(self.ciu,'/depositos/previsualizacion',b))
        return self.req(self.ciu,'/depositos',b,201)

    def lote(self,disp=True,kg='4.5',material=1):
        d=self.deposito(kg,material)
        l=self.req(self.inv,'/lotes',{'material':material,'ubicacion':1},201)['id']
        self.req(self.inv,f'/lotes/{l}/depositos',{'depositos':[d['id']]})
        if disp:
            self.req(self.inv,f'/lotes/{l}/estado',{'estado':'DISPONIBLE'},m='PATCH')
        return l

    def pedido(self,*ids,kg='2'):
        return {'comprador':1,'condiciones':'Prueba del ciclo','lineas':[{'lote':i,'kg':kg,'precio':'1.25'} for i in ids]}

    def test_01_deposito_redondeo_repeticion_y_persistencia(self):
        a=self.req(self.ciu,'/depositos/nuevo')['saldo']
        self.lectura('3')
        self.lectura()
        b={'punto':1,'material':1}
        b.update(self.req(self.ciu,'/depositos/previsualizacion',b))
        self.assertEqual((b['puntos'],b['gramos'],b['origen']),(11,4500,'MANUAL'))
        d=self.req(self.ciu,'/depositos',b,201)
        self.assertEqual(d['saldo'],a+11)
        self.assertEqual(self.req(self.ciu,'/depositos',b,409)['codigo'],'LECTURA_UTILIZADA')
        self.assertEqual(self.req(self.ciu,'/depositos/previsualizacion',b,409)['codigo'],'CONFIRMACION_REQUERIDA')
        self.assertEqual(self.req(self.login('ciudadana'),'/depositos/nuevo')['saldo'],a+11)
        with cierre(self.db) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM movimiento_puntos WHERE deposito=?',(d['id'],)).fetchone()[0],1)
            self.assertEqual(c.execute('SELECT l.operador FROM lectura l JOIN deposito d ON d.lectura=l.id WHERE d.id=?',(d['id'],)).fetchone()[0],2)

    def test_02_invalido_aislamiento_y_permisos(self):
        dato={'ciudadano':1,'punto':2,'material':1,'kg':'0.1','motivo':'Peso de prueba'}
        self.assertEqual(self.req(self.op,'/depositos/confirmacion-peso',dato,422)['codigo'],'PESO_INVALIDO')
        self.assertEqual(self.req(self.op,'/depositos/confirmacion-peso',{**dato,'material':4},422)['codigo'],'MATERIAL_NO_ACEPTADO')
        self.assertEqual(self.req(self.ciu,'/depositos/confirmacion-peso',dato,403)['codigo'],'ACCESO_DENEGADO')
        self.lectura(punto=2)
        self.assertEqual(self.req(self.login('ciudadano2'),'/depositos/previsualizacion',{'punto':2,'material':1},409)['codigo'],'CONFIRMACION_REQUERIDA')
        self.req(self.ciu,'/ordenes',status=403)
        self.req(self.inv,'/depositos/nuevo',status=403)
        self.req(build_opener(),'/lotes',status=401)

    def test_03_asignacion_atomica_y_procesamiento(self):
        d=self.deposito()
        a=self.deposito('3',2)
        l=self.req(self.inv,'/lotes',{'material':1,'ubicacion':1},201)['id']
        base=f'/lotes/{l}'
        r=self.req(self.inv,base+'/depositos',{'depositos':[d['id'],a['id']]},422)
        self.assertEqual(r['codigo'],'MATERIAL_INCOMPATIBLE')
        self.assertEqual(self.req(self.inv,base)['gramos'],0)
        self.assertEqual(self.req(self.inv,base)['movimientos'],[])
        pend=self.req(self.inv,'/inventario/depositos-pendientes?material=1&punto=1')
        row=next(x for x in pend['filas'] if x['id']==d['id'])
        self.assertNotIn('ciudadano',row)
        self.req(self.inv,base+'/depositos',{'depositos':[d['id']]})
        self.assertEqual(self.req(self.inv,base+'/depositos',{'depositos':[d['id']]},409)['codigo'],'DEPOSITO_YA_ASIGNADO')
        self.assertEqual(self.req(self.inv,base+'/movimientos',{'tipo':'MERMA','kg':12,'nota':'Inconsistencia'},422)['codigo'],'PESO_EXCEDE_EXISTENCIA')
        self.req(self.inv,base+'/movimientos',{'tipo':'TRASLADO','kg':4.5,'ubicacion':2})
        self.req(self.inv,base+'/procesamientos',{'tipo':'INTERNO','nota':'Clasificación'})
        self.req(self.inv,base+'/procesamientos',{'tipo':'EXTERNO','empresa':1,'nota':'Lavado'})
        self.assertEqual(self.req(self.inv,base+'/estado',{'estado':'DISPONIBLE'},409,m='PATCH')['codigo'],'TRANSICION_NO_PERMITIDA')
        r=self.req(self.inv,base+'/retorno-procesamiento',{'kg':4,'ubicacion':3})
        self.assertEqual((r['estado'],r['gramos'],r['ubicacion']),('DISPONIBLE',4000,3))
        self.assertEqual(len(self.req(self.inv,base)['movimientos']),5)

    def test_04_venta_multilinea_reserva_rechazo_revision_y_cierre(self):
        a,b=self.lote(kg='2'),self.lote()
        datos=self.pedido(a,b)
        p=self.req(self.inv,'/ordenes',datos,201)
        self.assertEqual(p['total'],500)
        ab=f"/ordenes/{p['id']}"
        b2=self.req(self.inv,'/ordenes',self.pedido(b),201)
        bb=f"/ordenes/{b2['id']}"
        self.req(self.inv,bb+'/aceptacion',{})
        self.assertEqual(self.req(self.inv,ab+'/aceptacion',{},409)['codigo'],'LOTE_NO_DISPONIBLE')
        self.assertEqual(self.req(self.inv,f'/lotes/{a}')['estado'],'DISPONIBLE')
        self.req(self.inv,bb+'/rechazo',{'motivo':'Se revisa el precio'})
        self.assertEqual(self.req(self.inv,f'/lotes/{b}')['estado'],'DISPONIBLE')
        self.req(self.inv,bb,self.pedido(b,kg='1.5'),m='PATCH')
        self.req(self.inv,ab+'/aceptacion',{})
        self.req(self.inv,ab+'/despacho',{'fecha':str(date.today())})
        r=self.req(self.inv,ab+'/recepcion',{'pesos':{str(p['lineas'][0]['id']):2,str(p['lineas'][1]['id']):1.5}})
        self.assertEqual(r['estado'],'CON_INCIDENCIA')
        self.assertEqual(self.req(self.inv,ab+'/cierre',{},409)['codigo'],'CIERRE_BLOQUEADO')
        inc=r['lineas'][1]['incidencia']
        self.req(self.inv,f'/incidencias/{inc}/resolucion',{'resolucion':'Se aceptó 1.5 kg','kg':1.5})
        self.req(self.inv,ab+'/cierre',{},409)
        self.req(self.inv,ab+'/factura',{'factura':'DEMO-04','pago':'PARCIAL'})
        self.assertEqual(self.req(self.inv,ab+'/cierre',{})['estado'],'COMPLETADA')
        ra,rb=[self.req(self.inv,f'/lotes/{i}') for i in (a,b)]
        self.assertEqual((ra['estado'],rb['estado'],rb['gramos']),('VENDIDO','DISPONIBLE',3000))
        self.assertEqual(rb['movimientos'][0]['orden'],p['id'])
        self.req(self.inv,ab+'/cierre',{},409)
        self.assertTrue(any(x['resultado']=='RECHAZADO' and x['detalle']=='CIERRE_BLOQUEADO' for x in self.req(self.inv,'/bitacora')['filas']))

    def test_05_reserva_concurrente_y_recepcion_conforme(self):
        l=self.lote(kg='3')
        ordenes=[self.req(self.inv,'/ordenes',self.pedido(l,kg='3'),201) for _ in range(2)]
        def aceptar(x):
            q=Request(self.url+f"/ordenes/{x['id']}/aceptacion",b'{}',{'Content-Type':'application/json'})
            try:
                with self.inv.open(q,timeout=8) as r: return r.status,x
            except HTTPError as r:
                r.close()
                return r.code,x
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            resultados=list(ex.map(aceptar,ordenes))
        self.assertEqual(sorted(code for code,_ in resultados),[200,409])
        o=next(o for code,o in resultados if code==200)
        p=f"/ordenes/{o['id']}"
        self.req(self.inv,p+'/despacho',{'fecha':str(date.today())})
        self.assertEqual(self.req(self.inv,p+'/recepcion',{'pesos':{str(o['lineas'][0]['id']):3}})['estado'],'RECIBIDA')
        self.req(self.inv,p+'/factura',{'factura':'DEMO-05','pago':'PAGADO'})
        self.req(self.inv,p+'/cierre',{})
        self.assertEqual(self.req(self.inv,f'/lotes/{l}')['estado'],'VENDIDO')

    def test_06_vigencia_y_reconfirmacion(self):
        self.lectura('4.5',3)
        b={'punto':1,'material':3}
        r=self.req(self.ciu,'/depositos/previsualizacion',b)
        self.assertEqual(r['puntos'],5)
        s=self.login('sistema')
        t={'material':3,'tasa':'3.25','redondeo':'ARRIBA','desde':str(date.today())}
        self.req(self.inv,'/configuracion/tarifas',t,403)
        self.req(s,'/configuracion/tarifas',t,201)
        self.req(s,'/configuracion/tarifas',t,409)
        nuevo=self.req(self.ciu,'/depositos',{**b,**r},409)
        self.assertEqual(nuevo['codigo'],'RESUMEN_CAMBIO')
        self.assertEqual(nuevo['resumen']['puntos'],15)
        self.req(self.ciu,'/depositos',{**b,**nuevo['resumen']},201)

    def test_07_correccion_restringida_e_historial_inmutable(self):
        import sqlite3
        l=self.lote()
        p=f'/lotes/{l}/estado'
        b={'estado':'ABIERTO','justificacion':'Corrección de clasificación'}
        self.req(self.inv,p,b,403,m='PATCH')
        s=self.login('sistema')
        self.req(s,p,{'estado':'ABIERTO'},422,m='PATCH')
        self.assertEqual(self.req(s,p,b,m='PATCH')['estado'],'ABIERTO')
        with cierre(self.db) as c:
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('UPDATE movimiento_lote SET detalle=? WHERE lote=?',('Alteración',l))
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('DELETE FROM bitacora')


    def test_08_persistencia_al_reiniciar_el_servidor(self):
        d=self.deposito()
        antes=self.req(self.ciu,'/depositos/nuevo')
        with subprocess.Popen([sys.executable,'-m','ecocanje.api','--port','0'],cwd=RAIZ,
            env={**os.environ,'ECO_DB':str(self.db)},stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as otra:
            try:
                url=otra.stdout.readline().strip().split()[-1]+'/api'
                with self.ciu.open(url+'/depositos/nuevo',timeout=8) as r:
                    despues=json.load(r)
                self.assertEqual(antes,despues)
                self.assertTrue(any(x['id']==d['id'] for x in despues['historial']))
            finally:
                otra.terminate()

if __name__=='__main__':
    unittest.main(verbosity=2)
