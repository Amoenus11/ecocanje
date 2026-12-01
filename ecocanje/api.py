"""Servidor HTTP local y API JSON. Sin dependencias de instalación."""
import argparse
import json
import logging
import re
import sqlite3
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from .db import BASE,cierre,iniciar,transaccion,todos
from .comun import ReglaError,auditar,exigir,paginar
from .seguridad import iniciar_sesion,autenticar,autorizar,huella,registrar_ciudadano
from .services.depositos import ServicioDepositos as Dep
from .services.inventario import ServicioInventario as Inv
from .services.ventas import ServicioVentas as Ven
from .services import configuracion as Cfg

ROUTES=[]
def ruta(m,p,perm,entidad,accion,fn,code=200):
    ROUTES.append((m,re.compile(p.replace('{id}',r'(?P<id>[1-9][0-9]{0,9})')+'$'),perm,entidad,accion,fn,code))

ruta('GET','/api/sesion',None,'SESION','CONSULTAR',lambda c,u,i,b,q:u)
ruta('GET','/api/catalogos',None,'CATALOGO','CONSULTAR',lambda c,u,i,b,q:Cfg.catalogos(c,u))
ruta('POST','/api/configuracion/tarifas','CONFIGURAR','TARIFA','NUEVA_TARIFA',lambda c,u,i,b,q:Cfg.tarifa(c,u['id'],b),201)
ruta('GET','/api/depositos/nuevo','DEPOSITAR','DEPOSITO','CONSULTAR',lambda c,u,i,b,q:Dep.contexto(c,u['id']))
ruta('POST','/api/depositos/previsualizacion','DEPOSITAR','DEPOSITO','PREVISUALIZAR',lambda c,u,i,b,q:Dep.previsualizar(c,u['id'],b))
ruta('POST','/api/depositos/solicitudes','DEPOSITAR','SOLICITUD_PESO','SOLICITAR_PESO',lambda c,u,i,b,q:Dep.solicitar_peso(c,u['id'],b),201)
ruta('GET','/api/depositos/solicitudes-pendientes','CONFIRMAR_PESO','SOLICITUD_PESO','CONSULTAR',lambda c,u,i,b,q:Dep.solicitudes_pendientes(c))
ruta('POST','/api/depositos/confirmacion-peso','CONFIRMAR_PESO','LECTURA','CONFIRMAR_PESO',lambda c,u,i,b,q:Dep.confirmar_peso(c,u['id'],b),201)
ruta('POST','/api/depositos','DEPOSITAR','DEPOSITO','REGISTRAR_DEPOSITO',lambda c,u,i,b,q:Dep.confirmar_deposito(c,u['id'],b),201)
ruta('GET','/api/inventario/depositos-pendientes','INVENTARIO','DEPOSITO','CONSULTAR',lambda c,u,i,b,q:Inv.pendientes(c,q))
ruta('GET','/api/lotes','INVENTARIO','LOTE','CONSULTAR',lambda c,u,i,b,q:Inv.listar(c,q))
ruta('POST','/api/lotes','INVENTARIO','LOTE','CREAR_LOTE',lambda c,u,i,b,q:Inv.crear(c,u['id'],b),201)
ruta('GET','/api/lotes/{id}','INVENTARIO','LOTE','CONSULTAR',lambda c,u,i,b,q:Inv.detalle(c,i))
for path,accion,fn in [('depositos','ASIGNAR_DEPOSITOS',Inv.asignar),('movimientos','REGISTRAR_MOVIMIENTO',Inv.registrar_movimiento),
                       ('procesamientos','REGISTRAR_PROCESAMIENTO',Inv.procesar),('retorno-procesamiento','RETORNO_PROCESAMIENTO',Inv.retorno)]:
    ruta('POST','/api/lotes/{id}/'+path,'INVENTARIO','LOTE',accion,lambda c,u,i,b,q,fn=fn:fn(c,u['id'],i,b))
