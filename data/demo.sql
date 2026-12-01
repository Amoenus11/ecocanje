INSERT INTO material VALUES (1,'PET','Plástico PET',1,500,100000),(2,'ALU','Aluminio',1,100,50000),(3,'VID','Vidrio',1,1000,150000),(4,'NAC','Material no aceptado',0,500,20000);
INSERT INTO tarifa VALUES (1,1,'2.5','ABAJO','2020-01-01',NULL),(2,2,'5','ABAJO','2020-01-01',NULL),(3,3,'1.2','ABAJO','2020-01-01',NULL);
INSERT INTO punto VALUES (1,'Estación Parque Omar'),(2,'Estación Ciudad del Saber');
INSERT INTO ubicacion VALUES (1,'Bodega principal'),(2,'Zona de clasificación'),(3,'Muelle de despacho');
INSERT INTO comprador VALUES (1,'Industrias Circulares (demo)'),(2,'Recuperadora del Istmo (demo)');
INSERT INTO procesadora VALUES (1,'EcoProcesos del Istmo (demo)');
INSERT INTO permiso VALUES ('CIUDADANO','DEPOSITAR'),('OPERADOR','CONFIRMAR_PESO'),('INVENTARIO','INVENTARIO'),('INVENTARIO','VENTAS'),('INVENTARIO','AUDITAR'),('SISTEMA','INVENTARIO'),('SISTEMA','VENTAS'),('SISTEMA','AUDITAR'),('SISTEMA','CORREGIR_LOTE'),('SISTEMA','CONFIGURAR');
