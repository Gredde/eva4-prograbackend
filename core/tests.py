from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.urls import reverse
from .models import Categoria, Producto, Venta, MovimientoStock, HistorialOperacion
from .services import crear_venta, confirmar_venta, anular_venta, ajustar_stock
from .permissions import ADMIN, SUPERVISOR, VENDEDOR

class FerrePOSTests(TestCase):

    def setUp(self):
        self.users = {}
        for name in (ADMIN, SUPERVISOR, VENDEDOR):
            u = get_user_model().objects.create_user(username=name, password='TestFerre2026!')
            u.groups.add(Group.objects.create(name=name))
            self.users[name] = u
        self.cat = Categoria.objects.create(nombre='Herramientas')
        self.p = Producto.objects.create(codigo='TEST1', nombre='Martillo', categoria=self.cat, precio=5000, costo=2000, stock=10)

    def test_venta_y_anulacion(self):
        v = crear_venta(self.users[VENDEDOR], {self.p.pk: 3}, 'DEBITO', True)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 7)
        self.assertEqual(v.total, 15000)
        anular_venta(self.users[ADMIN], v.pk, 'Error de prueba')
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 10)
        with self.assertRaises(ValidationError):
            anular_venta(self.users[ADMIN], v.pk, 'Repetida')
        self.assertEqual(MovimientoStock.objects.count(), 2)

    def test_stock_insuficiente_rollback(self):
        with self.assertRaises(ValidationError):
            crear_venta(self.users[VENDEDOR], {self.p.pk: 11}, 'EFECTIVO', True)
        self.assertEqual(Venta.objects.count(), 0)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 10)

    def test_pendiente_y_precio_historico(self):
        v = crear_venta(self.users[VENDEDOR], {self.p.pk: 2}, 'TRANSFERENCIA')
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 10)
        Producto.objects.filter(pk=self.p.pk).update(precio=8000)
        confirmar_venta(self.users[VENDEDOR], v.pk)
        v.refresh_from_db()
        self.assertEqual(v.total, 10000)
        with self.assertRaises(ValidationError):
            confirmar_venta(self.users[VENDEDOR], v.pk)

    def test_roles_web_api(self):
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)
        self.client.force_login(self.users[VENDEDOR])
        self.assertEqual(self.client.get(reverse('productos')).status_code, 200)
        self.assertEqual(self.client.get(reverse('historial')).status_code, 403)
        self.assertEqual(self.client.get(reverse('crear_catalogo', args=['productos'])).status_code, 403)
        self.assertEqual(self.client.post(reverse('api_productos'), {}).status_code, 403)
        r = self.client.get(reverse('api_productos'))
        self.assertEqual(r.status_code, 200)
        self.assertNotIn('costo', r.json()['results'][0])
        self.client.force_login(self.users[ADMIN])
        r = self.client.post(reverse('api_productos'), {'codigo': 'API1', 'nombre': 'Nuevo', 'categoria': self.cat.pk, 'precio': 2000, 'costo': 1000}, content_type='application/json')
        self.assertEqual(r.status_code, 201, r.content)
        self.assertTrue(Producto.objects.filter(codigo='API1').exists())

    def test_paginas_admin(self):
        self.client.force_login(self.users[ADMIN])
        for name, args in [('dashboard', []), ('pos', []), ('productos', []), ('catalogo', ['categorias']), ('inventario', []), ('reportes', []), ('historial', []), ('perfil', []), ('usuarios', []), ('importar', [])]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200)

    def test_venta_ajena(self):
        v = crear_venta(self.users[ADMIN], {self.p.pk: 1}, 'DEBITO')
        self.client.force_login(self.users[VENDEDOR])
        self.assertEqual(self.client.get(reverse('venta_detalle', args=[v.pk])).status_code, 404)

    def test_filtros_y_exportacion(self):
        v = crear_venta(self.users[ADMIN], {self.p.pk: 1}, 'DEBITO', True)
        otra = crear_venta(self.users[ADMIN], {self.p.pk: 1}, 'EFECTIVO')
        self.client.force_login(self.users[ADMIN])
        params = {'estado': 'COMPLETADA', 'pago': 'DEBITO'}
        r = self.client.get(reverse('reportes'), params)
        self.assertContains(r, v.folio)
        self.assertNotContains(r, otra.folio)
        r = self.client.get(reverse('reportes'), {**params, 'export': 'csv'})
        self.assertIn(v.folio, r.content.decode())
        self.assertNotIn(otra.folio, r.content.decode())

    def test_importacion_excel(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook
        self.client.force_login(self.users[ADMIN])
        wb = Workbook()
        wb.active.append(['codigo', 'nombre', 'categoria', 'precio', 'costo', 'stock_minimo'])
        wb.active.append(['XLS1', 'Alicate', 'Herramientas', 5000, 2000, 3])
        archivo = BytesIO()
        wb.save(archivo)
        datos = SimpleUploadedFile('productos.xlsx', archivo.getvalue())
        r = self.client.post(reverse('importar'), {'archivo': datos})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Producto.objects.filter(codigo='XLS1', stock=0).exists())

    def test_api_codigo_duplicado(self):
        self.client.force_login(self.users[ADMIN])
        datos = {'codigo': self.p.codigo, 'nombre': 'Duplicado', 'categoria': self.cat.pk, 'precio': 1000, 'costo': 500}
        r = self.client.post(reverse('api_productos'), datos, content_type='application/json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Producto.objects.filter(codigo=self.p.codigo).count(), 1)
