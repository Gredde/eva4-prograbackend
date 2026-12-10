from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from .models import Producto, Venta, DetalleVenta, MovimientoStock, HistorialOperacion

def audit(user, action, description):
    HistorialOperacion.objects.create(usuario=user, accion=action, descripcion=str(description)[:300])

@transaction.atomic
def crear_venta(user, items, pago, confirmar=False):
    if pago not in Venta.Pago.values or not items:
        raise ValidationError('Selecciona productos y un medio de pago válido.')
    if not isinstance(items, dict) or len(items) > 200:
        raise ValidationError('Carrito inválido.')
    # guarda el precio de cada producto al crear la venta
    venta = Venta.objects.create(vendedor=user, medio_pago=pago)
    total = 0
    for pk, qty in sorted(items.items()):
        if type(qty) is not int or not 1 <= qty <= 1000000:
            raise ValidationError('Cantidad inválida.')
        p = Producto.objects.select_for_update().filter(pk=pk, activo=True).first()
        if not p or p.stock < qty:
            raise ValidationError('Producto no disponible o stock insuficiente.')
        DetalleVenta.objects.create(venta=venta, producto=p, cantidad=qty, precio_unitario=p.precio, costo_unitario=p.costo)
        total += p.precio * qty
    venta.total = total
    venta.save(update_fields=['total'])
    audit(user, 'CREAR_VENTA', venta.folio)
    if confirmar:
        confirmar_venta(user, venta.pk)
    venta.refresh_from_db()
    return venta

@transaction.atomic
def confirmar_venta(user, pk):
    # cambia el estado una sola vez y descuenta el stock en la misma transacción
    changed = Venta.objects.filter(pk=pk, estado=Venta.Estado.PENDIENTE).update(estado=Venta.Estado.COMPLETADA)
    if changed != 1:
        raise ValidationError('Solo se pueden confirmar ventas pendientes.')
    venta = Venta.objects.get(pk=pk)
    for d in venta.detalles.order_by('producto_id'):
        updated = Producto.objects.filter(pk=d.producto_id, activo=True, stock__gte=d.cantidad).update(stock=F('stock') - d.cantidad)
        if updated != 1:
            raise ValidationError(f'Stock insuficiente o producto inactivo: {d.producto}.')
        MovimientoStock.objects.create(producto=d.producto, usuario=user, tipo=MovimientoStock.Tipo.VENTA, cantidad=d.cantidad, referencia=venta.folio, venta=venta)
    audit(user, 'CONFIRMAR_VENTA', venta.folio)
    return venta

@transaction.atomic
def anular_venta(user, pk, motivo):
    motivo = motivo.strip()
    if not motivo or len(motivo) > 250:
        raise ValidationError('Indica un motivo de hasta 250 caracteres.')
    venta = Venta.objects.select_for_update().get(pk=pk)
    previous = venta.estado
    if previous == Venta.Estado.ANULADA or Venta.objects.filter(pk=pk, estado=previous).update(estado=Venta.Estado.ANULADA, motivo_anulacion=motivo) != 1:
        raise ValidationError('La venta ya fue anulada o cambió de estado.')
    # solo devuelve stock si la venta estaba completada
    if previous == Venta.Estado.COMPLETADA:
        for d in venta.detalles.order_by('producto_id'):
            Producto.objects.filter(pk=d.producto_id).update(stock=F('stock') + d.cantidad)
            MovimientoStock.objects.create(producto=d.producto, usuario=user, tipo=MovimientoStock.Tipo.ANULACION, cantidad=d.cantidad, referencia=venta.folio, venta=venta)
    audit(user, 'ANULAR_VENTA', f'{venta.folio}: {motivo}')

@transaction.atomic
def ajustar_stock(user, producto, tipo, cantidad, referencia):
    if tipo not in (MovimientoStock.Tipo.ENTRADA, MovimientoStock.Tipo.SALIDA) or cantidad <= 0:
        raise ValidationError('Movimiento inválido.')
    qs = Producto.objects.filter(pk=producto.pk, activo=True)
    if tipo == MovimientoStock.Tipo.SALIDA:
        qs = qs.filter(stock__gte=cantidad)
    delta = cantidad if tipo == MovimientoStock.Tipo.ENTRADA else -cantidad
    if qs.update(stock=F('stock') + delta) != 1:
        raise ValidationError('Stock insuficiente o producto inactivo.')
    MovimientoStock.objects.create(producto=producto, usuario=user, tipo=tipo, cantidad=cantidad, referencia=referencia)
    audit(user, 'AJUSTAR_STOCK', f'{producto.codigo}: {tipo} {cantidad}')
