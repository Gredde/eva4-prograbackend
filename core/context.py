from .permissions import role, ADMIN, SUPERVISOR

def role_context(request):
    name = role(request.user)
    return {'rol': name, 'es_admin': name == ADMIN, 'es_gestor': name in (ADMIN, SUPERVISOR)}
