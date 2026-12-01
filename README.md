# EcoCanje Panamá — Fase 3

Aplicación web ejecutable de Ingeniería de Software II, Universidad Tecnológica de Panamá. Implementa el ciclo **depósito → lote → venta** definido en el documento EcoCanje Fase 2. La interfaz, la API, las reglas y SQLite forman una sola aplicación local. La base se crea al primer inicio y conserva los registros entre ejecuciones.

## 1. Arrancar en Windows

1. Descomprime todo el ZIP. Entra a la carpeta `EcoCanje_Fase3`.
2. Con Python 3.10 o superior instalado, ejecuta `Iniciar_EcoCanje.bat`. Como alternativa, abre PowerShell en esa carpeta y escribe `py -3 -m ecocanje.api`. Si tu instalación no incluye `py`, usa `python -m ecocanje.api`.
3. Deja abierta la ventana y navega a **http://127.0.0.1:8000**. Para detener el servidor usa **Ctrl+C**.
4. En macOS o Linux ejecuta `python3 -m ecocanje.api` desde la misma carpeta.

No requiere instalar paquetes de Python, Node ni un servidor externo de base de datos. Si el puerto está ocupado, agrega `--port 8001` y usa el puerto nuevo en la URL. Si aparece un error al ejecutar `ecocanje.api`, confirma que la consola está en la carpeta donde está este README.

## 2. Cuentas y datos de demostración

La pantalla inicial tiene botones para rellenar las cuentas. La contraseña de todas es **EcoDemo26!**.

| Correo | Perfil | Uso |
|---|---|---|
| ciudadana@ecocanje.test | Ciudadana recicladora | Previsualizar y registrar depósitos propios |
| operador@ecocanje.test | Operador autorizado | Confirmar pesos con motivo y punto de recepción |
| inventario@ecocanje.test | Administrador de inventario | Gestionar lotes, órdenes y bitácora |
| sistema@ecocanje.test | Administrador del sistema | Programar tarifas y corregir un lote habilitado con justificación |
| ciudadano2@ecocanje.test | Segundo ciudadano de control | Verificar que no puede usar una lectura ajena |

La base inicial tiene PET, aluminio y vidrio activos, un material inactivo (útil para la prueba por API), dos puntos, tres ubicaciones, dos compradores y una procesadora ficticia. No hay movimientos iniciales. El PET aplica 2.5 puntos/kg con redondeo hacia abajo. Los catálogos están en `data/demo.sql`. La aplicación es de laboratorio y utiliza nombres, correos y transacciones ficticios.

Para tener una segunda base de demostración sin borrar la primera, detén el servidor y usa `ECO_DB` con otra ruta antes de volver a ejecutarlo. En PowerShell, `$env:ECO_DB = "var/demo_nueva.sqlite3"`. En macOS/Linux, `ECO_DB=var/demo_nueva.sqlite3 python3 -m ecocanje.api`. La base normal es `var/ecocanje.sqlite3`. Para respaldarla, detén el servidor antes de copiar el archivo o usa la API de respaldo en línea de SQLite.

## 3. Probar en tres partes

### Parte 1 · CU-03 · Registrar y validar depósito

1. Entra como **Operador de peso**. Selecciona **María**, **Plástico PET** y **Estación Parque Omar**. Prueba **0.2 kg** y escribe un motivo. Al confirmar, el sistema rechaza el peso por ser inferior a 0.5 kg.
2. Cambia a **4.5 kg**, agrega un motivo y confirma. Cambia de sesión a **Ciudadana**. La lectura vence en 30 minutos y no se puede reutilizar.
3. Selecciona el mismo material y punto. Pulsa **Consultar peso y puntos**. El resumen debe mostrar **4.5 kg × 2.5 puntos/kg = 11 puntos** después del redondeo. Pulsa **Confirmar y registrar**. Desde una base limpia, el saldo queda en **11 puntos**.

### Parte 2 · CU-07 · Gestionar inventario y lotes

1. Entra como **Inventario**. En **Depósitos pendientes**, marca **DP-0001**. Crea un lote de **Plástico PET** en **Bodega principal** y pulsa **Asignar depósitos seleccionados**. El lote queda abierto con **4.5 kg**.
2. Abre **Registrar procesamiento**. Selecciona **Externo**, una procesadora y el motivo. Al guardar, debe aparecer **En procesamiento**.
3. En **Confirmar retorno**, registra **4 kg** en **Zona de clasificación**. El lote pasa a **Disponible**. En el historial se pueden comprobar la entrada, el envío y el retorno con una merma de **0.5 kg**. Alternativamente se puede habilitar directamente un lote abierto con peso, sin procesamiento externo.

### Parte 3 · CU-08 · Generar y validar una orden de venta

1. En **Órdenes de venta**, selecciona un comprador y el lote disponible. Cotiza **3 kg** a **B/. 1.25/kg**. El total cotizado es **B/. 3.75**. La cotización queda **Pendiente** y todavía no reserva el lote.
2. Pulsa **Registrar aceptación** y luego **Registrar despacho**. El lote queda reservado y después despachado, sin descontar aún la existencia.
3. Registra recepción de **2.75 kg** para provocar una diferencia. Pulsa **Completar orden** para comprobar `CIERRE_BLOQUEADO`. Escribe la resolución y confirma **2.75 kg** como peso conciliado.
4. Registra la factura **EC-DEMO-001** y el estado del pago. Completa la orden. Regresa a Inventario. El lote debe conservar **1.25 kg** en estado **Disponible** y mostrar la salida vinculada a la orden. Finalmente consulta la **Bitácora**.

Usa una base limpia para reproducir los códigos y saldos exactos. La cuenta de inventario no ve correos ni perfiles ciudadanos. La factura y el estado de pago se documentan, pero no se emiten facturas fiscales ni se efectúan cobros.

