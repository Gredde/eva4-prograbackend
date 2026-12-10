from django.contrib import admin
from .models import Categoria, Proveedor, Producto, Venta, DetalleVenta, MovimientoStock, HistorialOperacion
for model in (Categoria, Proveedor, Producto, Venta, DetalleVenta, MovimientoStock, HistorialOperacion):

    class ReadOnlyAdmin(admin.ModelAdmin):

        def has_add_permission(self, request):
            return False

        def has_change_permission(self, request, obj=None):
            return False

        def has_delete_permission(self, request, obj=None):
            return False
    admin.site.register(model, ReadOnlyAdmin)
