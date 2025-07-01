from django.shortcuts import render, get_object_or_404,redirect
from django.db.models import Count
from ...models import Clases, Estudiantes, Docentes, Matriculas, Personas,Niveles,User,Avance_Matriculados
from django.http import HttpResponseForbidden, JsonResponse
from ...forms.docente_estudiante_form import CrearEstudianteForm
from django.db import transaction
from django.contrib.auth.hashers import make_password
from django.contrib import messages
from django.contrib.auth.models import Group
from django.views.decorators.http import require_GET, require_POST
import pandas as pd
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Avg
from ...decorators import docente_required
from django.db import IntegrityError
import logging


@docente_required
def clases_asignadas_docente(request):
    # Obtener la persona vinculada al usuario logueado
    persona = get_object_or_404(Personas, fk_id_usuario=request.user)

    # Obtener el docente correspondiente
    docente = get_object_or_404(Docentes, fk_id_persona=persona)

    # Obtener las clases asignadas al docente
    clases = Clases.objects.filter(fk_docente=docente) \
        .annotate(num_matriculados=Count('matriculas'))

    return render(request, 'masterdocente/clase/Clase_Asignada.html', {
        'clases': clases
    })
    
    
    
@docente_required
def matriculados_asignados_docente(request, clase_id):
    # Obtener la persona vinculada al usuario logueado
    persona = get_object_or_404(Personas, fk_id_usuario=request.user)

    # Obtener el docente correspondiente
    docente = get_object_or_404(Docentes, fk_id_persona=persona)

    # Obtener la clase específica
    clase = get_object_or_404(Clases, pk=clase_id, fk_docente=docente)

    # Estudiantes matriculados en esa clase
    matriculas = Matriculas.objects.filter(fk_clase=clase).select_related('fk_estudiante')

    # Niveles del módulo de esta clase
    niveles = Niveles.objects.filter(fk_modulo=clase.fk_modulo).order_by('orden')
    
    form = CrearEstudianteForm(initial={'clase_id': clase.cla_id})

    return render(request, 'masterdocente/clase/Matriculados_Asignados.html', {
        'clase': clase,
        'matriculas': matriculas,
        'niveles': niveles,
        'form': form,
        
    })

@docente_required
def vista_tabla_matriculados_docente(request, cla_id):
    matriculas = Matriculas.objects.filter(fk_clase=cla_id).order_by(
        'fk_estudiante__fk_id_persona__fk_id_usuario__last_name',
        'fk_estudiante__fk_id_persona__per_segundo_apellido'
    )
    return render(request, 'masterdocente/clase/Tabla_Matriculados_Docente.html', {'matriculas': matriculas})


