# Evidencia reproducible

- `transcripcion_http.json` conserva 23 solicitudes reales (método, ruta, cuerpo cuando aplica, tiempo local y respuesta de la API). Se generó sobre una base temporal limpia.
- `resultado_pruebas.txt` conserva el resultado real de la suite de integración.
- La secuencia demuestra el depósito acreditado en 11 puntos, el lote retornado con 4 kg, la venta conciliada de 2.75 kg y el remanente de 1.25 kg.
- Las capturas de navegador no se generaron en el entorno de entrega. Para obtenerlas, sigue el guion de ejecución o lanza el script opcional `tests/evidencia_navegador.py` donde Chromium pueda iniciarse. La evidencia HTTP adjunta no se presenta como una prueba visual.
