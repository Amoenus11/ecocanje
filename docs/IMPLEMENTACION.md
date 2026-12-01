# Informe técnico · Fase 3

**EcoCanje Panamá · Ingeniería de Software II · Universidad Tecnológica de Panamá · 15 de noviembre de 2026**

La aplicación ejecuta CU-03, CU-07 y CU-08. Los roles se separan en presentación y se verifican en servidor. El flujo enlaza el depósito con su lote y el lote con la línea de orden y el movimiento de salida.

## Capas y decisiones

| Diseño Fase 2 | Implementación |
|---|---|
| D-01 · Monolito modular | `web/` → `ecocanje/api.py` → `ecocanje/services/` → `ecocanje/db.py` y `data/schema.sql`. Ventas solicita a Inventario reserva, cambios de estado y salida. |
| D-02 · Acceso central | `seguridad.autenticar` y `autorizar`, previo a los servicios. Permisos por rol en SQLite. PBKDF2-SHA256 con sal, token aleatorio con huella en base y cookie HttpOnly y SameSite. |
| D-03 · Fuente desacoplada | `IFuentePeso` con `ConfirmacionManualPeso`. No se afirma una conexión con hardware. Los pesos quedan vinculados a operador, motivo, ciudadano, material y punto. |
| D-04 · Reglas vigentes | Rango en MATERIAL. Tarifas por material con vigencia [inicio, fin), redondeo y control contra solapamiento. La administración programa tarifas desde el portal; depósito conserva instantánea y referencia. |
| D-05 · Atomicidad | `db.transaccion` con BEGIN IMMEDIATE para escrituras. Reserva y cierre de todas las líneas, acreditación y asignación son indivisibles. SQLite serializa escritores. |
| D-06 · Movimientos | Historial de puntos y de lote protegido contra UPDATE y DELETE. Peso y saldo consolidados se actualizan dentro de la misma transacción. |
| D-07 · Estados | `inventario.Lote` y `ventas.OrdenVenta`. Cambiar estados por otros medios se rechaza. La corrección excepcional se limita a reabrir un lote disponible con permiso y motivo. |
| D-08 · Reserva total | Crear cotización no reserva. Aceptar revalida y bloquea el lote completo. Rechazar antes de despacho libera; cerrar resta el peso acordado. |
| D-09 · Bitácora | Inserción en cada operación crítica. Los rechazos de escritura se conservan en transacción independiente, sin persistir cambios de negocio rechazados. |
| D-10 · Interfaz | Portales responsivos, campos etiquetados y validaciones nativas de formato. API con código y mensaje, y campo cuando es identificable. Consultas de depósitos, lotes, órdenes y bitácora paginadas. |

## Ajustes de implementación justificados

1. **Tecnologías antes pendientes.** HTML/CSS/JS y Python estándar con SQLite. La instalación local no requiere descargar dependencias. Se usa HTTP restringido a loopback. Si se evalúa detrás de un proxy HTTPS, el proceso admite `--origen-publico https://servidor` para verificar Origin y emitir cookie Secure. No se realizó despliegue ni se configuraron certificados o respaldos periódicos. No publicar el servidor de laboratorio tal cual.
2. **Peso manual verificable.** El operador valida primero con su cuenta. Una lectura dura 30 minutos, se vincula al contexto, solo se usa una vez y la más reciente sustituye a las previas del mismo contexto. El resumen es un comprobante para reconfirmar, nunca el origen del cálculo. Ante cambios de tarifa o lectura se presenta el resumen nuevo.
3. **Unidades exactas.** Gramos enteros en persistencia y API. El formulario acepta kilogramos con hasta tres decimales. Para ventas se guardan precios en centavos por kilogramo. El total cotizado se redondea al centavo más cercano sobre el agregado. Las tarifas de recompensa se calculan con Decimal y no se mezclan con los precios de venta.
4. **Movimientos operativos.** El traslado mueve todo el lote por mantener una única ubicación asociada. La merma documentada no puede exceder el peso ni dejar un lote disponible en cero. El retorno registra el peso real y ubicación; el peso no puede superar el envío porque no se modela adición de otro material durante el procesamiento.
5. **Recepción y cierre.** Se registra el peso recibido por línea y se crea una incidencia por diferencia. Se documenta el peso conciliado antes del cierre. La cotización original conserva sus condiciones monetarias, no es una factura ni se recalcula el total por una incidencia. Un peso acordado de cero no crea una salida ficticia. La orden exige registrar un estado de pago, no necesariamente `PAGADO`, según la condición de cierre de Fase 2.
6. **Correcciones restringidas.** La modificación de la orden es una revisión tras rechazo y antes del despacho. No se alteran ventas completadas ni se fuerza una transición que desincronice el lote. Los códigos visibles DP, LT y OV se construyen a partir de la clave única, sin un segundo identificador duplicado.

## Estado de los requisitos no funcionales

| RNF | Comprobación y límite |
|---|---|
| RNF-01 | Formularios y mensajes de error en pantalla. Las respuestas de error se verificaron por HTTP. |
| RNF-02 | Índices, paginación y tiempos observados en el escenario local, incluido el JSON. No se certificó carga normal con un volumen acordado. |
| RNF-03 | Sesiones, permisos y hash comprobables. La configuración HTTPS detrás de proxy no se desplegó. |
| RNF-04 | Separación de roles y pruebas de lectura ajena denegada, sin contacto del ciudadano en el listado de inventario. Reportes externos no incluidos. |
| RNF-05 | Bitácora, actor, hora UTC, entidad y resultado. Verificados en prueba automatizada y escenario registrado. |
| RNF-06 | Restricciones, validaciones, reserva concurrente, rollback e historial de solo inserción. Verificados por pruebas automatizadas. |
| RNF-07 | Módulos independientes, catálogos SQL y tarifas editables como datos. CRUD completo de configuración y beneficios fuera de los tres CU. |
| RNF-08 | Diseño responsivo previsto para pantalla de escritorio y tableta. No se declara certificación multinavegador. |

**Fuera del alcance** · Báscula física, logística, procesamiento físico, emisión fiscal, cobro real y los otros casos de uso de Fase 2. Los compradores y procesadoras no inician sesión. La demostración usa solo datos ficticios.
