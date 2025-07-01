
# archivo: forms.py
from django import forms

from django.core.exceptions import ValidationError
from datetime import date

class CrearEstudianteForm(forms.Form):
    nombre = forms.CharField(
        label="Nombre", max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    segundo_nombre = forms.CharField(
        label="Segundo nombre", max_length=50, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    apellido = forms.CharField(
        label="Apellido", max_length=30,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    segundo_apellido = forms.CharField(
        label="Segundo apellido", max_length=50, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    cedula = forms.CharField(
        label="Cédula", max_length=15,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    telefono = forms.CharField(
        label="Teléfono", max_length=15, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    fecha_nacimiento = forms.DateField(
        label="Fecha de nacimiento", required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    contacto_emergencia = forms.CharField(
        label="Contacto de emergencia", max_length=50, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    telefono_emergencia = forms.CharField(
        label="Teléfono de emergencia", max_length=15, required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    clase_id = forms.IntegerField(widget=forms.HiddenInput())

    password = forms.CharField(
        label="Nueva contraseña (opcional)",
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=False
    )

    # ---------- VALIDACIONES PERSONALIZADAS ---------- #

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not email:
            raise ValidationError("El correo electrónico es obligatorio.")
        # Otras validaciones como dominio específico, si deseas, puedes añadir aquí.
        return email

    def clean_cedula(self):
        cedula = self.cleaned_data.get('cedula')
        if not cedula:
            raise ValidationError("La cédula es obligatoria.")
        if not cedula.isdigit():
            raise ValidationError("La cédula debe contener solo números.")
        if len(cedula) < 8:
            raise ValidationError("La cédula debe tener al menos 8 dígitos.")
        return cedula

    def clean_fecha_nacimiento(self):
        fecha = self.cleaned_data.get('fecha_nacimiento')
        if fecha:
            edad = (date.today() - fecha).days // 365
            if edad < 4:
                raise ValidationError("El estudiante debe tener al menos 4 años.")
        return fecha