@docente_required
def crear_estudiante_docente(request):
    if request.method == 'POST':
        form = CrearEstudianteForm(request.POST)
        clase_id = request.POST.get('clase_id')

        if form.is_valid():
            try:
                with transaction.atomic():
                    email = form.cleaned_data['email']
                    cedula = form.cleaned_data['cedula']

                    user = User.objects.filter(email=email).first()
                    persona = Personas.objects.filter(per_cedula=cedula).first()

                    if not user:
                        user = User.objects.create(
                            username=cedula,
                            email=email,
                            first_name=form.cleaned_data['nombre'].title(),
                            last_name=form.cleaned_data['apellido'].title(),
                            password=make_password(cedula)
                        )
                        grupo_estudiantes, _ = Group.objects.get_or_create(name="Estudiantes")
                        user.groups.add(grupo_estudiantes)

                    if not persona:
                        persona = Personas.objects.create(
                            fk_id_usuario=user,
                            per_segundo_nombre=form.cleaned_data['segundo_nombre'].title(),
                            per_segundo_apellido=form.cleaned_data['segundo_apellido'].title(),
                            per_fecha_nacimiento=form.cleaned_data.get('fecha_nacimiento'),
                            per_cedula=cedula,
                            per_telefono=form.cleaned_data.get('telefono')
                        )

                    estudiante, creado = Estudiantes.objects.get_or_create(
                        fk_id_persona=persona,
                        defaults={
                            'est_contacto_emergencia': form.cleaned_data.get('contacto_emergencia'),
                            'est_telefono_emergencia': form.cleaned_data.get('telefono_emergencia')
                        }
                    )

                    clase = get_object_or_404(Clases, pk=clase_id)
                    ya_matriculado = Matriculas.objects.filter(fk_estudiante=estudiante, fk_clase=clase).exists()

                    if not ya_matriculado:
                        Matriculas.objects.create(fk_estudiante=estudiante, fk_clase=clase)
                        messages.success(request, 'Estudiante matriculado correctamente.')
                        return redirect('matriculados_asignados', clase_id=clase_id)
                    else:
                        form.add_error('cedula', 'Este estudiante ya se encuentra matriculado en esta clase.')
                        estudiante_ya_matriculado = True
                        raise Exception('Ya matriculado')

            except Exception as e:
                pass  # caemos abajo al render con errores

        # Renderizar formulario con errores o fallos en la lógica
        clase = get_object_or_404(Clases, pk=clase_id)
        matriculas = Matriculas.objects.filter(fk_clase=clase).select_related('fk_estudiante')
        niveles = Niveles.objects.filter(fk_modulo=clase.fk_modulo).order_by('orden')

        return render(request, 'masterdocente/clase/Matriculados_Asignados.html', {
            'form': form,
            'mostrar_modal': True,
            'clase': clase,
            'matriculas': matriculas,
            'niveles': niveles,
            'estudiante_ya_matriculado': True
        })

    return redirect('matriculados_asignados', clase_id=clase_id)






@require_GET
@docente_required
def obtener_datos_estudiante(request, matricula_id):
    try:
        matricula = Matriculas.objects.select_related('fk_estudiante__fk_id_persona', 'fk_estudiante__fk_id_persona__fk_id_usuario').get(pk=matricula_id)
        persona = matricula.fk_estudiante.fk_id_persona
        user = persona.fk_id_usuario

        data = {
            'matricula_id': matricula.mat_id,
            'nombre': user.first_name,
            'apellido': user.last_name,
            'email': user.email,
            'segundo_nombre': persona.per_segundo_nombre,
            'segundo_apellido': persona.per_segundo_apellido,
            'cedula': persona.per_cedula,
            'telefono': persona.per_telefono,
            'fecha_nacimiento': persona.per_fecha_nacimiento.strftime('%Y-%m-%d') if persona.per_fecha_nacimiento else '',
            'contacto_emergencia': matricula.fk_estudiante.est_contacto_emergencia,
            'telefono_emergencia': matricula.fk_estudiante.est_telefono_emergencia,
        }
        return JsonResponse({'success': True, 'data': data})
    except Matriculas.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Matrícula no encontrada'})
    
