import csv
import json
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Q, F, Sum
from django.db.models.deletion import ProtectedError
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from openpyxl import load_workbook, Workbook
from .models import Categoria, Proveedor, Producto, Venta, MovimientoStock, HistorialOperacion
from .forms import CategoriaForm, ProveedorForm, ProductoForm, MovimientoForm, PerfilForm, AltaUsuarioForm, ImportarForm
from .permissions import role, roles_required, ADMIN, SUPERVISOR, VENDEDOR, ROLES
from .services import audit, crear_venta, confirmar_venta, anular_venta, ajustar_stock

def page(request, queryset):
    return Paginator(queryset, 15).get_page(request.GET.get('page'))

def paged(request, queryset, template, **extra):
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, template, {'pagina': page(request, queryset), 'params': params.urlencode(), **extra})

def sales_for(user):
    qs = Venta.objects.select_related('vendedor')
    return qs if role(user) in (ADMIN, SUPERVISOR) else qs.filter(vendedor=user)

@roles_required(*ROLES)
def dashboard(request):
    today = timezone.localdate()
    sales = sales_for(request.user).filter(estado=Venta.Estado.COMPLETADA)
    daily = sales.filter(fecha__date=today)
    weekly = sales.filter(fecha__date__gte=today - timedelta(days=6)).annotate(dia=TruncDate('fecha')).values('dia').annotate(total=Sum('total')).order_by('dia')
    by_date = {str(x['dia']): int(x['total']) for x in weekly}
    dates = [today - timedelta(days=i) for i in range(6, -1, -1)]
    stats = [('Ventas de hoy', daily.count()), ('Total de hoy', f"${int(daily.aggregate(s=Sum('total'))['s'] or 0):,}".replace(',', '.')), ('Productos activos', Producto.objects.filter(activo=True).count()), ('Stock bajo', Producto.objects.filter(activo=True, stock__lte=F('stock_minimo')).count())]
    return render(request, 'core/dashboard.html', {'stats': stats, 'labels': [d.strftime('%d/%m') for d in dates], 'values': [by_date.get(str(d), 0) for d in dates], 'recientes': sales_for(request.user)[:8]})

@roles_required(*ROLES)
def productos(request):
    qs = Producto.objects.select_related('categoria', 'proveedor')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(nombre__icontains=q) | Q(codigo__icontains=q))
    cat = request.GET.get('categoria', '')
    if cat.isdigit():
        qs = qs.filter(categoria_id=cat)
    stock = request.GET.get('stock', '')
    if stock == 'bajo':
        qs = qs.filter(stock__lte=F('stock_minimo'))
    elif stock == 'agotado':
        qs = qs.filter(stock=0)
    elif stock == 'disponible':
        qs = qs.filter(stock__gt=0)
    return paged(request, qs, 'core/productos.html', categorias=Categoria.objects.all())
CATALOG = {'categorias': (Categoria, CategoriaForm, 'Categorías'), 'proveedores': (Proveedor, ProveedorForm, 'Proveedores'), 'productos': (Producto, ProductoForm, 'Productos')}

@roles_required(ADMIN, SUPERVISOR)
def catalogo(request, tipo):
    if tipo not in ('categorias', 'proveedores'):
        return redirect('productos')
    model, _, title = CATALOG[tipo]
    qs = model.objects.all()
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(nombre__icontains=q)
    return paged(request, qs, 'core/catalogo.html', tipo=tipo, titulo=title)

