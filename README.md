# FerrePOS - EVA4

para esta evaluacion desarrolle un sistema web de ventas e inventario para una ferreteria. la idea es registrar los productos, controlar el stock y realizar ventas desde el mismo sistema.

trabaje con python y django para el backend, sqlite para la base de datos, bootstrap 5 para el diseno de la interfaz y javascript para la parte interactiva. para los graficos elegi chart.js y para la api, django rest framework.

como funcionalidad adicional elegi la importacion de productos desde excel mediante openpyxl.

## instalacion

para trabajar en local instale python 3.12 y abri el proyecto en visual studio code. desde powershell ejecute los siguientes comandos:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

deje las migraciones incluidas en el proyecto. una vez iniciado el servidor puedo acceder desde http://127.0.0.1:8000/.

en linux puedo crear el entorno con `python3.12 -m venv .venv` y ejecutar los comandos con `.venv/bin/python`.

## usuarios de prueba

cree tres cuentas para comprobar los distintos permisos que solicita la evaluacion.

| usuario | rol | contrasena del hosting |
|---|---|---|
| admin_demo | administrador | demo1 |
| supervisor_demo | supervisor | demo2 |
| vendedor_demo | vendedor | demo3 |

en local la contrasena inicial de las tres cuentas es `FerreDemo2026!`. para generar estos usuarios ejecuto `seed_demo` con el modo de desarrollo activo.

## funcionamiento

- productos: registro, consulta, modificacion y eliminacion de productos, categorias y proveedores.
- inventario: control de entradas y salidas de stock.
- ventas: defini tres estados, pendiente, completada y anulada. valide que la cantidad vendida no supere el stock disponible y que al anular una venta completada se devuelva el stock una sola vez.
- usuarios: asigne permisos segun el rol y agregue la opcion de editar el perfil y cambiar la contrasena.
- dashboard: cuatro indicadores, un grafico de los ultimos siete dias y las ventas recientes.
- reportes: filtros por estado, medio de pago y fechas, con exportacion a csv.
- historial: registro del usuario, la accion, la descripcion y la fecha de cada operacion relevante.
- excel: carga de productos mediante una plantilla.

## archivos principales

| archivo | funcion |
|---|---|
| `config/settings.py` | configuracion de django y base de datos |
| `core/models.py` | siete modelos relacionados |
| `core/forms.py` | formularios y validaciones |
| `core/views.py` | vistas y consultas |
| `core/services.py` | ventas, stock e historial |
| `core/permissions.py` | permisos segun el rol |
| `core/api.py` | api de productos |
| `templates/` y `static/` | interfaz del sistema |

## api rest

desarrolle la api con django rest framework para consultar productos mediante get y registrar nuevos mediante post. ambos metodos trabajan con la misma base de datos, por ende los productos registrados desde la api aparecen tambien en el sistema.

deje los ejemplos de las peticiones y sus permisos en `API.md`.

## pruebas

para comprobar la configuracion de django y el funcionamiento del codigo ejecute:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

## hosting

publique el proyecto en pythonanywhere pues me permite mantener sqlite y trabajar con django sin tener que configurar un servidor desde cero.

prepare un entorno virtual con python 3.12, instale las dependencias y configure wsgi junto con las variables `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` y `DJANGO_SSL_REDIRECT=0`.

ademas de eso, genere las tablas mediante las migraciones y recopile los archivos estaticos con `collectstatic --noinput`. por ultimo, recargue la aplicacion para comprobar su funcionamiento en internet.

## uso de inteligencia artificial

me apoye en chatgpt para generar ciertas partes del codigo y revisar el codigo del sistema, incluyendo funciones como la confirmacion y anulacion de ventas, el ajuste de stock y la importacion de productos desde excel. tambien me ayudo a preparar los datos de prueba, como productos, precios, existencias y usuarios, ademas de los testeos automatizados. para el despliegue en pythonanywhere segui las indicaciones de la bash console sobre la configuracion del servidor y las comprobaciones del sistema.