@require_POST
@docente_required
def editar_estudiante_docente(request):
    form = CrearEstudianteForm(request.POST)
    matricula_id = request.POST.get('matricula_id')

    if not matricula_id:
        messages.error(request, "ID de matrícula no recibido.")
        return redirect('clase_asignada')

    if form.is_valid():
        clase_id = form.cleaned_data.get('clase_id')  # ✅ ahora es seguro usar cleaned_data

        try:
            with transaction.atomic():
                matricula = get_object_or_404(Matriculas, pk=matricula_id)
                estudiante = matricula.fk_estudiante
                persona = estudiante.fk_id_persona
                user = persona.fk_id_usuario

                # Validar si la cédula ya existe en otra persona
                cedula_nueva = form.cleaned_data['cedula']
                if Personas.objects.exclude(pk=persona.pk).filter(per_cedula=cedula_nueva).exists():
                    form.add_error('cedula', 'Ya existe otra persona con esta cédula.')
                    raise Exception("Cédula duplicada")

                # Validar si el email ya está en uso por otro usuario
                email_nuevo = form.cleaned_data['email']
                if User.objects.exclude(pk=user.pk).filter(email=email_nuevo).exists():
                    form.add_error('email', 'Este correo ya está registrado con otro usuario.')
                    raise Exception("Email duplicado")

                # Actualizar usuario
                user.first_name = form.cleaned_data['nombre']
                user.last_name = form.cleaned_data['apellido']
                user.email = email_nuevo
                nueva_contraseña = form.cleaned_data.get('password')
                if nueva_contraseña:
                    user.set_password(nueva_contraseña)
                user.save()

                # Actualizar persona
                persona.per_segundo_nombre = form.cleaned_data['segundo_nombre']
                persona.per_segundo_apellido = form.cleaned_data['segundo_apellido']
                persona.per_cedula = cedula_nueva
                persona.per_fecha_nacimiento = form.cleaned_data.get('fecha_nacimiento')
                persona.per_telefono = form.cleaned_data.get('telefono')
                persona.save()

                # Actualizar estudiante
                estudiante.est_contacto_emergencia = form.cleaned_data.get('contacto_emergencia')
                estudiante.est_telefono_emergencia = form.cleaned_data.get('telefono_emergencia')
                estudiante.save()

                messages.success(request, "Estudiante actualizado correctamente.")
                return redirect('matriculados_asignados', clase_id=clase_id)

        except Exception as e:
            error_mensaje = str(e) or "Error al actualizar estudiante."
            clase_id = request.POST.get('clase_id')  # fallback por si se necesita más abajo

    else:
        error_mensaje = "Formulario inválido. Revisa los campos e intenta nuevamente."
        clase_id = request.POST.get('clase_id')  # ✅ acceso seguro si el form no es válido

    # En caso de error
    clase = get_object_or_404(Clases, pk=clase_id)
    matriculas = Matriculas.objects.filter(fk_clase=clase).select_related('fk_estudiante')
    niveles = Niveles.objects.filter(fk_modulo=clase.fk_modulo).order_by('orden')

    return render(request, 'masterdocente/clase/Matriculados_Asignados.html', {
        'form': form,
        'mostrar_modal_editar': True,
        'error_edicion': True,
        'mensaje_error_edicion': error_mensaje,
        'clase': clase,
        'matriculas': matriculas,
        'niveles': niveles,
        'matricula_id': matricula_id
    })


@require_POST
@docente_required
def eliminar_matricula(request, matricula_id):
    try:
        matricula = Matriculas.objects.get(pk=matricula_id)
        clase_id = matricula.fk_clase.pk  # Recuperamos antes de eliminar
        matricula.delete()
        return JsonResponse({'success': True, 'message': 'Estudiante eliminado correctamente de la clase.', 'clase_id': clase_id})
    except Matriculas.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'No se pudo eliminar: matrícula no encontrada.'})