ruta('PATCH','/api/lotes/{id}/estado','INVENTARIO','LOTE','CAMBIAR_ESTADO',lambda c,u,i,b,q:Inv.habilitar(c,u['id'],i,b,u['permisos']))
ruta('GET','/api/ordenes','VENTAS','ORDEN','CONSULTAR',lambda c,u,i,b,q:Ven.listar(c,q))
ruta('POST','/api/ordenes','VENTAS','ORDEN','CREAR_ORDEN',lambda c,u,i,b,q:Ven.guardar(c,u['id'],b),201)
ruta('GET','/api/ordenes/{id}','VENTAS','ORDEN','CONSULTAR',lambda c,u,i,b,q:Ven.detalle(c,i))
ruta('PATCH','/api/ordenes/{id}','VENTAS','ORDEN','MODIFICAR_ORDEN',lambda c,u,i,b,q:Ven.guardar(c,u['id'],b,i))
for path,accion,fn in [('rechazo','RECHAZAR_ORDEN',Ven.rechazar),('despacho','REGISTRAR_DESPACHO',Ven.despachar),
                       ('recepcion','REGISTRAR_RECEPCION',Ven.recibir),('factura','REGISTRAR_FACTURA_PAGO',Ven.facturar)]:
    ruta('POST','/api/ordenes/{id}/'+path,'VENTAS','ORDEN',accion,lambda c,u,i,b,q,fn=fn:fn(c,u['id'],i,b))
ruta('POST','/api/ordenes/{id}/aceptacion','VENTAS','ORDEN','ACEPTAR_ORDEN',lambda c,u,i,b,q:Ven.aceptar(c,u['id'],i))
ruta('POST','/api/ordenes/{id}/cierre','VENTAS','ORDEN','COMPLETAR_ORDEN',lambda c,u,i,b,q:Ven.completar(c,u['id'],i))
ruta('POST','/api/incidencias/{id}/resolucion','VENTAS','INCIDENCIA','RESOLVER_INCIDENCIA',lambda c,u,i,b,q:Ven.resolver(c,u['id'],i,b))

def bitacora(c,u,i,b,q):
    p,n=paginar(q)
    rows=todos(c,'''SELECT b.*,COALESCE(u.rol,'—') rol FROM bitacora b LEFT JOIN usuario u ON u.id=b.usuario
        ORDER BY b.id DESC LIMIT ? OFFSET ?''',(n+1,(p-1)*n))
    return {'filas':rows[:n],'pagina':p,'mas':len(rows)>n}

ruta('GET','/api/bitacora','AUDITAR','BITACORA','CONSULTAR',bitacora)

