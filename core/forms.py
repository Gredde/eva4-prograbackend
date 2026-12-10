from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Categoria, Proveedor, Producto, MovimientoStock
from .permissions import ROLES

class CategoriaForm(forms.ModelForm):

    class Meta:
        model = Categoria
        fields = ['nombre', 'descripcion']

class ProveedorForm(forms.ModelForm):

    class Meta:
        model = Proveedor
        fields = ['nombre', 'rut', 'email', 'telefono']

class ProductoForm(forms.ModelForm):

    class Meta:
        model = Producto
        fields = ['codigo', 'nombre', 'categoria', 'proveedor', 'precio', 'costo', 'stock_minimo', 'activo']

    def clean_codigo(self):
        return self.cleaned_data['codigo'].strip()

class MovimientoForm(forms.Form):
    producto = forms.ModelChoiceField(queryset=Producto.objects.filter(activo=True))
    tipo = forms.ChoiceField(choices=[(MovimientoStock.Tipo.ENTRADA, 'Entrada'), (MovimientoStock.Tipo.SALIDA, 'Salida')])
    cantidad = forms.IntegerField(min_value=1, max_value=1000000)
    referencia = forms.CharField(max_length=250)

class PerfilForm(forms.ModelForm):

    class Meta:
        model = get_user_model()
        fields = ['first_name', 'last_name', 'email']

class AltaUsuarioForm(UserCreationForm):
    rol = forms.ChoiceField(choices=[(r, r) for r in ROLES])

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ['username', 'first_name', 'last_name', 'email', 'rol']

class ImportarForm(forms.Form):
    archivo = forms.FileField(help_text='Archivo .xlsx con las columnas indicadas en la plantilla.')

    def clean_archivo(self):
        f = self.cleaned_data['archivo']
        if not f.name.lower().endswith('.xlsx') or f.size > 2 * 1024 * 1024:
            raise forms.ValidationError('Se requiere un archivo .xlsx de hasta 2 MB.')
        return f