@roles_required(ADMIN)
def editar_catalogo(request, tipo, pk=None):
    if tipo not in CATALOG:
        return redirect('productos')
    model, form_class, title = CATALOG[tipo]
    obj = get_object_or_404(model, pk=pk) if pk else None
    form = form_class(request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save(commit=False)
                if pk and tipo == 'productos':
                    saved.save(update_fields=form.Meta.fields)
                else:
                    saved.save()
                audit(request.user, 'MODIFICAR' if pk else 'CREAR', f'{title}: {saved}')
            messages.success(request, 'Registro guardado.')
            return redirect('productos') if tipo == 'productos' else redirect('catalogo', tipo=tipo)
        except IntegrityError:
            form.add_error(None, 'El registro ya existe o contiene datos duplicados.')
    return render(request, 'core/form.html', {'form': form, 'titulo': f"{('Editar' if pk else 'Crear')} — {title}", 'volver': 'productos' if tipo == 'productos' else None, 'tipo': tipo})

@roles_required(ADMIN)
def eliminar_catalogo(request, tipo, pk):
    if tipo not in CATALOG:
        return redirect('productos')
    model, _, title = CATALOG[tipo]
    obj = get_object_or_404(model, pk=pk)
    if request.method == 'POST':
        try:
            with transaction.atomic():
                label = str(obj)
                obj.delete()
                audit(request.user, 'ELIMINAR', f'{title}: {label}')
            messages.success(request, 'Registro eliminado.')
        except ProtectedError:
            messages.error(request, 'No se puede eliminar porque tiene registros asociados.')
        return redirect('productos') if tipo == 'productos' else redirect('catalogo', tipo=tipo)
    return render(request, 'core/confirmar.html', {'obj': obj, 'tipo': tipo})

@roles_required(ADMIN, SUPERVISOR)
def inventario(request):
    form = MovimientoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            ajustar_stock(request.user, **form.cleaned_data)
            messages.success(request, 'Movimiento registrado.')
            return redirect('inventario')
        except ValidationError as e:
            form.add_error(None, e)
    qs = MovimientoStock.objects.select_related('producto', 'usuario')
    return paged(request, qs, 'core/inventario.html', form=form)

@roles_required(*ROLES)
def pos(request):
    if request.method == 'POST':
        try:
            raw = json.loads(request.POST.get('carrito', '{}'))
            if not isinstance(raw, dict):
                raise ValueError()
            items = {int(k): v for k, v in raw.items()}
            if len(items) != len(raw) or any((k <= 0 for k in items)):
                raise ValueError()
            venta = crear_venta(request.user, items, request.POST.get('pago'), request.POST.get('accion') == 'confirmar')
            messages.success(request, f'{venta.folio} registrada.')
            return redirect('venta_detalle', pk=venta.pk)
        except (ValidationError, ValueError, TypeError, IntegrityError) as e:
            messages.error(request, '; '.join(e.messages) if isinstance(e, ValidationError) else 'No se pudo procesar la venta. Revisa el carrito.')
    catalog = list(Producto.objects.filter(activo=True, stock__gt=0).values('id', 'codigo', 'nombre', 'precio', 'stock'))
    for p in catalog:
        p['precio'] = int(p['precio'])
    return render(request, 'core/pos.html', {'catalog': catalog, 'pagos': Venta.Pago.choices})

def filter_sales(request):
    qs = sales_for(request.user)
    estado = request.GET.get('estado', '')
    pago = request.GET.get('pago', '')
    if estado in Venta.Estado.values:
        qs = qs.filter(estado=estado)
    if pago in Venta.Pago.values:
        qs = qs.filter(medio_pago=pago)
    from django.utils.dateparse import parse_date
    for name, lookup in [('desde', 'fecha__date__gte'), ('hasta', 'fecha__date__lte')]:
        try:
            value = parse_date(request.GET.get(name, ''))
        except ValueError:
            value = None
        if value:
            qs = qs.filter(**{lookup: value})
    return qs

@roles_required(*ROLES)
def ventas(request):
    return paged(request, filter_sales(request), 'core/ventas.html', estados=Venta.Estado.choices, pagos=Venta.Pago.choices)

@roles_required(*ROLES)
def venta_detalle(request, pk):
    venta = get_object_or_404(sales_for(request.user), pk=pk)
    return render(request, 'core/venta_detalle.html', {'venta': venta})

@require_POST
@roles_required(*ROLES)
def venta_confirmar(request, pk):
    get_object_or_404(sales_for(request.user), pk=pk)
    try:
        confirmar_venta(request.user, pk)
        messages.success(request, 'Venta completada.')
    except ValidationError as e:
        messages.error(request, '; '.join(e.messages))
    return redirect('venta_detalle', pk=pk)

@require_POST
@roles_required(ADMIN, SUPERVISOR)
def venta_anular(request, pk):
    get_object_or_404(Venta, pk=pk)
    try:
        anular_venta(request.user, pk, request.POST.get('motivo', ''))
        messages.success(request, 'Venta anulada.')
    except ValidationError as e:
        messages.error(request, '; '.join(e.messages))
    return redirect('venta_detalle', pk=pk)

@roles_required(ADMIN, SUPERVISOR)
def reportes(request):
    qs = filter_sales(request)
    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="ventas.csv"'
        response.write('\ufeff')
        w = csv.writer(response, delimiter=';')
        w.writerow(['Folio', 'Fecha', 'Vendedor', 'Estado', 'Pago', 'Total CLP'])

        def safe(s):
            s = str(s)
            return "'" + s if s.startswith(('=', '+', '-', '@', '\t', '\r')) else s
        for v in qs.iterator():
            w.writerow([v.folio, timezone.localtime(v.fecha).strftime('%Y-%m-%d %H:%M'), safe(v.vendedor.username), v.get_estado_display(), v.get_medio_pago_display(), v.total])
        return response
    params = request.GET.copy()
    params.pop('export', None)
    completed = qs.filter(estado=Venta.Estado.COMPLETADA)
    total = completed.aggregate(s=Sum('total'))['s'] or 0
    return paged(request, qs, 'core/reportes.html', estados=Venta.Estado.choices, pagos=Venta.Pago.choices, total=total, cantidad=completed.count(), export_params=params.urlencode())

@roles_required(ADMIN)
def historial(request):
    return paged(request, HistorialOperacion.objects.select_related('usuario'), 'core/historial.html')

@login_required
def perfil(request):
    form = PerfilForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            form.save()
            audit(request.user, 'EDITAR_PERFIL', request.user.username)
        messages.success(request, 'Perfil actualizado.')
        return redirect('perfil')
    return render(request, 'core/perfil.html', {'form': form})

@roles_required(ADMIN)
def usuarios(request):
    form = AltaUsuarioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            u = form.save()
            u.groups.set([Group.objects.get_or_create(name=form.cleaned_data['rol'])[0]])
            audit(request.user, 'CREAR_USUARIO', u.username)
        messages.success(request, 'Usuario creado.')
        return redirect('usuarios')
    return paged(request, get_user_model().objects.prefetch_related('groups').order_by('username'), 'core/usuarios.html', form=form)

@roles_required(ADMIN)
def plantilla(request):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Productos'
    ws.append(['codigo', 'nombre', 'categoria', 'precio', 'costo', 'stock_minimo'])
    ws.append(['EJ-001', 'Producto de ejemplo', 'Herramientas', 3990, 2000, 5])
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="plantilla_productos.xlsx"'
    wb.save(response)
    return response

@roles_required(ADMIN)
def importar(request):
    form = ImportarForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        wb = None
        try:
            wb = load_workbook(form.cleaned_data['archivo'], read_only=True, data_only=True)
            rows = wb.active.iter_rows(values_only=True)
            if tuple(next(rows, ())) != ('codigo', 'nombre', 'categoria', 'precio', 'costo', 'stock_minimo'):
                raise ValueError('Encabezados incorrectos. Usa la plantilla.')
            count = 0
            with transaction.atomic():
                for n, row in enumerate(rows, 2):
                    if n > 1001:
                        raise ValueError('Máximo 1000 filas por archivo.')
                    if not any((v is not None for v in row)):
                        continue
                    if len(row) != 6 or any((v is None for v in row)):
                        raise ValueError(f'Fila {n}: faltan datos.')
                    codigo, nombre, categoria, precio, costo, minimo = row
                    if len(str(categoria).strip()) > 100 or not str(categoria).strip():
                        raise ValueError(f'Fila {n}: categoría inválida.')
                    cat, _ = Categoria.objects.get_or_create(nombre=str(categoria).strip())
                    p = Producto(codigo=str(codigo).strip(), nombre=str(nombre).strip(), categoria=cat, precio=precio, costo=costo, stock_minimo=minimo)
                    p.full_clean()
                    p.save()
                    count += 1
                if not count:
                    raise ValueError('No hay productos para importar.')
                audit(request.user, 'IMPORTAR_PRODUCTOS', f'{count} productos')
            messages.success(request, f'{count} productos importados. Registra su stock en Inventario.')
            return redirect('productos')
        except Exception as e:
            form.add_error(None, str(e)[:400] if isinstance(e, (ValidationError, ValueError, IntegrityError)) else 'No se pudo leer el archivo Excel.')
        finally:
            if wb:
                wb.close()
    return render(request, 'core/importar.html', {'form': form})
