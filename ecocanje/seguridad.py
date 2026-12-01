"""Autenticación, credenciales derivadas y control central por permiso."""
import hashlib
import hmac
import secrets
import time
import re
import sqlite3
from .db import uno
from .comun import exigir, ReglaError, auditar

def hash_clave(clave,sal=None):
    sal=sal or secrets.token_hex(16)
    valor=hashlib.pbkdf2_hmac('sha256',clave.encode(),bytes.fromhex(sal),240000)
    return sal+':'+valor.hex()

def iniciar_sesion(c,correo,clave):
    correo=correo.strip().lower() if isinstance(correo,str) else ''
    clave=clave if isinstance(clave,str) and len(clave)<=128 else ''
    now=int(time.time())
    fallo=uno(c,'SELECT intentos,desde FROM acceso_fallido WHERE correo=?',(correo,))
    if fallo and fallo['intentos']>=5 and now-fallo['desde']<900:
        raise ReglaError('ACCESO_BLOQUEADO','Demasiados intentos. Intente de nuevo en 15 minutos.',429)
    u=uno(c,'SELECT * FROM usuario WHERE correo=?',(correo,))
    almacen=u['clave'] if u else '0'*32+':'+ '0'*64
    valido=hmac.compare_digest(almacen,hash_clave(clave,almacen.split(':')[0]))
    if not u or not valido:
        if correo and len(correo)<=254:
            if not fallo or now-fallo['desde']>=900:
                c.execute('INSERT INTO acceso_fallido(correo,intentos,desde) VALUES (?,?,?) ON CONFLICT(correo) DO UPDATE SET intentos=excluded.intentos, desde=excluded.desde',(correo,1,now))
            else:
                c.execute('UPDATE acceso_fallido SET intentos=intentos+1 WHERE correo=?',(correo,))
        # Login failures must be committed by the caller without leaking account existence.
        return None
    c.execute('DELETE FROM acceso_fallido WHERE correo=?',(correo,))
    c.execute('DELETE FROM sesion WHERE vence<=?',(now,))
    token=secrets.token_urlsafe(32)
    c.execute('INSERT INTO sesion VALUES (?,?,?)',(huella(token),u['id'],now+28800))
    return token

def huella(token):
    return hashlib.sha256(token.encode()).hexdigest()

def autenticar(c,token):
    u=uno(c,'SELECT u.id,u.nombre,u.rol FROM sesion s JOIN usuario u ON u.id=s.usuario WHERE s.token=? AND s.vence>?',(huella(token),int(time.time())))
    exigir(u,'SESION_REQUERIDA','Inicie sesión para continuar.',401)
    u['permisos']=[row[0] for row in c.execute('SELECT accion FROM permiso WHERE rol=? ORDER BY accion',(u['rol'],))]
    return u

def autorizar(u,permiso):
    exigir(not permiso or permiso in u['permisos'],'ACCESO_DENEGADO','Su rol no puede realizar esta operación.',403)


def registrar_ciudadano(c, datos):
    nombre=datos.get('nombre')
    correo=datos.get('correo')
    clave=datos.get('clave')
    confirmar=datos.get('confirmar')
    exigir(isinstance(nombre,str) and 2<=len(nombre.strip())<=100,'NOMBRE_INVALIDO','Escriba su nombre (2 a 100 caracteres).',422,campo='nombre')
    exigir(isinstance(correo,str) and len(correo)<=254 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',correo.strip()),'CORREO_INVALIDO','Ingrese un correo electrónico válido.',422,campo='correo')
    correo=correo.strip().lower()
    exigir(isinstance(clave,str) and 12<=len(clave)<=128 and re.search('[a-z]',clave) and re.search('[A-Z]',clave) and re.search('[0-9]',clave) and re.search(r'[^A-Za-z0-9]',clave),'CLAVE_DEBIL','Use 12 caracteres o más, con mayúscula, minúscula, número y símbolo.',422,campo='clave')
    exigir(clave==confirmar,'CLAVES_DISTINTAS','Las contraseñas no coinciden.',422,campo='confirmar')
    exigir(not uno(c,'SELECT id FROM usuario WHERE correo=?',(correo,)),'CORREO_REGISTRADO','Este correo ya está registrado.',409,campo='correo')
    uid=c.execute('INSERT INTO usuario(correo,nombre,rol,clave) VALUES (?,?,?,?)',(correo,nombre.strip(),'CIUDADANO',hash_clave(clave))).lastrowid
    c.execute('INSERT INTO ciudadano(id) VALUES (?)',(uid,))
    auditar(c,uid,'REGISTRO_CIUDADANO','USUARIO',uid)
    return uid