## 4. Verificar, defender y entregar

| Recurso | Contenido |
|---|---|
| `docs/IMPLEMENTACION.md` | Arquitectura, decisiones, RNF y límites |
| `docs/MATRIZ.md` | RF y flujos → componente → archivo → función → verificación |
| `docs/DEFENSA.md` | Guion por bloques para la comprobación individual |
| `docs/evidencia/transcripcion_http.json` | 23 solicitudes observadas, su respuesta y estado HTTP |
| `docs/evidencia/resultado_pruebas.txt` | Resultado real de las pruebas automatizadas |
| `tests/test_flujos.py` | Pruebas de la API y SQLite con una base temporal |
| `tests/evidencia_navegador.py` | Guion opcional para reproducir la prueba de interfaz y generar capturas |

Ejecuta `python -m unittest discover -v` y `python -m tests.generar_evidencia` desde la raíz. Los comandos funcionan también con `py -3` o `python3`. El guion visual es opcional y requiere `pip install playwright` y `python -m playwright install chromium` antes de `python tests/evidencia_navegador.py`. Las pruebas HTTP son independientes de navegador y no usan la base del usuario.

### Repositorio

El ZIP trae todos los archivos fuente y `ecocanje-fase3.bundle` con el historial Git. Tras descomprimir, ejecuta **desde la carpeta que contiene el bundle** `git clone ecocanje-fase3.bundle EcoCanje_repositorio` si necesitas el historial. El ZIP ya contiene una copia ejecutable sin tener que clonar. No se habilitó un repositorio remoto ni se publicó el servidor. Si se exige un enlace de GitHub, crea un repositorio vacío en tu cuenta, agrega su URL como remoto y sube la rama `main`.

**Base de diseño** · EcoCanje Fase 2, secciones 2–5, Universidad Tecnológica de Panamá, 7 de noviembre de 2026.

## Ajustes posteriores a Fase 3 (29 de noviembre de 2026)

### Registro e inicio de sesión
- Ya no se muestran botones para seleccionar perfiles ni se rellenan automáticamente credenciales.
- **Crear cuenta** registra exclusivamente ciudadanos mediante `POST /api/registro`, con nombre, correo único y contraseña de al menos 12 caracteres que incluya mayúscula, minúscula, número y símbolo. La contraseña se guarda como PBKDF2-HMAC-SHA256 con sal individual.
- Inicio de sesión con `POST /api/login`; cinco intentos fallidos por correo en un plazo de 15 minutos activan el bloqueo temporal. Sesiones de 8 horas con cookie HttpOnly/SameSite Strict. El acceso por rol se comprueba en el servidor.
- Los operadores y personal de inventario **no** se pueden autoasignar permisos mediante registro público. Las cuentas precargadas existen solo para la demostración (consultar instrucciones de la entrega anterior). Sustituir credenciales demo antes de un despliegue real.
- Para una instalación publicada se necesita configurar HTTPS (`--origen-publico` detrás de un proxy TLS), verificación de correo, recuperación de contraseña y controles adicionales contra abuso. El proyecto sigue siendo un prototipo académico local, no un producto desplegado.

### Solicitud de pesaje y depósito (CU-03)
1. Iniciar sesión como ciudadano, seleccionar material y punto, pulsar **Solicitar confirmación de peso**. Queda una solicitud `PENDIENTE` en la base de datos.
2. Cerrar sesión, entrar con una cuenta de **operador**, abrir **Confirmación de peso**, elegir **Atender** en la solicitud, ingresar peso real observado y el motivo y confirmar.
3. Volver a entrar como ciudadano y pulsar **Consultar peso confirmado**, después **Confirmar y registrar**. El sistema acredita puntos y marca la lectura como consumida.
4. El peso solo puede ser confirmado por un operador, se vincula al ciudadano, material y punto, tiene una vigencia de 30 minutos y no se puede reutilizar. El error `CONFIRMACION_REQUERIDA` es correcto si no existe lectura válida; la interfaz ahora explica los pasos para obtenerla.

### Base de datos preexistente
El esquema crea las nuevas tablas `solicitud_peso` y `acceso_fallido` automáticamente al iniciar, sin eliminar registros anteriores. Los cambios a nombres de cuentas de demostración en `db.py` solo se aplican a **bases nuevas**. No borre `var/ecocanje.sqlite3` si necesita conservar depósitos, lotes u órdenes existentes.

### Pruebas del ajuste
Desde la carpeta raíz del proyecto:

```bash
python -m unittest tests.test_ajustes tests.test_flujos -v
```

Las 12 pruebas automatizadas validan creación de cuenta, credenciales, bloqueo por intentos, solicitudes de pesaje y los tres flujos originales. Una vez cambiado el código, hay que **volver a ejecutar y actualizar la Fase 4**, no reutilizar automáticamente las capturas o resultados anteriores.

### Identidad visual
La interfaz utiliza una paleta verde, blanco y tonos suaves asociada con sostenibilidad y reciclaje, y paneles adaptables para pantallas pequeñas. Si existe una imagen de referencia exacta de la identidad que se desea copiar, todavía hay que cotejarla con esta versión.


### Acceso del operador (personalizado)
El operador de demostración (id 2, rol OPERADOR) usa el correo `luispreciado@ecocanje.com`. La contraseña se entrega directamente al propietario del proyecto y solo se almacena su hash PBKDF2 en el código/SQLite. En una base anterior con `operador@ecocanje.test`, el inicio del servidor actualiza esa cuenta **una sola vez**, sin borrar depósitos ni lotes. En otras bases personalizadas no se modifican credenciales. Cambia la contraseña antes de publicar el sistema.
