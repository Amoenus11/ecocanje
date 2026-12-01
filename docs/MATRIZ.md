# Matriz de trazabilidad · Fase 3

Rutas relativas a la raíz. Las pruebas T01–T08 se encuentran en `tests/test_flujos.py`. E01–E23 corresponden a la posición de la solicitud en `docs/evidencia/transcripcion_http.json`.

| RF / CU | Componente / diseño | Archivo y símbolo implementado | Verificación / estado |
|---|---|---|---|
| RF-01 / CU-01, CU-04 | Usuario e historial | `services/depositos.py`¹ · `ServicioDepositos.contexto` | Historial propio de depósitos y saldo como soporte. CU completos fuera del alcance. |
| RF-02 / CU-02 | Acceso central · D-02 | `ecocanje/api.py` · `Aplicacion.procesar`. `ecocanje/seguridad.py` · `iniciar_sesion`, `autenticar`, `autorizar` | T02, T06 y T07. Soporte implementado para los tres CU. |
| RF-03 / CU-05 | Configuración · D-04 | `services/configuracion.py`¹ · `catalogos`, `tarifa`. `data/demo.sql` | T06. Catálogo y actualización de tarifa, sin CRUD integral de CU-05. |
| RF-04 / CU-03 | Depósito · D-03, D-05, D-09 | `services/depositos.py`¹ · `ServicioDepositos.confirmar_deposito`. `web/app.js` · `depositos`, `peso` | T01, T08 / E03–E05. Implementado. |
| RF-05 / CU-03 | Validación · D-03, D-04, D-10 | `services/depositos.py`¹ · `ValidadorDeposito`, `ConfirmacionManualPeso.obtener_peso`, `ServicioDepositos.previsualizar` | T01, T02, T06 / E01–E04. Implementado con pesaje manual. |
| RF-06 / CU-03 | Saldo y recompensa · D-04, D-05, D-06 | `services/depositos.py`¹ · `CalculadoraRecompensa.calcular`, `ServicioDepositos.confirmar_deposito`. `data/schema.sql` · `ciudadano`, `movimiento_puntos` | T01, T06, T08 / E04–E05. Implementado. |
| RF-07 / CU-06 | Canje de beneficios | No implementado en Fase 3 | Fuera del alcance. |
| RF-08 / CU-07 | Inventario · D-05, D-07 | `services/inventario.py`¹ · `ServicioInventario.pendientes`, `crear`, `asignar`. `web/app.js` · `inventario`, `bindLote` | T03 / E06–E08. Implementado. |
| RF-09 / CU-07 | Movimientos y estados · D-05, D-06, D-07 | `services/inventario.py`¹ · `Lote.puede_cambiar_a`, `ServicioInventario.registrar_movimiento`, `procesar`, `retorno`, `habilitar` | T03, T07 / E09–E11. Implementado. |
| RF-10 / CU-08 | Cotización y reserva · D-07, D-08 | `services/ventas.py`¹ · `ServicioVentas.guardar`, `aceptar`, `rechazar`. `services/inventario.py`¹ · `disponible`. `web/app.js` · `ventas` | T04, T05 / E12–E15. Implementado. |
| RF-11 / CU-08 | Recepción y salida · D-05, D-06, D-07 | `services/ventas.py`¹ · `despachar`, `recibir`, `resolver`, `facturar`, `completar`, `OrdenVenta.puede_completarse`. `services/inventario.py`¹ · `registrar_salida`. `web/app.js` · `bindOrden` | T04, T05 / E16–E22. Implementado. |
| RF-12 / CU-09 | Reportes | Bitácora transversal disponible en `api.bitacora`, sin módulo de reportes | CU-09 fuera del alcance. |

¹ Los archivos `services/` se encuentran dentro de `ecocanje/`.

## Alternativas y excepciones

| Flujo | Ubicación de la regla | Comportamiento observado |
|---|---|---|
| CU-03 A1 · Confirmación manual | `depositos.ServicioDepositos.confirmar_peso` y permiso `CONFIRMAR_PESO` | T01–T02 / E01–E03. Solo un operador autorizado valida, registra motivo y peso. |
| CU-03 E1 · Material no aceptado | `depositos.ValidadorDeposito.material` | T02. `MATERIAL_NO_ACEPTADO`. |
| CU-03 E2 · Peso inválido | `depositos.ValidadorDeposito.peso` | T02 / E02. `PESO_INVALIDO`. |
| CU-03 · Cambio antes de confirmar | `depositos.ServicioDepositos.confirmar_deposito` | T06. `RESUMEN_CAMBIO` con nuevo peso o tarifa sin acreditar dos veces. |
| CU-07 A1 · Procesamiento externo | `inventario.ServicioInventario.procesar` y `retorno` | T03 / E10–E11. En procesamiento → Disponible. |
| CU-07 E1 · Inconsistencia de peso | `inventario.Lote.aplicar_movimiento`, `registrar_movimiento`, `retorno` | T03 / E09. `PESO_EXCEDE_EXISTENCIA`. |
| CU-07 E2 · Estado incompatible | `inventario.Lote.puede_cambiar_a`, `habilitar` | T03, T07. `TRANSICION_NO_PERMITIDA`; corrección limitada y auditada. |
| CU-08 A1 · Cotización rechazada | `ventas.ServicioVentas.rechazar` y `guardar` | T04. Libera la reserva y admite revisión. |
| CU-08 E1 · Lote no disponible | `inventario.ServicioInventario.disponible` | T04, T05 / E15. `LOTE_NO_DISPONIBLE`, sin reservas parciales. |
| CU-08 E2 · Diferencia de entrega | `ventas.ServicioVentas.recibir`, `resolver` y `OrdenVenta.puede_completarse` | T04 / E17–E22. `CIERRE_BLOQUEADO` hasta conciliar y documentar. |
| Transversal · Auditoría e integridad | `comun.auditar`, `db.transaccion`, `api.Aplicacion.auditar_error` | T03–T05, T07–T08 / E23. Rechazos auditados, rollback e historial inmutable. |
