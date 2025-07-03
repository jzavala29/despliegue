from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages  # Importar mensajes
from django.contrib.auth.models import Group # Importar grupos
from Aplicaciones.core.forms.user_form import *  # Importar clase de registro
from ..models import * # Importar modelos
from ..decorators import admin_required

# VISTA PRINCIPAL PARA LISTAR ESTUDIANTES
@admin_required
def index(request):
    # Obtener todos los estudiantes excluyendo al usuario logueado
    estudiantes = Estudiantes.objects.exclude(fk_id_persona__fk_id_usuario=request.user) 
    return render(request, 'estudiante/index.html', {'estudiantes': estudiantes})

# VISTA PARA FORMULARIO ESTUDIANTE
@admin_required
def create_estudiante(request):
    formUsuario = UserCreateForm()
    formPersona = PersonaCreateForm()
    formEstudiante = EstudianteForm()
    return render(request, 'estudiante/Create.html',{
        'formUsuario': formUsuario,
        'formPersona': formPersona,
        'formEstudiante': formEstudiante,
    })

# METODO CREAR UN NUEVO ESTUDIANTE
@admin_required
def nuevo_estudiante(request):
    formUsuario = UserCreateForm(request.POST or None) # Instanciar el formulario de usuario
    formPersona = PersonaCreateForm(request.POST or None) # Instanciar el formulario de persona
    formEstudiante = EstudianteForm(request.POST or None) # Instanciar el formulario de estudiante
    if(request.method == 'POST'):
        cedula = request.POST.get('cedula', '').strip() # Obtener cedula del formulario
        cedula_existente = Personas.objects.filter(per_cedula=cedula).exists() # Verificar si existe la cedula
        if cedula_existente:
            formPersona.add_error('cedula', 'La cédula ya está registrada.') # Agregar error al formulario si la cedula ya existe
        if formUsuario.is_valid() and formPersona.is_valid() and formEstudiante.is_valid(): # Verificar si los formularios son validos
            try:
                nombre_grupo = 'Estudiantes' # Nombre del grupo
                grupo, created = Group.objects.get_or_create(name=nombre_grupo)
                usuario = formUsuario.save() # Guardar datos del User
                usuario.first_name = usuario.first_name.title()
                usuario.last_name = usuario.last_name.title()
                usuario.save() # Guardar el usuario con los cambios
                usuario.groups.add(grupo) # Agregar usuario al grupo
                # Datos para la tabla Personas
                persona = Personas.objects.create(
                    fk_id_usuario=usuario,
                    per_segundo_nombre=request.POST.get('per_segundo_nombre', '').title(),
                    per_segundo_apellido=request.POST.get('per_segundo_apellido', '').title(),
                    per_fecha_nacimiento=request.POST.get('per_fecha_nacimiento'),
                    per_cedula=request.POST.get('cedula'),
                    per_telefono=request.POST.get('per_telefono', ''),
                    user_creator=request.user, # Registra el Usuario que crea a los docentes
                    user_updater=request.user
                )
                # Campos de Estudiantes
                estudiante = Estudiantes.objects.create( # Crear registro de tabla Estudiantes
                    fk_id_persona=persona,  # Relacionar con la persona creada
                    est_contacto_emergencia =request.POST.get('contacto_emergencia', '').title(),
                    est_parentesco = request.POST.get('parentesco', ''),
                    est_telefono_emergencia = request.POST.get('telefono_emergencia', ''),
                    est_fotografia= request.FILES.get('fotografia') if 'fotografia' in request.FILES else None,
                )
                messages.success(request, 'Estudiante creado exitosamente.')
                return redirect('estudiante_index')
            except Exception as e:
                messages.error(request, f'Error al crear el estudiante: {str(e)}')
                # Si ocurre un error, se renderiza de nuevo el formulario con los datos ingresados
                return render(request, 'estudiante/Create.html', {
                    'formUsuario': formUsuario,
                    'formPersona': formPersona,
                    'formEstudiante': formEstudiante,
                })
    # Si el formulario no es válido, se renderiza de nuevo con los errores
    return render(request, 'estudiante/Create.html', {
        'formUsuario': formUsuario,
        'formPersona': formPersona,
        'formEstudiante': formEstudiante,
    })

# VISTA PARA EDITAR UN ESTUDIANTE
@admin_required
def edit_estudiante(request, id_estud):
    estudiante = get_object_or_404(Estudiantes,pk=id_estud) # Obtener el estudiante por su ID
    persona = estudiante.fk_id_persona # Obtener la persona asociada al estudiante
    usuario = persona.fk_id_usuario # Obtener el usuario asociado a la persona
    # Crear los formularios precargados
    formUsuario = UserCreateForm(instance=usuario)
    data_persona = {
        'per_segundo_nombre': persona.per_segundo_nombre,
        'per_segundo_apellido': persona.per_segundo_apellido,
        'per_fecha_nacimiento': persona.per_fecha_nacimiento.strftime('%Y-%m-%d') if persona.per_fecha_nacimiento else '',
        'cedula': persona.per_cedula,
        'per_telefono': persona.per_telefono,
    }
    formPersona = PersonaCreateForm(initial=data_persona)
    data_estudiante = {
        'est_contacto_emergencia': estudiante.est_contacto_emergencia,
        'est_parentesco': estudiante.est_parentesco,
        'est_telefono_emergencia': estudiante.est_telefono_emergencia,
    }
    formEstudiante = EstudianteForm(initial=data_estudiante)
    contexto = {
        'formUsuario': formUsuario,
        'formPersona': formPersona,
        'formEstudiante': formEstudiante,
        'estudiante': estudiante,
        'persona': persona,
    }
    return render(request,'estudiante/Edit.html', contexto) # Renderizar la plantilla de edición

