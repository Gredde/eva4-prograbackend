from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from core.models import Categoria, Proveedor, Producto, Venta
from core.permissions import ROLES
from core.services import ajustar_stock, crear_venta

class Command(BaseCommand):
    help = 'Crea datos y cuentas de demostración local. No usar en producción.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Solo se permite con DEBUG activo.')
        users = {}
        for name, group in zip(['admin_demo', 'supervisor_demo', 'vendedor_demo'], ROLES):
            g, _ = Group.objects.get_or_create(name=group)
            u, created = get_user_model().objects.get_or_create(username=name, defaults={'first_name': group})
            if created:
                u.set_password('FerreDemo2026!')
                u.save()
                u.groups.add(g)
            users[name] = u
        admin = users['admin_demo']
        seller = users['vendedor_demo']
        prov, _ = Proveedor.objects.get_or_create(rut='DEMO-001', defaults={'nombre': 'Distribuidora de ejemplo'})
        data = [('780001', 'Broca HSS 6 mm', 'Brocas', 2490, 1200, 48), ('780002', 'Disco de corte 4 1/2', 'Discos', 1990, 950, 32), ('780003', 'Martillo carpintero', 'Herramientas', 8990, 4900, 12), ('780004', 'Destornillador Phillips', 'Herramientas', 3490, 1600, 25), ('780005', 'Broca madera 8 mm', 'Brocas', 2790, 1350, 18), ('780006', 'Disco de desbaste', 'Discos', 3290, 1700, 15), ('780007', 'Cinta métrica 5 m', 'Herramientas', 4990, 2200, 24), ('780008', 'Caja de tornillos', 'Tornillería', 5990, 3000, 30), ('780009', 'Punta PH2', 'Brocas', 990, 400, 3), ('780010', 'Llave ajustable', 'Herramientas', 7990, 4000, 8)]
        for code, name, category, price, cost, stock in data:
            cat, _ = Categoria.objects.get_or_create(nombre=category)
            p, created = Producto.objects.get_or_create(codigo=code, defaults={'nombre': name, 'categoria': cat, 'proveedor': prov, 'precio': price, 'costo': cost})
            if created:
                ajustar_stock(admin, p, 'ENTRADA', stock, 'Stock inicial de demostración')
        if not Venta.objects.exists():
            p = Producto.objects.get(codigo='780001')
            crear_venta(seller, {p.pk: 2}, 'DEBITO', True)
        self.stdout.write(self.style.SUCCESS('Datos de demostración listos.'))
