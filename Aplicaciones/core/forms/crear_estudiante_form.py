from django import forms
from django.core.exceptions import ValidationError
from datetime import date, timedelta

class CrearEstudianteForm(forms.Form):
    nombre = forms.CharField(max_length=50)
    segundo_nombre = forms.CharField(max_length=50, required=False)
    apellido = forms.CharField(max_length=50)
    segundo_apellido = forms.CharField(max_length=50, required=False)
    email = forms.EmailField()
    cedula = forms.CharField(max_length=10)
    telefono = forms.CharField(required=False)
    fecha_nacimiento = forms.DateField(required=False)
    contacto_emergencia = forms.CharField(required=False)
    telefono_emergencia = forms.CharField(required=False)

    def clean_cedula(self):
        cedula = self.cleaned_data['cedula']
        if not cedula.isdigit():
            raise ValidationError("La cédula debe contener solo números.")
        if len(cedula) < 10:
            raise ValidationError("La cédula debe tener al menos 8 dígitos.")
        return cedula

    def clean_fecha_nacimiento(self):
        fecha = self.cleaned_data.get('fecha_nacimiento')
        if fecha:
            edad = (date.today() - fecha).days // 365
            if edad < 4:
                raise ValidationError("El estudiante debe tener al menos 4 años.")
        return fecha