# METODO PARA ACTUALIZAR UN ESTUDIANTE
@admin_required
def actualizar_estudiante(request):
    if request.method == 'POST':
        # Obtener el ID del estudiante desde el formulario
        estud_id = request.POST['estud_id']
        estudiante = get_object_or_404(Estudiantes, pk=estud_id)  # Obtener el estudiante por su ID
        persona = estudiante.fk_id_persona  # Obtener la persona asociada al administrador
        usuario = persona.fk_id_usuario  # Obtener el usuario asociado a la persona
        # Instanciar el formulario de usuario con los datos del POST
        formUsuario = UserUpdateForm(request.POST, instance=usuario)
        # Instanciar el formulario de persona con los datos del POST
        formPersona = PersonaCreateForm(request.POST)
        # Instanciar el formulario de estudiante con los datos del POST
        formEstudiante = EstudianteForm(request.POST)
        # Validar cédula única excluyendo la actual
        cedula = request.POST.get('cedula').strip()
        if Personas.objects.filter(per_cedula=cedula).exclude(pk=persona.pk).exists():
            formPersona.add_error('cedula', 'Ya existe un usuario con este número de cédula.')
       # Validar formularios completos
        if not formUsuario.is_valid() or not formPersona.is_valid() or not formEstudiante.is_valid():
            messages.error(request, 'Hay errores en el formulario. Por favor revisa los campos resaltados.')
            print("Hay errores en el formulario. Por favor revisa los campos resaltados.: ",formUsuario.errors)
            return render(request, 'estudiante/Edit.html', {
                'formUsuario': formUsuario,
                'formPersona': formPersona,
                'formEstudiante': formEstudiante,
                'estudiante': estudiante,
                'persona': persona,
            })
        try:
            # Actualizar usuario
            usuario = formUsuario.save(commit=False)
            usuario.first_name = usuario.first_name.title()
            usuario.last_name = usuario.last_name.title()
            nueva_contrasena = request.POST.get('password')
            usuario.is_active = True if request.POST.get('estado') == 'True' else False
            if nueva_contrasena:
                usuario.set_password(nueva_contrasena)
            usuario.save()
            # Obtener los datos para tabla Personas
            persona.per_segundo_nombre = formPersona.cleaned_data['per_segundo_nombre'].title()
            persona.per_segundo_apellido = formPersona.cleaned_data['per_segundo_apellido'].title()
            persona.per_fecha_nacimiento = formPersona.cleaned_data['per_fecha_nacimiento']
            persona.per_cedula = cedula
            persona.per_telefono = formPersona.cleaned_data['per_telefono']
            persona.user_updater = request.user # Actualliza el dato de User que hizo el cambio
            persona.save()    
            # Obtener los datos para tabla Estudiantes
            if 'fotografia' in request.FILES:
                estudiante.est_fotografia = request.FILES['fotografia']
            estudiante.est_contacto_emergencia = formEstudiante.cleaned_data['est_contacto_emergencia'].title()
            estudiante.est_parentesco = formEstudiante.cleaned_data['est_parentesco']
            estudiante.est_telefono_emergencia = formEstudiante.cleaned_data['est_telefono_emergencia']
            estudiante.save()  # Actualizar los datos de Estudiantes
            messages.success(request, 'Estudiante actualizado exitosamente.')
            return redirect('estudiante_index')
        except Exception as e:
                messages.error(request, f'Error al actualizar el estudiante: {str(e)}')
        return render(request, 'estudiante/Edit.html', {
            'formUsuario': formUsuario,
            'formPersona': formPersona,
            'formEstudiante': formEstudiante,
            'estudiante': estudiante,
            'persona': persona,
        })
        
# METODO PARA ELIMINAR UN ESTUDIANTE
@admin_required
def eliminar_estudiante(request, id_estud):
    estudiante = get_object_or_404(Estudiantes, pk=id_estud)  # Obtener el estudiante por su ID
    persona = estudiante.fk_id_persona # Obtener la persona asociada al estudiante
    usuario = persona.fk_id_usuario # Obtener el usuario asociado a la persona
    try:
        usuario.delete()  # Eliminar usuario
    except Exception as e:
        messages.error(request, f'Error al eliminar: {str(e)}')
    
    return redirect('estudiante_index')