@csrf_exempt
@docente_required
def importar_estudiantes_excel_docente(request):
    if request.method == 'POST' and request.FILES.get('archivo'):
        try:
            archivo_excel = request.FILES['archivo']
            cla_id = request.POST.get('cla_id')

            print(f"DEBUG: cla_id recibido: {cla_id}")

            if not cla_id:
                return JsonResponse({'success': False, 'message': 'ID de clase no proporcionado'})

            try:
                clase = Clases.objects.get(pk=cla_id)
                print(f"DEBUG: Clase encontrada: {clase} (ID: {clase.pk})")
            except Clases.DoesNotExist:
                return JsonResponse({'success': False, 'message': f'Clase con ID {cla_id} no existe'})

            if not archivo_excel.name.endswith(('.xlsx', '.xls')):
                return JsonResponse({'success': False, 'message': 'El archivo debe ser un Excel (.xlsx o .xls)'})

            df = pd.read_excel(archivo_excel, dtype=str)

            if df.empty:
                return JsonResponse({'success': False, 'message': 'El archivo Excel está vacío'})

            print(f"DEBUG: Columnas en Excel: {list(df.columns)}")
            print(f"DEBUG: Número de filas: {len(df)}")

            columnas_necesarias = ['cedula', 'nombre', 'apellido']
            for columna in columnas_necesarias:
                if columna not in df.columns:
                    return JsonResponse({'success': False, 'message': f'Falta la columna: {columna}'})

        except Exception as e:
            print(f"DEBUG: Error al leer archivo: {str(e)}")
            return JsonResponse({'success': False, 'message': f'Error al leer el archivo: {str(e)}'})

        duplicados = []
        errores = []
        registros_temporales = []
        agregados = 0
        matriculados_existentes = 0
        cedulas_excel = []
        emails_excel = []

        for index, row in df.iterrows():
            nombre = str(row.get('nombre', '')).strip().title()
            apellido = str(row.get('apellido', '')).strip().title()
            segundo_nombre = str(row.get('segundo_nombre', '')).strip().title()
            segundo_apellido = str(row.get('segundo_apellido', '')).strip().title()
            cedula = str(row.get('cedula', '')).strip().replace('.', '').replace(',', '')
            telefono = str(row.get('telefono', '')).strip().replace('.', '').replace(',', '')
            email = row.get('email', f"{cedula}@example.com").strip()

            fila_actual = index + 2

            print(f"DEBUG Fila {fila_actual}: {nombre} {apellido} - Cédula: {cedula}")

            if not nombre or not apellido:
                errores.append({
                    'fila': fila_actual,
                    'errores_usuario': [],
                    'errores_persona': ["Nombre y apellido son obligatorios"]
                })
                continue

            if len(cedula) < 5 or not cedula.isdigit():
                errores.append({
                    'fila': fila_actual,
                    'errores_usuario': [],
                    'errores_persona': [f"Cédula inválida: {cedula}"]
                })
                continue

            usuario_existente = User.objects.filter(username=cedula).first()
            if usuario_existente:
                try:
                    persona = Personas.objects.get(fk_id_usuario=usuario_existente)
                    estudiante = Estudiantes.objects.get(fk_id_persona=persona)

                    if Matriculas.objects.filter(fk_clase=clase, fk_estudiante=estudiante).exists():
                        duplicados.append(f"Fila {fila_actual} - Estudiante ya matriculado en esta clase: {cedula}")
                        continue
                    else:
                        Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
                        matriculados_existentes += 1
                        continue

                except (Personas.DoesNotExist, Estudiantes.DoesNotExist):
                    duplicados.append(f"Fila {fila_actual} - Usuario existe pero no tiene perfil completo: {cedula}")
                    continue

            persona_existente = Personas.objects.filter(per_cedula=cedula).first()
            if persona_existente:
                if persona_existente.fk_id_usuario is None:
                    duplicados.append(f"Fila {fila_actual} - Persona con cédula sin usuario: {cedula}")
                else:
                    duplicados.append(f"Fila {fila_actual} - Persona ya existe con usuario: {cedula}")
                continue

            if cedula in cedulas_excel:
                duplicados.append(f"Fila {fila_actual} - Cédula duplicada en Excel: {cedula}")
                continue
            if email in emails_excel:
                duplicados.append(f"Fila {fila_actual} - Email duplicado en Excel: {email}")
                continue

            cedulas_excel.append(cedula)
            emails_excel.append(email)

            user_data = {
                'username': cedula,
                'first_name': nombre,
                'last_name': apellido,
                'email': email,
            }

            persona_data = {
                'per_segundo_nombre': segundo_nombre,
                'per_segundo_apellido': segundo_apellido,
                'per_cedula': cedula,
                'per_telefono': telefono,
                'per_fecha_nacimiento': None
            }

            registros_temporales.append({
                'user_data': user_data,
                'persona_data': persona_data,
                'fila': fila_actual
            })

        if duplicados or errores:
            mensaje_partes = []
            if matriculados_existentes > 0:
                mensaje_partes.append(f"{matriculados_existentes} estudiante(s) existentes fueron matriculados.")
            if registros_temporales:
                mensaje_partes.append(f"{len(registros_temporales)} estudiante(s) pendientes de crear.")
            if duplicados:
                mensaje_partes.append(f"{len(duplicados)} duplicado(s).")
            if errores:
                mensaje_partes.append(f"{len(errores)} error(es).")

            return JsonResponse({
                'success': True,
                'status': 'warning',
                'message': "\n".join(mensaje_partes),
                'agregados': 0,
                'matriculados_existentes': matriculados_existentes,
                'duplicados': duplicados,
                'errores': errores
            })

        try:
            with transaction.atomic():
                grupo, _ = Group.objects.get_or_create(name='Estudiantes')

                for registro in registros_temporales:
                    user_data = registro['user_data']
                    persona_data = registro['persona_data']

                    usuario = User.objects.create_user(
                        username=user_data['username'],
                        first_name=user_data['first_name'],
                        last_name=user_data['last_name'],
                        email=user_data['email'],
                        password=user_data['username']
                    )
                    usuario.groups.add(grupo)

                    persona = Personas.objects.create(
                        fk_id_usuario=usuario,
                        per_segundo_nombre=persona_data['per_segundo_nombre'],
                        per_segundo_apellido=persona_data['per_segundo_apellido'],
                        per_cedula=persona_data['per_cedula'],
                        per_telefono=persona_data['per_telefono'],
                        per_fecha_nacimiento=persona_data['per_fecha_nacimiento']
                    )

                    estudiante = Estudiantes.objects.create(fk_id_persona=persona)
                    Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
                    agregados += 1

        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Error al guardar: {str(e)}'})

        mensaje_final = []
        if agregados:
            mensaje_final.append(f"{agregados} estudiante(s) nuevo(s) importado(s) y matriculado(s).")
        if matriculados_existentes:
            mensaje_final.append(f"{matriculados_existentes} estudiante(s) existentes fueron matriculados.")

        return JsonResponse({
            'success': True,
            'status': 'success',
            'message': "\n".join(mensaje_final),
            'agregados': agregados,
            'matriculados_existentes': matriculados_existentes,
            'duplicados': [],
            'errores': [],
            'debug_info': {
                'clase_id': clase.pk,
                'total_matriculas_clase': Matriculas.objects.filter(fk_clase=clase).count()
            }
        })

    return JsonResponse({'success': False, 'message': 'Solicitud inválida'})


