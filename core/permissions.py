from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
ADMIN = 'Administrador'
SUPERVISOR = 'Supervisor'
VENDEDOR = 'Vendedor'
ROLES = (ADMIN, SUPERVISOR, VENDEDOR)

def role(user):
    if not user.is_authenticated:
        return ''
    if user.is_superuser:
        return ADMIN
    names = set(user.groups.values_list('name', flat=True))
    return next((r for r in ROLES if r in names), '')

def roles_required(*allowed):

    def decorator(fn):

        @login_required
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if role(request.user) not in allowed:
                raise PermissionDenied('No tienes permiso para realizar esta acción.')
            return fn(request, *args, **kwargs)
        return wrapped
    return decorator
