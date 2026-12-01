"""Genera capturas reales, con Playwright y Chromium opcionales. No son requeridos para usar EcoCanje."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/evidencia'
OUT.mkdir(parents=True,exist_ok=True)

def captura(page,n):
    page.screenshot(path=OUT/(n+'.png'),full_page=True,animations='disabled')

def login(page,base,rol):
    page.goto(base)
    if page.locator('#logout').is_visible():
        page.locator('#logout').click()
    page.locator('#demo-'+rol).click()
    page.get_by_role('button',name='Entrar',exact=True).click()
    expect(page.locator('#logout')).to_be_visible()

def seleccionar(page,id,nombre,valor):
    page.locator(f'#{id} [name={nombre}]').select_option(str(valor))

def llenar(page,id,nombre,valor):
    page.locator(f'#{id} [name={nombre}]').fill(str(valor))

def aviso(page,texto):
    expect(page.locator('#mensaje')).to_contain_text(texto)

def proceso(base,browser):
    context=browser.new_context(viewport={'width':1280,'height':880},locale='es-PA')
    p=context.new_page()
    errores=[]
    p.on('pageerror',lambda err:errores.append(str(err)))
    login(p,base,'operador')
    for n in ('ciudadano','material','punto'):
        seleccionar(p,'peso',n,1)
    llenar(p,'peso','kg','0.2')
    llenar(p,'peso','motivo','Pesaje de demostración')
    p.get_by_role('button',name='Confirmar peso',exact=True).click()
    aviso(p,'PESO_INVALIDO')
    captura(p,'01_CU03_peso_invalido')
    llenar(p,'peso','kg','4.5')
    p.get_by_role('button',name='Confirmar peso',exact=True).click()
    aviso(p,'confirmada')
    login(p,base,'ciudadana')
    seleccionar(p,'dep','material',1)
    seleccionar(p,'dep','punto',1)
    p.get_by_role('button',name='Consultar peso y puntos').click()
    expect(p.locator('#prev')).to_contain_text('11 puntos')
    captura(p,'02_CU03_resumen')
    p.locator('#guardar-dep').click()
    aviso(p,'Saldo 11 pts')
    captura(p,'03_CU03_deposito_y_saldo')
    login(p,base,'inventario')
    p.get_by_role('checkbox',name='Seleccionar DP-0001').check()
    seleccionar(p,'lote-nuevo','material',1)
    seleccionar(p,'lote-nuevo','ubicacion',1)
    p.get_by_role('button',name='Crear lote').click()
    aviso(p,'LT-0001 creado')
    p.locator('#asignar').click()
    aviso(p,'Depósitos asignados')
    p.get_by_text('Registrar procesamiento',exact=True).first.click()
    seleccionar(p,'proc','tipo','EXTERNO')
    seleccionar(p,'proc','empresa',1)
    llenar(p,'proc','nota','Separación de impurezas')
    p.locator('#proc button').click()
    aviso(p,'Procesamiento registrado')
    captura(p,'04_CU07_procesamiento_externo')
    llenar(p,'ret','kg','4')
    seleccionar(p,'ret','ubicacion',2)
    p.locator('#ret button').click()
    aviso(p,'Retorno confirmado')
    captura(p,'05_CU07_lote_disponible')
    p.locator('#nav-ventas').click()
    seleccionar(p,'orden-form','comprador',1)
    seleccionar(p,'orden-form','lote',1)
    llenar(p,'orden-form','kg','3')
    llenar(p,'orden-form','precio','1.25')
    llenar(p,'orden-form','condiciones','Retiro en estación y entrega documentada.')
    p.get_by_role('button',name='Guardar cotización').click()
    aviso(p,'B/. 3.75')
    p.locator('#aceptar').click()
    aviso(p,'reservados')
    p.locator('#despacho button').click()
    aviso(p,'Despacho registrado')
    llenar(p,'recibir','g1','2.75')
    p.locator('#recibir button').click()
    aviso(p,'Con incidencia')
    p.locator('#completar').click()
    aviso(p,'CIERRE_BLOQUEADO')
    captura(p,'06_CU08_incidencia_y_bloqueo')
    llenar(p,'inc-1','resolucion','Comprador e inventario conciliaron la entrega en 2.75 kg.')
    p.locator('#inc-1 button').click()
    aviso(p,'Incidencia resuelta')
    llenar(p,'factura','factura','EC-DEMO-001')
    seleccionar(p,'factura','pago','PAGADO')
    p.locator('#factura button').click()
    aviso(p,'Factura y pago guardados')
    p.locator('#completar').click()
    aviso(p,'Orden completada')
    p.locator('#detalle-orden').scroll_into_view_if_needed()
    captura(p,'07_CU08_orden_completada')
    p.locator('#nav-inventario').click()
    p.locator('#lt-1').click()
    expect(p.locator('#detalle-lote')).to_contain_text('1.25 kg')
    expect(p.locator('#detalle-lote')).to_contain_text('Salida venta')
    captura(p,'08_CU08_remanente_y_trazabilidad')
    p.locator('#nav-auditoria').click()
    expect(p.locator('td').filter(has_text='CIERRE_BLOQUEADO')).to_be_visible()
    captura(p,'09_bitacora')
    p.set_viewport_size({'width':800,'height':1000})
    p.locator('#nav-inventario').click()
    expect(p.get_by_role('heading',name='Inventario y lotes')).to_be_visible()
    assert p.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    captura(p,'10_vista_tableta')
    assert not errores,errores
    print('10 capturas reales. Flujos CU-03 → CU-07 → CU-08 completados en Chromium.')

with tempfile.TemporaryDirectory() as tmp:
    with subprocess.Popen([sys.executable,'-m','ecocanje.api','--port','0'],cwd=ROOT,
        env={**os.environ,'ECO_DB':str(Path(tmp)/'evidencia.sqlite3')},stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as server:
        try:
            url=server.stdout.readline().strip().split()[-1]
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.environ.get('ECO_CHROMIUM') or None,args=['--no-sandbox'])
                proceso(url,browser)
                browser.close()
        finally:
            server.terminate()
