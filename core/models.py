from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Proveedor(models.Model):
    nombre = models.CharField(max_length=150)
    rut = models.CharField(max_length=15, unique=True)
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

class Producto(models.Model):
    codigo = models.CharField('Código de barras / SKU', max_length=64, unique=True)
    nombre = models.CharField(max_length=160)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT)
    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, null=True, blank=True)
    precio = models.DecimalField(max_digits=12, decimal_places=0, validators=[MinValueValidator(1)])
    costo = models.DecimalField(max_digits=12, decimal_places=0, validators=[MinValueValidator(0)])
    stock = models.PositiveIntegerField(default=0)
    stock_minimo = models.PositiveIntegerField(default=5)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['nombre', 'id']
        constraints = [models.CheckConstraint(condition=Q(precio__gt=0) & Q(costo__gte=0) & Q(stock__gte=0), name='producto_valores_validos')]

    def __str__(self):
        return f'{self.codigo} - {self.nombre}'

    @property
    def stock_bajo(self):
        return self.stock <= self.stock_minimo

class Venta(models.Model):

    class Estado(models.TextChoices):
        PENDIENTE = ('PENDIENTE', 'Pendiente')
        COMPLETADA = ('COMPLETADA', 'Completada')
        ANULADA = ('ANULADA', 'Anulada')

    class Pago(models.TextChoices):
        EFECTIVO = ('EFECTIVO', 'Efectivo')
        DEBITO = ('DEBITO', 'Débito')
        TRANSFERENCIA = ('TRANSFERENCIA', 'Transferencia')
    vendedor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ventas')
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    medio_pago = models.CharField(max_length=15, choices=Pago.choices)
    total = models.DecimalField(max_digits=15, decimal_places=0, default=0)
    motivo_anulacion = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ['-fecha', '-id']

    @property
    def folio(self):
        return f'V-{self.pk:06d}'

    def __str__(self):
        return self.folio

class DetalleVenta(models.Model):
    venta = models.ForeignKey(Venta, on_delete=models.PROTECT, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=0)
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['venta', 'producto'], name='detalle_producto_unico'), models.CheckConstraint(condition=Q(cantidad__gt=0), name='detalle_cantidad_positiva')]

    @property
    def subtotal(self):
        return self.cantidad * self.precio_unitario

class MovimientoStock(models.Model):

    class Tipo(models.TextChoices):
        ENTRADA = ('ENTRADA', 'Entrada')
        SALIDA = ('SALIDA', 'Salida')
        VENTA = ('VENTA', 'Venta')
        ANULACION = ('ANULACION', 'Anulación')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    fecha = models.DateTimeField(auto_now_add=True)
    referencia = models.CharField(max_length=250)
    venta = models.ForeignKey(Venta, on_delete=models.PROTECT, null=True, blank=True)

    class Meta:
        ordering = ['-fecha']
        constraints = [models.CheckConstraint(condition=Q(cantidad__gt=0), name='movimiento_cantidad_positiva')]

class HistorialOperacion(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    accion = models.CharField(max_length=80)
    descripcion = models.CharField(max_length=300)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha']