@docente_required
def ver_notas_estudiantes(request, cla_id):
    persona = get_object_or_404(Personas, fk_id_usuario=request.user)
    docente = get_object_or_404(Docentes, fk_id_persona=persona)

    # Validar que la clase pertenece a este docente
    clase = get_object_or_404(Clases, pk=cla_id, fk_docente=docente)

    niveles = Niveles.objects.filter(fk_modulo=clase.fk_modulo).order_by('orden')
    matriculas = Matriculas.objects.filter(fk_clase=clase).order_by(
        'fk_estudiante__fk_id_persona__fk_id_usuario__last_name',
        'fk_estudiante__fk_id_persona__per_segundo_apellido'
    )

    data = []
    for matricula in matriculas:
        fila = {
            'estudiante': matricula.fk_estudiante,
            'matricula_id': matricula.mat_id, 
            'niveles': []
        }
        for nivel in niveles:
            avance = Avance_Matriculados.objects.filter(
                fk_matricula=matricula,
                fk_nivel=nivel
            ).first()

            if avance:
                fila['niveles'].append({
                    'nivel_id': nivel.niv_id,   
                    'nivel': nivel.niv_nombre,
                    'nota': avance.avm_nota_final,
                    'estado': '✅' if avance.avm_estado else '❌'
                })
            else:
                fila['niveles'].append({
                    'nivel_id': nivel.niv_id, 
                    'nivel': nivel.niv_nombre,
                    'nota': 'Sin jugar',
                    'estado': '—',
                    'nivel_estado': nivel.niv_estado
                })
        data.append(fila)
        
    # Calcular promedios por nivel
    promedios_por_nivel = {}
    for nivel in niveles:
        promedio = Avance_Matriculados.objects.filter(
            fk_matricula__fk_clase=clase,
            fk_nivel=nivel,
            avm_nota_final__isnull=False
        ).aggregate(prom=Avg('avm_nota_final'))['prom']

        promedios_por_nivel[nivel.niv_id] = round(promedio, 2) if promedio is not None else "-"

        

    return render(request, 'masterdocente/Avance/Index.html', {
        'clase': clase,
        'niveles': niveles,
        'avance_data': data,
        'promedios_por_nivel': promedios_por_nivel
    })