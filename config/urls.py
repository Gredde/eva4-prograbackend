from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth
urlpatterns = [path('admin/', admin.site.urls), path('login/', auth.LoginView.as_view(), name='login'), path('logout/', auth.LogoutView.as_view(), name='logout'), path('perfil/contrasena/', auth.PasswordChangeView.as_view(template_name='registration/password_change_form.html', success_url='/perfil/'), name='password_change'), path('api-auth/', include('rest_framework.urls')), path('', include('core.urls'))]
