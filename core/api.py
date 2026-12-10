from django.db import transaction
from rest_framework import generics, serializers, permissions
from .models import Producto
from .permissions import role, ADMIN, ROLES
from .services import audit

class ProductoSerializer(serializers.ModelSerializer):

    class Meta:
        model = Producto
        fields = ['id', 'codigo', 'nombre', 'categoria', 'proveedor', 'precio', 'costo', 'stock', 'stock_minimo', 'activo']
        read_only_fields = ['id', 'stock']

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        if request and role(request.user) != ADMIN:
            fields.pop('costo', None)
        return fields

class ProductoPermission(permissions.BasePermission):

    def has_permission(self, request, view):
        current = role(request.user)
        return current in ROLES if request.method in permissions.SAFE_METHODS else current == ADMIN

class ProductoAPI(generics.ListCreateAPIView):
    queryset = Producto.objects.all()
    serializer_class = ProductoSerializer
    permission_classes = [ProductoPermission]

    @transaction.atomic
    def perform_create(self, serializer):
        obj = serializer.save()
        audit(self.request.user, 'API_CREAR_PRODUCTO', obj.codigo)
