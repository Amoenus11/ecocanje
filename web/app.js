'use strict';
const $=(s,r=document)=>r.querySelector(s);
const app=$('#app'),nav=$('#nav'),msg=$('#mensaje'),ses=$('#sesion');
const S={tab:'',u:null,cat:{},lote:null,orden:null,p:1,lp:1,vp:1,ap:1,filtros:{},seleccion:new Set()};
const e=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const kg=g=>new Intl.NumberFormat('es-PA',{maximumFractionDigits:3}).format(g/1000)+' kg';
const bal=c=>'B/. '+(c/100).toFixed(2);
const code=(p,i)=>p+'-'+String(i).padStart(4,'0');
const estados={EN_PROCESAMIENTO:'En procesamiento',CON_INCIDENCIA:'Con incidencia'};
const estado=s=>estados[s]||(s?s[0]+s.slice(1).toLowerCase().replaceAll('_',' '):'—');
const pill=s=>`<span class="pill ${['EN_PROCESAMIENTO','CON_INCIDENCIA','RECHAZADA','RECHAZADO'].includes(s)?'alerta':''}">${e(estado(s))}</span>`;
const btn=(t,extra='')=>`<button ${extra}>${e(t)}</button>`;
const acciones=(...a)=>`<div class="acciones">${a.join('')}</div>`;
const card=(t,h,id='')=>`<section class="card" ${id?'id="'+id+'"':''}><h2>${t}</h2>${h}</section>`;
const grid=(...h)=>`<div class="grid">${h.join('')}</div>`;
const campo=(titulo,n,t='text',attr='')=>`<label>${e(titulo)}<input type="${t}" name="${n}" ${attr}></label>`;
const sel=(titulo,n,items,val='',opt='Seleccione',req=true)=>`<label>${e(titulo)}<select name="${n}" ${req?'required':''}><option value="">${e(opt)}</option>${items.map(x=>`<option value="${e(x.id)}" ${String(x.id)===String(val)?'selected':''}>${e(x.nombre)}</option>`).join('')}</select></label>`;
const esel=(tit,n,a,val='')=>sel(tit,n,a.map(x=>({id:x,nombre:estado(x)})),val);
const campos=(...a)=>`<div class="campos">${a.join('')}</div>`;
const form=(id,h,b,label='')=>`<form id="${id}" ${label?'aria-label="'+e(label)+'"':''}>${h}${b||''}</form>`;
const hero=(c,t,d,a='')=>`<section class="hero"><div><div class="eyebrow">${c}</div><h1>${t}</h1><p>${d}</p></div>${a}</section>`;
const tabla=(heads,rows)=>rows.length?`<div class="tabla"><table><thead><tr>${heads.map(x=>`<th scope="col">${e(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'<p class="muted">No hay registros para mostrar.</p>';
const datos=f=>Object.fromEntries(new FormData(f));
const pesos='required min="0.001" step="0.001"';
const txt='maxlength="350"';
const perm=x=>S.u?.permisos.includes(x);
const hoy=()=>new Date().toISOString().slice(0,10);
const opciones=(r)=>r.map(x=>({id:x.id,nombre:x.nombre}));
const detalles=(t,h)=>`<details><summary>${t}</summary>${h}</details>`;
const resumen=(...a)=>`<div class="info resumen">${a.map(([k,v])=>`<div><small>${e(k)}</small><strong>${v}</strong></div>`).join('')}</div>`;
async function api(path,body,method='POST'){
  const o=body===undefined?{}:{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  const r=await fetch('/api'+path,o), d=await r.json();
  if(!r.ok) throw Object.assign(new Error(d.mensaje),d,{status:r.status});
  return d;
}
function mensaje(text='',error=false,scroll=true){msg.className=error?'error':'';msg.textContent=text;if(text&&scroll)msg.scrollIntoView({block:'nearest'});}
function error(x,f){
  if(x.status===401&&S.u){S.u=null;login();}
  const input=f&&[...f.elements].find(z=>z.name===x.campo);
  if(input){
    input.setAttribute('aria-invalid','true');
    const s=document.createElement('small');s.className='field-error';s.textContent=x.message;input.after(s);
  }
  mensaje((x.codigo?x.codigo+' · ':'')+x.message,true,!input);
}
function limpiarError(f){
  f?.querySelectorAll('.field-error').forEach(x=>x.remove());
  f?.querySelectorAll('[aria-invalid]').forEach(x=>x.removeAttribute('aria-invalid'));
}
function on(id,fn,event='submit'){
  const el=$('#'+id);
  if(!el)return;
  el.addEventListener(event,async ev=>{
    ev.preventDefault();
    if(el.dataset.cargando)return;
    const f=el.matches('form')?el:null;
    limpiarError(f);mensaje();el.dataset.cargando='1';
    const controles=f?[...f.querySelectorAll('button:not(:disabled)')]:[el];
    controles.forEach(x=>x.disabled=true);
    try{await fn(f||el,ev);}catch(x){error(x,f);}
    finally{controles.forEach(x=>x.disabled=false);delete el.dataset.cargando;}
  });
}
const click=(id,fn)=>on(id,fn,'click');
function accionesData(sel,callback){
  app.querySelectorAll(sel).forEach(el=>on(el.id,()=>callback(el),'click'));
}
const page=(id,d)=>acciones(btn('Anterior',`id="${id}-prev" class="sec" ${d.pagina===1?'disabled':''}`),`<small>Página ${d.pagina}</small>`,btn('Siguiente',`id="${id}-next" class="sec" ${d.mas?'':'disabled'}`));
function bindPage(id,key,render){click(id+'-prev',async()=>{S[key]--;await render();});click(id+'-next',async()=>{S[key]++;await render();});}
function login(modo='login'){
  nav.innerHTML='';ses.innerHTML='';mensaje();
  const alta=modo==='registro';
  app.innerHTML=`<div class="acceso"><div class="acceso-presentacion"><div class="eyebrow">ECOCANJE PANAMÁ · PLATAFORMA DE RECICLAJE</div><h1>Un futuro más verde comienza contigo.</h1><p>Registra tus materiales, acumula recompensas y contribuye a la economía circular.</p><div class="acceso-destacado"><span>♻</span><div><strong>Transforma residuos en oportunidades</strong><small>Depósito → inventario → comercialización</small></div></div></div><div class="acceso-form">${card(alta?'Crea tu cuenta ciudadana':'Bienvenido de nuevo',`<p class="muted">${alta?'Regístrate con tu correo electrónico. El personal operador e inventario debe ser autorizado por la administración.':'Accede con tu correo y contraseña personal. Ningún perfil se selecciona automáticamente.'}</p>`+ (alta?form('registro',campos(campo('Nombre completo','nombre','text','required minlength="2" maxlength="100" autocomplete="name"'),campo('Correo electrónico','correo','email','required autocomplete="email"'),campo('Contraseña','clave','password','required minlength="12" maxlength="128" autocomplete="new-password"'),campo('Repetir contraseña','confirmar','password','required minlength="12" autocomplete="new-password"'))+`<p class="muted">Mínimo 12 caracteres: mayúscula, minúscula, número y símbolo.</p>`,btn('Crear cuenta')):form('login',campos(campo('Correo electrónico','correo','email','required autocomplete="username"'),campo('Contraseña','clave','password','required autocomplete="current-password"')),btn('Iniciar sesión')))+`<div class="acceso-cambio">${alta?'¿Ya tienes cuenta?':'¿Aún no tienes cuenta?'} ${btn(alta?'Iniciar sesión':'Crear cuenta','id="cambiar-acceso" class="sec" type="button"')}</div>`)}</div></div>`;
  click('cambiar-acceso',()=>login(alta?'login':'registro'));
  if(alta){on('registro',async f=>{await api('/registro',datos(f));login('login');mensaje('Cuenta ciudadana creada. Ingresa con tu correo y contraseña.');});}
  else{on('login',async f=>{await api('/login',datos(f));await iniciar();});}
}
const tabs=[['depositos','Registro de depósitos','DEPOSITAR'],['peso','Confirmación de peso','CONFIRMAR_PESO'],['inventario','Inventario y lotes','INVENTARIO'],['ventas','Órdenes de venta','VENTAS'],['auditoria','Bitácora','AUDITAR'],['config','Tarifas','CONFIGURAR']];
async function iniciar(){
  try{S.u=await api('/sesion');}catch(x){if(x.status===401)return login();throw x;}
  S.cat=await api('/catalogos');S.p=S.lp=S.vp=S.ap=1;S.lote=S.orden=null;S.filtros={};S.ventaFiltro={};S.vl=1;S.seleccion.clear();
  ses.innerHTML=`<div><strong>${e(S.u.nombre)}</strong> <small>· ${e(estado(S.u.rol))}</small></div>${btn('Cerrar sesión','id="logout"')}`;
  click('logout',async()=>{await api('/logout',{});S.u=null;login();});
  await ir(tabs.find(x=>perm(x[2]))?.[0]);
}
async function ir(t){
  S.tab=t;
  nav.innerHTML=tabs.filter(x=>perm(x[2])).map(([k,n])=>btn(n,`id="nav-${k}" ${k===t?'aria-current="page"':''}`)).join('');
  tabs.forEach(([k])=>click('nav-'+k,()=>ir(k)));
  if(t)await ({depositos,peso,inventario,ventas,auditoria,config})[t]();
}
async function depositos(){
  const d=await api('/depositos/nuevo');
  app.innerHTML=hero('CU-03 · Portal ciudadano','Tus depósitos','Solicita un pesaje. El operador verifica el peso y después podrás registrar el depósito.',`<div class="info"><div class="eyebrow">Tus recompensas</div><div class="big">${d.saldo} pts</div></div>`)
  +grid(card('Paso 1 · Solicitar pesaje',form('solicitar',campos(sel('Material','material',S.cat.materiales),sel('Punto de recepción','punto',S.cat.puntos)),btn('Solicitar confirmación de peso'))+'<p class="muted">Por seguridad, únicamente el operador confirma el peso real. No necesitas escribirlo tú.</p>'),card('Paso 2 · Consultar y registrar',form('dep',campos(sel('Material','material',S.cat.materiales),sel('Punto de recepción','punto',S.cat.puntos),campo('Observaciones','nota','text',txt)),acciones(btn('Consultar peso confirmado'),btn('Cancelar','id="cancelar-dep" type="button" class="sec"')))+ '<div id="prev"></div><p class="muted">El peso confirmado tiene una vigencia de 30 minutos y solo puede utilizarse una vez.</p>'))
  +card('Estado de tus solicitudes',acciones(btn('Actualizar solicitudes','id="actualizar-solicitudes" class="sec"'))+tabla(['Solicitud','Material','Punto','Estado','Fecha UTC'],d.solicitudes.map(x=>[code('SP',x.id),e(x.material_nombre),e(x.punto_nombre),pill(x.estado),e(x.fecha)])))
  +card('Historial de depósitos',tabla(['Depósito','Material','Peso','Puntos','Estado','Origen'],d.historial.map(x=>[code('DP',x.id),e(x.material),kg(x.gramos),x.puntos,pill(x.estado),e(estado(x.origen))])));
  on('solicitar',async f=>{const x=datos(f);const r=await api('/depositos/solicitudes',{material:+x.material,punto:+x.punto});await depositos();mensaje('Solicitud '+code('SP',r.id)+' enviada. El operador debe confirmar el peso; después actualiza y continúa con el paso 2.');});
  click('actualizar-solicitudes',depositos);
  const f=$('#dep');let previsto;
  f.addEventListener('change',ev=>{limpiarError(f);if(ev.target.name!=='nota'){$('#prev').innerHTML='';previsto=null;mensaje();}});
  click('cancelar-dep',()=>{f.reset();$('#prev').innerHTML='';previsto=null;});
  const base=()=>({material:+f.elements.material.value,punto:+f.elements.punto.value});
  function muestra(r){
    previsto=r;
    $('#prev').innerHTML=resumen(['Peso',kg(r.gramos)],['Origen',e(estado(r.origen))],['Tarifa',e(r.tasa)+' pts/kg'],['Recompensa',r.puntos+' puntos'])+btn('Confirmar y registrar','id="guardar-dep" type="button"');
    click('guardar-dep',async()=>{
      try{const x=await api('/depositos',{...base(),...previsto,nota:f.elements.nota.value});await depositos();mensaje(`Depósito ${code('DP',x.id)} registrado. +${x.puntos} puntos · Saldo ${x.saldo} pts.`);}
      catch(x){if(x.resumen)muestra(x.resumen);error(x,f);}
    });
  }
  on('dep',async()=>{$('#prev').innerHTML='';previsto=null;try{muestra(await api('/depositos/previsualizacion',base()));}catch(x){if(x.codigo==='CONFIRMACION_REQUERIDA')mensaje('Aún no hay peso confirmado para este material y punto. Haz el paso 1 y solicita al operador que atienda tu solicitud.',true);else throw x;}});
}
async function peso(){
  const d=await api('/depositos/solicitudes-pendientes');
  app.innerHTML=hero('CU-03 · Operador autorizado','Confirmación de pesajes','Atiende las solicitudes enviadas por ciudadanos, verifica físicamente el material y registra el peso real.')
  +card('Solicitudes pendientes',tabla(['Solicitud','Ciudadano','Material','Punto','Fecha UTC','Acción'],d.filas.map(x=>[code('SP',x.id),e(x.ciudadano_nombre),e(x.material_nombre),e(x.punto_nombre),e(x.fecha),btn('Atender',`type="button" id="atender-${x.id}" data-solicitud="${x.id}"`)])))
  +card('Confirmar pesaje',form('peso',campos(sel('Ciudadano','ciudadano',S.cat.ciudadanos),sel('Material','material',S.cat.materiales),sel('Punto de recepción','punto',S.cat.puntos),campo('Peso comprobado (kg)','kg','number',pesos),campo('Motivo de confirmación','motivo','text','required '+txt),`<input type="hidden" name="solicitud" value="">`),acciones(btn('Confirmar peso verificado'),btn('Limpiar','type="reset" class="sec"')))+ '<p id="peso-ayuda" class="muted">Puedes elegir una solicitud pendiente o confirmar manualmente para un ciudadano registrado.</p>');
  accionesData('[data-solicitud]',el=>{const x=d.filas.find(x=>x.id===+el.dataset.solicitud),f=$('#peso');f.elements.ciudadano.value=x.ciudadano;f.elements.material.value=x.material;f.elements.punto.value=x.punto;f.elements.solicitud.value=x.id;$('#peso-ayuda').textContent='Atendiendo '+code('SP',x.id)+' · '+x.ciudadano_nombre+'. Confirma el peso observado.';f.elements.kg.focus();});
  on('peso',async f=>{const d=datos(f);const r=await api('/depositos/confirmacion-peso',{...d,ciudadano:+d.ciudadano,punto:+d.punto,material:+d.material,...(d.solicitud?{solicitud:+d.solicitud}:{})});await peso();mensaje('Lectura #'+r.id+' confirmada · '+kg(r.gramos)+'. La persona puede registrar su depósito durante 30 minutos.');});
}
async function inventario(){
  const query=new URLSearchParams({...S.filtros,pagina:S.p});
  const [d,l,det]=await Promise.all([api('/inventario/depositos-pendientes?'+query),api('/lotes?pagina='+S.lp),S.lote?api('/lotes/'+S.lote):null]);
  const pendientes=card('Depósitos pendientes',form('filtros',campos(sel('Material','material',S.cat.materiales,S.filtros.material,'Todos',false),sel('Punto','punto',S.cat.puntos,S.filtros.punto,'Todos',false),campo('Desde','desde','date',`value="${e(S.filtros.desde)}"`),campo('Hasta','hasta','date',`value="${e(S.filtros.hasta)}"`)),btn('Filtrar','class="sec"'))
  +tabla(['Elegir','Depósito','Material / punto','Peso','Fecha UTC'],d.filas.map(x=>[`<input type="checkbox" aria-label="Seleccionar ${code('DP',x.id)}" data-dp="${x.id}" ${S.seleccion.has(x.id)?'checked':''}>`,code('DP',x.id),e(x.material_nombre)+'<br><small>'+e(x.punto_nombre)+'</small>',kg(x.gramos),e(x.fecha.slice(0,10))]))+page('pend',d));
  const lotes=card('Lotes',form('lote-nuevo',campos(sel('Material del lote','material',S.cat.materiales),sel('Ubicación','ubicacion',S.cat.ubicaciones)),btn('Crear lote'))
  +tabla(['Lote','Material / ubicación','Peso','Estado'],l.filas.map(x=>[btn(code('LT',x.id),`class="sec" id="lt-${x.id}" data-lt="${x.id}"`),e(x.material_nombre)+'<br><small>'+e(x.ubicacion_nombre)+'</small>',kg(x.gramos),pill(x.estado)]))+page('lotes',l));
  app.innerHTML=hero('CU-07 · Portal administrativo','Inventario y lotes','Agrupa depósitos compatibles y conserva el historial de cada movimiento.')
    +grid(pendientes,lotes)+`<div class="marco" id="detalle-lote">${det?loteDetalle(det):''}</div>`;
  app.querySelectorAll('[data-dp]').forEach(x=>x.addEventListener('change',()=>x.checked?S.seleccion.add(+x.dataset.dp):S.seleccion.delete(+x.dataset.dp)));
  on('filtros',async f=>{S.filtros=datos(f);S.p=1;await inventario();});
  bindPage('pend','p',inventario);bindPage('lotes','lp',inventario);
  accionesData('[data-lt]',async x=>{S.lote=+x.dataset.lt;await inventario();$('#detalle-lote').scrollIntoView({block:'start'});});
  on('lote-nuevo',async f=>{const d=datos(f);const r=await api('/lotes',{material:+d.material,ubicacion:+d.ubicacion});S.lote=r.id;S.lp=1;await inventario();mensaje(code('LT',r.id)+' creado.');});
  if(det)bindLote(det);
}
function loteDetalle(l){
  const operable=['ABIERTO','DISPONIBLE'].includes(l.estado);
  const activo=l.gramos>0&&operable;
  const nombre=(a,id)=>a.find(x=>x.id===id)?.nombre||'—';
  return card('Detalle '+code('LT',l.id),resumen(['Material',e(nombre(S.cat.materiales,l.material))],['Peso actual',kg(l.gramos)],['Ubicación',e(nombre(S.cat.ubicaciones,l.ubicacion))],['Estado',pill(l.estado)])
   +acciones(l.estado==='ABIERTO'?btn('Asignar depósitos seleccionados','id="asignar"'):'',l.estado==='ABIERTO'&&l.gramos?btn('Marcar disponible','id="habilitar" class="sec"'):'')
   +(activo?detalles('Registrar traslado o merma',form('mov',campos(esel('Movimiento','tipo',['TRASLADO','MERMA'],'TRASLADO'),campo('Peso del movimiento (kg)','kg','number',pesos),sel('Nueva ubicación para traslado','ubicacion',S.cat.ubicaciones,'','Solo para traslado',false),campo('Motivo para merma / nota','nota','text',txt)),btn('Registrar movimiento')))+detalles('Registrar procesamiento',form('proc',campos(esel('Procesamiento','tipo',['INTERNO','EXTERNO'],'INTERNO'),sel('Empresa para procesamiento externo','empresa',S.cat.procesadoras,'','Solo para externo',false),campo('Actividad','nota','text','required '+txt)),btn('Registrar procesamiento'))):'')
   +(l.estado==='EN_PROCESAMIENTO'?form('ret',campos(campo('Peso de retorno (kg)','kg','number',pesos),sel('Ubicación de retorno','ubicacion',S.cat.ubicaciones)),btn('Confirmar retorno')):'')
   +(perm('CORREGIR_LOTE')&&l.estado==='DISPONIBLE'?detalles('Corrección autorizada · reabrir lote',form('reabrir',campos(campo('Justificación','justificacion','text','required '+txt)),btn('Reabrir lote','class="peligro"'))):'')
   +'<h3 class="marco">Historial de movimientos</h3>'+tabla(['Movimiento','Peso movido','Peso resultante','Relacionado','Destino','Responsable / detalle'],l.movimientos.map(x=>[e(estado(x.tipo)),kg(x.gramos),kg(x.peso_resultante),x.deposito?code('DP',x.deposito):x.orden?code('OV',x.orden):'—',e(x.ubicacion_destino||'—'),e(x.responsable)+'<br><small>'+e(x.detalle)+'</small>']))
   +'<h3>Procesamientos</h3>'+tabla(['Tipo','Empresa','Actividad','Responsable','Retorno UTC'],l.actividades.map(x=>[e(estado(x.tipo)),e(x.empresa||'—'),e(x.detalle),e(x.responsable),e(x.retorno||'—')])));
}
function bindLote(l){
  const post=async(path,b,mensajeOk,m='POST')=>{await api('/lotes/'+l.id+'/'+path,b,m);await inventario();mensaje(mensajeOk);};
  click('asignar',async()=>{await api('/lotes/'+l.id+'/depositos',{depositos:[...S.seleccion]});S.seleccion.clear();await inventario();mensaje('Depósitos asignados al lote '+code('LT',l.id)+'.');});
  click('habilitar',()=>post('estado',{estado:'DISPONIBLE'},'Lote disponible para la venta.','PATCH'));
  on('mov',f=>{const d=datos(f);return post('movimientos',{...d,ubicacion:+d.ubicacion},'Movimiento registrado.');});
  on('proc',f=>{const d=datos(f);return post('procesamientos',{...d,empresa:+d.empresa},'Procesamiento registrado.');});
  on('ret',f=>{const d=datos(f);return post('retorno-procesamiento',{...d,ubicacion:+d.ubicacion},'Retorno confirmado. Lote disponible.');});
  on('reabrir',f=>post('estado',{estado:'ABIERTO',...datos(f)},'Lote reabierto con justificación registrada.','PATCH'));
}
async function ventas(){
  const filtro=S.ventaFiltro||{};
  const [d,lot,det]=await Promise.all([api('/ordenes?pagina='+S.vp),api('/lotes?'+new URLSearchParams({estado:'DISPONIBLE',...filtro,pagina:S.vl||1})),S.orden?api('/ordenes/'+S.orden):null]);
  const ids=new Set(lot.filas.map(x=>x.id));
  const cot=det?.estado==='RECHAZADA';
  const lotes=[...lot.filas];
  if(cot)for(const l of det.lineas)if(!ids.has(l.lote))lotes.push({id:l.lote,material_nombre:l.material_nombre,gramos:null});
  app.innerHTML=hero('CU-08 · Portal administrativo','Órdenes de venta','Cotiza material disponible, registra la entrega y conserva la salida vinculada a la orden.')
  +grid(card('Lotes disponibles',form('filtro-venta',campos(sel('Material','material',S.cat.materiales,filtro.material,'Todos',false)),btn('Filtrar lotes','class="sec"'))
    +tabla(['Lote','Material','Peso'],lot.filas.map(x=>[code('LT',x.id),e(x.material_nombre),kg(x.gramos)]))+page('lotventa',lot)),
    card(cot?'Modificar '+code('OV',det.id):'Nueva cotización',form('orden-form',campos(sel('Comprador','comprador',S.cat.compradores,cot?det.comprador:''),campo('Condiciones','condiciones','text',`${txt} value="${e(cot?det.condiciones:'')}"`))
      +'<div id="lineas"></div><p id="monto" class="muted" aria-live="polite"></p>'+acciones(btn('Añadir línea','id="add-linea" type="button" class="sec"'),btn(cot?'Guardar revisión':'Guardar cotización')))))
  +`<div class="marco">${card('Órdenes registradas',tabla(['Orden','Comprador','Total cotizado','Estado','Pago'],d.filas.map(x=>[btn(code('OV',x.id),`class="sec" id="ov-${x.id}" data-ov="${x.id}"`),e(x.comprador_nombre),bal(x.total),pill(x.estado),e(estado(x.pago))]))+page('ordenes',d)+(det?btn('Cerrar detalle','id="cerrar-orden" class="sec"'):''))}</div>`
  +`<div id="detalle-orden">${det?ordenDetalle(det):''}</div>`;
  const opcionesL=lotes.map(l=>({id:l.id,nombre:code('LT',l.id)+' · '+l.material_nombre+(l.gramos===null?' · revalidar': ' · '+kg(l.gramos))}));
  const holder=$('#lineas');let serial=0;
  function monto(){
    let suma=0;
    holder.querySelectorAll('.linea').forEach(r=>{suma+=Math.round(+(r.querySelector('[name=kg]').value||0)*1000)*Math.round(+(r.querySelector('[name=precio]').value||0)*100);});
    $('#monto').textContent='Total cotizado estimado · '+bal(Math.round(suma/1000));
  }
  function add(l={}){
    const n=++serial, el=document.createElement('div');el.className='linea';el.id='linea-'+n;
    el.innerHTML=campos(sel('Lote','lote',opcionesL,l.lote),campo('Peso (kg)','kg','number',`${pesos} max="1000000" value="${l.gramos?l.gramos/1000:''}"`),campo('Precio B/. por kg','precio','number',`required min="0.01" step="0.01" max="1000000" value="${l.precio?l.precio/100:''}"`))+btn('Quitar línea',`type="button" class="sec" id="quitar-${n}"`);
    holder.append(el);
    click('quitar-'+n,()=>{if(holder.children.length===1){mensaje('La cotización necesita al menos una línea.',true);return;}el.remove();monto();});
    monto();
  }
  holder.addEventListener('input',monto);
  if(cot)det.lineas.forEach(add);else add();
  click('add-linea',()=>{if(holder.children.length<30)add();});
  on('filtro-venta',async f=>{S.ventaFiltro=datos(f);S.vl=1;await ventas();});
  if(!S.vl)S.vl=1;
  bindPage('lotventa','vl',ventas);bindPage('ordenes','vp',ventas);
  on('orden-form',async f=>{
    const x=datos(f);const lineas=[...holder.querySelectorAll('.linea')].map(r=>({lote:+$('[name=lote]',r).value,kg:$('[name=kg]',r).value,precio:$('[name=precio]',r).value}));
    const r=await api(cot?'/ordenes/'+det.id:'/ordenes',{comprador:+x.comprador,condiciones:x.condiciones,lineas},cot?'PATCH':'POST');S.orden=r.id;S.vp=1;await ventas();mensaje(code('OV',r.id)+' guardada · '+bal(r.total)+'.');
  });
  accionesData('[data-ov]',async x=>{S.orden=+x.dataset.ov;await ventas();$('#detalle-orden').scrollIntoView({block:'start'});});
  click('cerrar-orden',async()=>{S.orden=null;await ventas();});
  if(det)bindOrden(det);
}
function ordenDetalle(o){
  return card('Detalle '+code('OV',o.id),resumen(['Comprador',e(o.comprador_nombre)],['Estado',pill(o.estado)],['Total cotizado',bal(o.total)],['Factura',e(o.factura||'—')],['Pago',e(estado(o.pago))])
  +`<p><strong>Condiciones</strong> · ${e(o.condiciones||'—')}<br><strong>Despacho</strong> · ${e(o.despacho||'—')} ${e(o.nota_despacho||'')}<br><strong>Recepción UTC</strong> · ${e(o.recepcion||'—')}${o.rechazo?'<br><strong>Motivo del rechazo</strong> · '+e(o.rechazo):''}</p>`
  +tabla(['Lote','Material','Cotizado','Precio/kg','Recibido','Acordado','Incidencia'],o.lineas.map(x=>[code('LT',x.lote),e(x.material_nombre),kg(x.gramos),bal(x.precio),x.recibido===null?'—':kg(x.recibido),x.acordado===null?'—':kg(x.acordado),x.resuelta?'Resuelta · '+e(x.resolucion):x.incidencia?pill('CON_INCIDENCIA'):'—']))
  +(o.estado==='PENDIENTE'?acciones(btn('Registrar aceptación','id="aceptar"')):'')
  +(['PENDIENTE','ACEPTADA'].includes(o.estado)?detalles('Registrar rechazo',form('rechazo',campos(campo('Motivo','motivo','text','required '+txt)),btn('Confirmar rechazo','class="peligro"'))):'')
  +(o.estado==='ACEPTADA'?form('despacho',campos(campo('Fecha de despacho','fecha','date',`required value="${hoy()}"`),campo('Observaciones de despacho','nota','text',txt)),btn('Registrar despacho')):'')
  +(o.estado==='DESPACHADA'?form('recibir',campos(...o.lineas.map(l=>campo('Peso recibido '+code('LT',l.lote)+' (kg)','g'+l.id,'number',`required min="0" step="0.001" value="${l.gramos/1000}"`))),btn('Registrar recepción')):'')
  +(o.estado==='CON_INCIDENCIA'?'<p class="info">Cierre bloqueado hasta resolver todas las incidencias.</p>'+o.lineas.filter(x=>x.incidencia&&!x.resuelta).map(l=>form('inc-'+l.incidencia,`<h3>Incidencia #${l.incidencia} · ${code('LT',l.lote)}</h3>`+campos(campo('Peso acordado (kg)','kg','number',`required min="0" step="0.001" value="${l.recibido/1000}"`),campo('Resolución','resolucion','text','required '+txt)),btn('Resolver incidencia'))).join(''):'')
  +(o.estado==='RECIBIDA'?form('factura',campos(campo('Número de factura','factura','text',`required maxlength="80" value="${e(o.factura)}"`),esel('Estado del pago','pago',['PENDIENTE','PARCIAL','PAGADO'],o.pago)),btn('Guardar factura y pago')):'')
  +(['RECIBIDA','CON_INCIDENCIA'].includes(o.estado)?`<div class="marco">${btn('Completar orden','id="completar" class="sec"')}</div>`:''));
}
function bindOrden(o){
  const post=async(path,b,text)=>{
    const r=await api('/ordenes/'+o.id+'/'+path,b);await ventas();mensaje(text+' Estado · '+estado(r.estado)+'.');
  };
  click('aceptar',()=>post('aceptacion',{},'Orden aceptada. Los lotes quedaron reservados.'));
  on('rechazo',f=>post('rechazo',datos(f),'Rechazo registrado.'));
  on('despacho',f=>post('despacho',datos(f),'Despacho registrado.'));
  on('recibir',f=>post('recepcion',{pesos:Object.fromEntries(Object.entries(datos(f)).map(([k,v])=>[k.slice(1),v]))},'Recepción registrada.'));
  on('factura',f=>post('factura',datos(f),'Factura y pago guardados.'));
  click('completar',()=>post('cierre',{},'Orden completada. Existencias actualizadas.'));
  o.lineas.filter(l=>l.incidencia&&!l.resuelta).forEach(l=>on('inc-'+l.incidencia,async f=>{await api('/incidencias/'+l.incidencia+'/resolucion',datos(f));await ventas();mensaje('Incidencia resuelta.');}));
}
async function auditoria(){
  const d=await api('/bitacora?pagina='+S.ap);
  app.innerHTML=hero('Control transversal','Bitácora','Consulta operaciones confirmadas e intentos rechazados por las reglas del sistema.')
    +card('Registro de operaciones',tabla(['Fecha UTC','Usuario / rol','Acción','Entidad','Resultado','Detalle'],d.filas.map(x=>[e(x.fecha),e(x.usuario?'#'+x.usuario+' · '+estado(x.rol):'—'),e(x.accion),e(x.entidad)+(x.entidad_id?' #'+x.entidad_id:''),pill(x.resultado),e(x.detalle||'—')]))+page('audit',d));
  bindPage('audit','ap',auditoria);
}
async function config(){
  S.cat=await api('/catalogos');
  app.innerHTML=hero('Configuración · Acceso restringido','Tarifas de recompensa','Una tarifa nueva no altera los depósitos que ya se registraron.')
    +card('Programar tarifa',form('tarifa',campos(sel('Material','material',S.cat.materiales),campo('Puntos/kg','tasa','number',pesos),esel('Redondeo','redondeo',['ABAJO','CERCANO','ARRIBA'],'ABAJO'),campo('Vigente desde (UTC)','desde','date',`required min="${hoy()}" value="${hoy()}"`)),btn('Guardar tarifa')))
    +card('Historial de vigencias',tabla(['Material','Puntos/kg','Redondeo','Desde (incluido)','Hasta (excluido)'],S.cat.tarifas.map(x=>[e(x.nombre),e(x.tasa),e(estado(x.redondeo)),e(x.desde),e(x.hasta||'Sin fecha final')])));
  on('tarifa',async f=>{const d=datos(f);await api('/configuracion/tarifas',{...d,material:+d.material});await config();mensaje('Tarifa guardada.');});
}
iniciar().catch(x=>error(x));
