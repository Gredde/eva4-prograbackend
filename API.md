# API REST - EVA4

desarrolle la api en `core/api.py` con django rest framework. para probarla ingreso al sistema y abro `/api/productos/` desde el navegador.

## consulta de productos (get)

`GET /api/productos/`

permite consultar los productos en formato json con paginacion de 20 registros. los tres roles tienen acceso a la consulta, pero solo el administrador puede ver el costo.

## registro de productos (post)

`POST /api/productos/`

solo el administrador puede registrar productos desde la api. el stock inicial es cero, pues las entradas las registro desde inventario.

este es un ejemplo del cuerpo de la peticion. el id de la categoria debe existir en la base de datos.

```json
{
  "codigo": "API-001",
  "nombre": "Alicate universal",
  "categoria": 1,
  "precio": 6990,
  "costo": 3500,
  "stock_minimo": 5,
  "activo": true
}
```

## respuestas

| codigo | resultado |
|---|---|
| 200 | consulta correcta |
| 201 | producto registrado |
| 400 | datos incorrectos o duplicados |
| 403 | falta de sesion o permisos |

configure la autenticacion por sesion y la proteccion csrf para las peticiones post. los productos registrados aparecen tambien en el sistema pues la api comparte la misma base de datos.

no agregue put, patch ni delete, ya que el rf13 solicita get y post.
