"""Pruebas de los ajustes de registro y solicitud de pesaje de Fase 3."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import Request,build_opener,HTTPCookieProcessor
from urllib.error import HTTPError
from ecocanje.db import cierre
ROOT=Path(__file__).resolve().parents[1]

class Ajustes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.db=Path(cls.tmp.name)/'nueva.sqlite3'
        cls.server=subprocess.Popen([sys.executable,'-m','ecocanje.api','--port','0'],cwd=ROOT,env={**os.environ,'ECO_DB':str(cls.db)},stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        cls.addClassCleanup(cls.parar)
        cls.url=cls.server.stdout.readline().strip().split()[-1]+'/api'
    @classmethod
    def parar(cls):
        cls.server.terminate();cls.server.wait(timeout=5);cls.server.stdout.close();cls.server.stderr.close()
    def request(self,client,path,data=None,expected=200):
        q=Request(self.url+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
        try:
            with client.open(q,timeout=8) as r: status,out=r.status,json.load(r)
        except HTTPError as r: status,out=r.status,json.load(r)
        self.assertEqual(status,expected,out)
        return out
    def login(self,correo,clave):
        client=build_opener(HTTPCookieProcessor(CookieJar()))
        self.request(client,'/login',{'correo':correo,'clave':clave})
        return client
    def test_01_registro_y_sesion_propia(self):
        c=build_opener(HTTPCookieProcessor(CookieJar()))
        reg={'nombre':'Lucía Verde','correo':'  lucia.verde@example.org  ','clave':'EcoCanje2026!OK','confirmar':'EcoCanje2026!OK'}
        self.request(c,'/registro',reg,201)
        self.assertEqual(self.request(c,'/registro',reg,409)['codigo'],'CORREO_REGISTRADO')
        u=self.login('lucia.verde@example.org',reg['clave'])
        self.assertEqual(self.request(u,'/sesion')['rol'],'CIUDADANO')
        with cierre(self.db) as db:
            row=db.execute('SELECT clave FROM usuario WHERE correo=?',('lucia.verde@example.org',)).fetchone()
            self.assertNotIn('EcoCanje2026!OK',row['clave'])
    def test_02_clave_debil_y_confirmacion(self):
        c=build_opener()
        reg={'nombre':'Ejemplo','correo':'otra@example.org','clave':'123','confirmar':'123'}
        self.assertEqual(self.request(c,'/registro',reg,422)['codigo'],'CLAVE_DEBIL')
        reg['clave']='MiNuevaClave2026!'
        self.assertEqual(self.request(c,'/registro',reg,422)['codigo'],'CLAVES_DISTINTAS')
    def test_03_solicitud_peso_y_deposito(self):
        c=self.login('ciudadana@ecocanje.test','EcoDemo26!')
        op=self.login('luispreciado@ecocanje.com','Belieber01**')
        data={'material':1,'punto':1}
        self.assertEqual(self.request(c,'/depositos/previsualizacion',data,409)['codigo'],'CONFIRMACION_REQUERIDA')
        r=self.request(c,'/depositos/solicitudes',data,201)
        self.assertEqual(self.request(c,'/depositos/solicitudes',data,409)['codigo'],'SOLICITUD_DUPLICADA')
        self.assertEqual(self.request(c,'/depositos/solicitudes-pendientes',expected=403)['codigo'],'ACCESO_DENEGADO')
        self.assertTrue(any(x['id']==r['id'] for x in self.request(op,'/depositos/solicitudes-pendientes')['filas']))
        peso=self.request(op,'/depositos/confirmacion-peso',{'solicitud':r['id'],'kg':'4.5','motivo':'Báscula manual verificada'},201)
        self.assertEqual(peso['gramos'],4500)
        self.assertEqual(self.request(op,'/depositos/confirmacion-peso',{'solicitud':r['id'],'kg':'4.5','motivo':'doble'},409)['codigo'],'SOLICITUD_NO_DISPONIBLE')
        preview=self.request(c,'/depositos/previsualizacion',data)
        self.assertEqual(preview['puntos'],11)
        self.assertEqual(self.request(c,'/depositos',{**data,**preview,'nota':'PET limpio'},201)['puntos'],11)
        self.assertEqual(self.request(c,'/depositos/previsualizacion',data,409)['codigo'],'CONFIRMACION_REQUERIDA')
    def test_04_intentos_y_bloqueo(self):
        c=build_opener()
        for _ in range(5):
            self.assertEqual(self.request(c,'/login',{'correo':'fantasma@example.org','clave':'NoEsLaClave'},401)['codigo'],'CREDENCIALES_INVALIDAS')
        self.assertEqual(self.request(c,'/login',{'correo':'fantasma@example.org','clave':'NoEsLaClave'},429)['codigo'],'ACCESO_BLOQUEADO')

if __name__=='__main__':unittest.main()