class Aplicacion(BaseHTTPRequestHandler):
    server_version='EcoCanje/3.0'

    def do_GET(self): self.procesar()
    def do_POST(self): self.procesar()
    def do_PATCH(self): self.procesar()

    def enviar(self,code,data,tipo='application/json; charset=utf-8',cookie=None):
        if isinstance(data,dict):
            data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',tipo)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header('Referrer-Policy','same-origin')
        if cookie:
            self.send_header('Set-Cookie',cookie)
        self.end_headers()
        self.wfile.write(data)

    def token(self):
        try:
            cookie=SimpleCookie(self.headers.get('Cookie','')).get('eco_sesion')
        except CookieError:
            cookie=None
        return cookie.value if cookie else ''

    def cookie(self,token,edad):
        seguro='; Secure' if self.server.cookie_segura else ''
        return f'eco_sesion={token}; Path=/; Max-Age={edad}; HttpOnly; SameSite=Strict'+seguro

    def cuerpo(self):
        exigir(self.headers.get_content_type()=='application/json','FORMATO_INVALIDO','Envíe JSON.',415)
        n=self.headers.get('Content-Length','')
        exigir(n.isascii() and n.isdecimal() and len(n)<=6 and 1<=int(n)<=65536,'CUERPO_INVALIDO','Tamaño de solicitud no permitido.',400)
        try:
            b=json.loads(self.rfile.read(int(n)))
        except (ValueError, UnicodeError, RecursionError):
            raise ReglaError('JSON_INVALIDO','La solicitud no contiene JSON válido.',400)
        exigir(isinstance(b,dict),'JSON_INVALIDO','Envíe un objeto JSON.',400)
        return b

    def procesar(self):
        entidad,accion,id,u='API','SOLICITUD',None,None
        cambia=self.command!='GET'
        try:
            url=urlsplit(self.path)
            if self.command=='GET' and url.path in ('/','/app.js','/app.css'):
                archivo,tipo={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/app.css':('app.css','text/css')}[url.path]
                return self.enviar(200,(BASE/'web'/archivo).read_bytes(),tipo+'; charset=utf-8')
            if cambia:
                origin=self.headers.get('Origin')
                esperado=self.server.origen_publico or 'http://'+self.headers.get('Host','')
                exigir((not origin or origin==esperado) and self.headers.get('Sec-Fetch-Site')!='cross-site','ORIGEN_NO_PERMITIDO','Origen de solicitud no permitido.',403)
            if self.command=='POST' and url.path == '/api/registro':
                b=self.cuerpo()
                with cierre() as c,transaccion(c):
                    uid=registrar_ciudadano(c,b)
                return self.enviar(201,{'ok':True,'id':uid,'mensaje':'Cuenta creada. Inicie sesión.'})
            if self.command=='POST' and url.path in ('/api/login','/api/logout'):
                entidad,accion='SESION',('INICIAR_SESION' if url.path.endswith('login') else 'CERRAR_SESION')
                b=self.cuerpo()
                with cierre() as c,transaccion(c):
                    if accion=='INICIAR_SESION':
                        token=iniciar_sesion(c,b.get('correo'),b.get('clave'))
                        if token is None:
                            # Persist failed attempts before returning the authentication error.
                            fallido=True
                        else:
                            fallido=False
                            user=autenticar(c,token)
                        anterior=self.token() if not fallido else None
                        if anterior:
                            c.execute('DELETE FROM sesion WHERE token=?',(huella(anterior),))
                        if not fallido:
                            auditar(c,user['id'],accion,entidad)
                            cookie=self.cookie(token,28800)
                    else:
                        c.execute('DELETE FROM sesion WHERE token=?',(huella(self.token()),))
                        cookie=self.cookie('',0)
                if accion=='INICIAR_SESION' and fallido:
                    raise ReglaError('CREDENCIALES_INVALIDAS','Correo o contraseña incorrectos.',401)
                return self.enviar(200,{'ok':True},cookie=cookie)
            for m,pat,perm,e,a,fn,code in ROUTES:
                match=pat.fullmatch(url.path)
                if m!=self.command or not match:
                    continue
                entidad,accion,id=e,a,int(match['id']) if match.groupdict() else None
                q={k:v[-1] for k,v in parse_qs(url.query).items()}
                with cierre() as c,transaccion(c,cambia):
                    u=autenticar(c,self.token())
                    autorizar(u,perm)
                    b=self.cuerpo() if cambia else {}
                    resultado=fn(c,u,id,b,q)
                return self.enviar(code,resultado)
            raise ReglaError('RUTA_NO_EXISTE','Recurso no encontrado.',404)
        except ReglaError as e:
            if cambia and entidad!='API':
                self.auditar_error(u,accion,entidad,id,e.codigo)
            self.enviar(e.status,{'codigo':e.codigo,'mensaje':str(e),**e.datos})
        except sqlite3.IntegrityError:
            logging.exception('Restricción de datos')
            self.auditar_error(u,accion,entidad,id,'CONFLICTO_DATOS')
            self.enviar(409,{'codigo':'CONFLICTO_DATOS','mensaje':'Los cambios se revirtieron por un conflicto de integridad.'})
        except sqlite3.OperationalError as e:
            if 'locked' in str(e).lower():
                return self.enviar(503,{'codigo':'BASE_OCUPADA','mensaje':'Hay otra operación en curso. Intente nuevamente.'})
            logging.exception('Error de base de datos')
            self.enviar(500,{'codigo':'ERROR_INTERNO','mensaje':'No se pudo completar la operación.'})
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception:
            logging.exception('Error interno')
            self.enviar(500,{'codigo':'ERROR_INTERNO','mensaje':'No se pudo completar la operación.'})

    @staticmethod
    def auditar_error(u,accion,entidad,id,codigo):
        # Una transacción distinta conserva el intento sin conservar cambios de negocio.
        try:
            with cierre() as c,transaccion(c):
                auditar(c,u['id'] if u else None,accion,entidad,id,'RECHAZADO',codigo)
        except sqlite3.Error:
            logging.exception('No se pudo persistir el intento rechazado')

def main():
    p=argparse.ArgumentParser(description='EcoCanje Panamá · Fase 3')
    p.add_argument('--port',type=int,default=8000)
    p.add_argument('--origen-publico',help='Origen HTTPS exacto para proxy local y cookie Secure')
    a=p.parse_args()
    if a.origen_publico and not re.fullmatch(r'https://[^/]+',a.origen_publico):
        p.error('--origen-publico debe tener formato https://nombre[:puerto]')
    iniciar()
    with ThreadingHTTPServer(('127.0.0.1',a.port),Aplicacion) as s:
        s.cookie_segura=bool(a.origen_publico)
        s.origen_publico=a.origen_publico
        print(f'EcoCanje Panamá · http://127.0.0.1:{s.server_port}',flush=True)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=='__main__':
    main()
