# Comprobación individual · Guion breve

No hace falta memorizar el repositorio. Sigue el recorrido de un dato en tres bloques y muestra los archivos cuando te pregunten cómo lo resolviste.

| Bloque | Qué mostrar en pantalla | Dónde abrir el código |
|---|---|---|
| 1. Depósito | 4.5 kg de PET confirmados por operador. Previsualización y nuevo saldo de 11 puntos. | `ecocanje/services/depositos.py` → `confirmar_peso`, `previsualizar`, `confirmar_deposito`. |
| 2. Lote | Selección del depósito, creación, asignación y retorno externo de 4 kg. | `ecocanje/services/inventario.py` → `asignar`, `procesar`, `retorno` y `TRANSICIONES`. |
| 3. Venta | Aceptación, recepción de 2.75 kg, cierre bloqueado, conciliación y remanente de 1.25 kg. | `ecocanje/services/ventas.py` → `aceptar`, `recibir`, `resolver`, `completar`. `inventario.py` → `registrar_salida`. |

## Cuatro explicaciones para la rúbrica

- **Funcionalidad (25 %)**. «Un depósito asignado alimenta un lote y la venta registra el descuento en el mismo lote. Con el mismo peso puedo seguir la operación de principio a fin».
- **Código (30 %)**. «La interfaz envía JSON, `Aplicacion.procesar` verifica el permiso, el servicio valida la operación y `db.transaccion` confirma o revierte sus escrituras».
- **Diseño e implementación (25 %)**. «Conservamos el monolito modular. Ventas no actualiza el lote directamente. Llama a Inventario, que valida el lote y registra su movimiento».
- **Validaciones y cambios (20 %)**. «No había báscula confirmada, por eso implementamos el flujo manual de Fase 2. El peso lo confirma otro rol y el servidor calcula los puntos; no los toma del formulario».

## Preguntas de práctica

- **¿Qué pasa si dos compradores aceptan el mismo lote?** Ambas cotizaciones pueden existir, pero la segunda aceptación vuelve a revisar la disponibilidad dentro de su transacción y recibe `LOTE_NO_DISPONIBLE`.
- **¿Cuál es la diferencia entre despacho y cierre?** Despacho cambia estados y registra fecha. Cierre descuenta los gramos conciliados y deja el lote Vendido o Disponible con remanente.
- **¿Por qué no desaparece la bitácora al revertir un error?** El error se audita después de revertir la transacción de negocio, en una transacción distinta. Las operaciones exitosas registran su bitácora junto con los demás cambios.
- **¿Por qué la UI no autoriza?** Ocultar un botón solo orienta. La API aplica el rol incluso en una consulta o solicitud directa.
- **¿Dónde se preserva la tarifa anterior?** En la referencia y la instantánea de tasa, modo y puntos del depósito. Al cambiar la tarifa, el saldo histórico no se recalcula.

Ensaya primero los tres pasos de demostración del README. Para una defensa breve, muestra un éxito y un error por caso antes de abrir la matriz.
