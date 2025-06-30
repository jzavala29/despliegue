from django.db import IntegrityError, transaction
import pandas as pd
import io
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from ..models import Matriculas, Estudiantes, Clases,Personas, Matriculas,User
from django.http import HttpResponse
from openpyxl import Workbook, load_workbook
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from openpyxl.styles import Font
from django.db.models import Count
from django.contrib.auth.models import User, Group
from django.contrib.auth.decorators import login_required
from ..decorators import admin_required

@admin_required 
def index(request):
    clases = Clases.objects.annotate(
        num_matriculados=Count('matriculas'),
        
    )

    return render(request, 'matricula/Index.html', {'clases': clases})


@admin_required
def detalle(request, cla_id):
    clase = get_object_or_404(Clases, pk=cla_id)
    matriculas = Matriculas.objects.filter(fk_clase=cla_id)
    estudiantes = Estudiantes.objects.all()
    return render(request, 'matricula/Detalle.html', {'matriculas': matriculas,'clase':clase, 'estudiantes': estudiantes})


@admin_required
def matriculaIndividual(request):
    if request.method == 'POST' and request.headers.get('x-requested-with') == 'XMLHttpRequest':
        cla_id = request.POST.get('cla_id')
        est_id = request.POST.get('estudiante')

        clase = get_object_or_404(Clases, pk=cla_id)
        estudiante = get_object_or_404(Estudiantes, pk=est_id)

        if Matriculas.objects.filter(fk_clase=clase, fk_estudiante=estudiante).exists():
            return JsonResponse({'success': False, 'message': 'Estudiante ya está matriculado'})

        Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)

        return JsonResponse({'success': True, 'message': 'Estudiante matriculado exitosamente'})

    return JsonResponse({'success': False, 'message': 'Solicitud inválida'})
    
# VISTA MEJORADA PARA DEBUG
@admin_required
def vista_tabla_matriculados(request, cla_id):
    # DEBUG: Verificar qué estamos buscando
    print(f"DEBUG Vista: Buscando matrículas para clase ID: {cla_id}")
    
    # Verificar que la clase existe
    try:
        clase = Clases.objects.get(pk=cla_id)
        print(f"DEBUG Vista: Clase encontrada: {clase}")
    except Clases.DoesNotExist:
        print(f"DEBUG Vista: Clase {cla_id} no existe")
        return render(request, 'matricula/Tabla_Matriculados.html', {
            'matriculas': [],
            'error': f'Clase con ID {cla_id} no encontrada'
        })
    
    # Buscar matrículas
    matriculas = Matriculas.objects.filter(fk_clase=cla_id).select_related(
        'fk_estudiante__fk_id_persona__fk_id_usuario'
    ).order_by(
        'fk_estudiante__fk_id_persona__fk_id_usuario__last_name',
        'fk_estudiante__fk_id_persona__per_segundo_apellido'
    )
    
    print(f"DEBUG Vista: Encontradas {matriculas.count()} matrículas")
    
    # DEBUG: Mostrar detalles de las matrículas
    for i, matricula in enumerate(matriculas[:5]):  # Solo primeras 5 para no saturar logs
        try:
            usuario = matricula.fk_estudiante.fk_id_persona.fk_id_usuario
            persona = matricula.fk_estudiante.fk_id_persona
            print(f"DEBUG Vista {i+1}: Matrícula ID {matricula.pk} - {usuario.first_name} {usuario.last_name} ({persona.per_cedula})")
        except Exception as e:
            print(f"DEBUG Vista {i+1}: Error accediendo a matrícula {matricula.pk}: {str(e)}")
    
    return render(request, 'matricula/Tabla_Matriculados.html', {
        'matriculas': matriculas,
        'clase': clase,
        'total_matriculas': matriculas.count()
    })


@require_POST
@admin_required
def eliminar_matricula(request, matricula_id):
    try:
        matricula = Matriculas.objects.get(pk=matricula_id)
        matricula.delete()
        return JsonResponse({'success': True, 'message': 'Matrícula eliminada correctamente'})
    except Matriculas.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Matrícula no encontrada'})



    """
    Genera la respuesta final estructurada para el frontend.
    """
    total_exitosos = resultado['estudiantes_nuevos'] + resultado['estudiantes_matriculados']
    total_errores = len(resultado['errores'])
    total_advertencias = len(resultado['advertencias'])
    
    # Determinar el tipo de resultado general
    if total_exitosos > 0 and total_errores == 0:
        tipo_resultado = 'success'
        mensaje_principal = '✅ Importación completada exitosamente'
    elif total_exitosos > 0 and total_errores > 0:
        tipo_resultado = 'warning'
        mensaje_principal = '⚠️ Importación completada con advertencias'
    elif total_exitosos == 0 and total_errores > 0:
        tipo_resultado = 'error'
        mensaje_principal = '❌ Importación fallida'
    else:
        tipo_resultado = 'info'
        mensaje_principal = 'ℹ️ Importación completada'
    
    # Construir resumen
    resumen = f"""
    📊 RESUMEN DE IMPORTACIÓN:
    • Total procesados: {resultado['total_procesados']}
    • Estudiantes nuevos: {resultado['estudiantes_nuevos']}
    • Estudiantes existentes matriculados: {resultado['estudiantes_matriculados']}
    • Errores: {total_errores}
    • Advertencias: {total_advertencias}
    """
    
    respuesta = {
        'success': tipo_resultado in ['success', 'warning'],
        'type': tipo_resultado,
        'message': mensaje_principal,
        'summary': resumen.strip(),
        'stats': {
            'total_procesados': resultado['total_procesados'],
            'estudiantes_nuevos': resultado['estudiantes_nuevos'],
            'estudiantes_matriculados': resultado['estudiantes_matriculados'],
            'total_exitosos': total_exitosos,
            'total_errores': total_errores,
            'total_advertencias': total_advertencias
        },
        'details': {
            'exitosos': resultado['exitosos'][:10],  # Limitar a 10 para no saturar
            'errores': resultado['errores'][:10],
            'advertencias': resultado['advertencias'][:10]
        },
        'has_more_details': {
            'exitosos': len(resultado['exitosos']) > 10,
            'errores': len(resultado['errores']) > 10,
            'advertencias': len(resultado['advertencias']) > 10
        }
    }
    
    return JsonResponse(respuesta)

@csrf_exempt
@admin_required
def importar_estudiantes_excel(request):
    if request.method == 'POST' and request.FILES.get('archivo'):
        try:
            # Obtener el archivo subido y cla_id
            archivo_excel = request.FILES['archivo']
            cla_id = request.POST.get('cla_id')
            
            # DEBUG: Verificar qué cla_id estamos recibiendo
            print(f"DEBUG: cla_id recibido: {cla_id}")
            
            # Verificar que cla_id existe
            if not cla_id:
                return JsonResponse({'success': False, 'message': 'ID de clase no proporcionado'})
            
            try:
                clase = Clases.objects.get(pk=cla_id)
                print(f"DEBUG: Clase encontrada: {clase} (ID: {clase.pk})")
            except Clases.DoesNotExist:
                return JsonResponse({'success': False, 'message': f'Clase con ID {cla_id} no existe'})
            
            # Verificar que el archivo es Excel
            if not archivo_excel.name.endswith(('.xlsx', '.xls')):
                return JsonResponse({'success': False, 'message': 'El archivo debe ser un Excel (.xlsx o .xls)'})
            
            # Leer el archivo Excel 
            df = pd.read_excel(archivo_excel, dtype=str)
            
            # Verificar que el DataFrame no esté vacío
            if df.empty:
                return JsonResponse({'success': False, 'message': 'El archivo Excel está vacío'})
            
            # DEBUG: Mostrar columnas disponibles
            print(f"DEBUG: Columnas en Excel: {list(df.columns)}")
            print(f"DEBUG: Número de filas: {len(df)}")
            
            # Verificar si las columnas necesarias existen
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
        
        # Recorrer las filas del DataFrame
        for index, row in df.iterrows():
            nombre = str(row.get('nombre', '')).strip().title()
            apellido = str(row.get('apellido', '')).strip().title()
            segundo_nombre = str(row.get('segundo_nombre', '')).strip().title()
            segundo_apellido = str(row.get('segundo_apellido', '')).strip().title()
            cedula = str(row.get('cedula', '')).strip().replace('.', '').replace(',', '')
            telefono = str(row.get('telefono', '')).strip().replace('.', '').replace(',', '')
            email = row.get('email', f"{cedula}@example.com").strip()
            
            fila_actual = index + 2
            
            # DEBUG: Mostrar datos de cada fila
            print(f"DEBUG Fila {fila_actual}: {nombre} {apellido} - Cédula: {cedula}")
            
            # Validar datos mínimos
            if not nombre or not apellido:
                errores.append({
                    'fila': fila_actual,
                    'errores_usuario': [],
                    'errores_persona': ["Nombre y apellido son obligatorios"]
                })
                print(f"DEBUG: Error en fila {fila_actual} - Nombre/apellido vacío")
                continue
            
            # Verificar que la cedula sea válida
            if len(cedula) < 5 or not cedula.isdigit():
                errores.append({
                    'fila': fila_actual,
                    'errores_usuario': [],
                    'errores_persona': [f"Cédula inválida: {cedula} (Debe contener solo números y al menos 5 dígitos)"]
                })
                print(f"DEBUG: Error en fila {fila_actual} - Cédula inválida: {cedula}")
                continue
            
            # Verificar si el usuario ya existe
            usuario_existente = User.objects.filter(username=cedula).first()
            
            if usuario_existente:
                print(f"DEBUG: Usuario {cedula} ya existe")
                try:
                    persona = Personas.objects.get(fk_id_usuario=usuario_existente)
                    estudiante = Estudiantes.objects.get(fk_id_persona=persona)
                    
                    # Verificar si ya está matriculado en esta clase
                    matricula_existente = Matriculas.objects.filter(fk_clase=clase, fk_estudiante=estudiante).first()
                    if matricula_existente:
                        duplicados.append(f"Fila {fila_actual} - Estudiante ya matriculado en esta clase: {cedula}")
                        print(f"DEBUG: {cedula} ya matriculado en clase {clase.pk}")
                        continue
                    else:
                        # Matricular estudiante existente
                        nueva_matricula = Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
                        matriculados_existentes += 1
                        print(f"DEBUG: Matriculado estudiante existente {cedula} - Matrícula ID: {nueva_matricula.pk}")
                        continue
                        
                except (Personas.DoesNotExist, Estudiantes.DoesNotExist) as e:
                    duplicados.append(f"Fila {fila_actual} - Usuario existe pero no tiene perfil de estudiante completo: {cedula}")
                    print(f"DEBUG: Usuario {cedula} existe pero falta persona/estudiante: {str(e)}")
                    continue
            
            # Verificar si existe persona con esta cédula
            persona_existente = Personas.objects.filter(per_cedula=cedula).first()
            
            if persona_existente:
                if persona_existente.fk_id_usuario is None:
                    duplicados.append(f"Fila {fila_actual} - Existe persona con esta cédula sin usuario asociado: {cedula}")
                else:
                    duplicados.append(f"Fila {fila_actual} - Persona ya existe con usuario: {cedula}")
                print(f"DEBUG: Persona {cedula} ya existe")
                continue
            
            # Verificar duplicados dentro del mismo Excel
            if cedula in cedulas_excel:
                duplicados.append(f"Fila {fila_actual} - Cédula duplicada en el Excel: {cedula}")
                print(f"DEBUG: Cédula {cedula} duplicada en Excel")
                continue
            if email in emails_excel:
                duplicados.append(f"Fila {fila_actual} - Email duplicado en el Excel: {email}")
                print(f"DEBUG: Email {email} duplicado en Excel")
                continue
            
            # Guardar para validación
            cedulas_excel.append(cedula)
            emails_excel.append(email)
            
            # Preparar datos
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
            
            # Validación básica
            if len(email) > 0 and '@' in email and len(nombre) > 0 and len(apellido) > 0:
                registros_temporales.append({
                    'user_data': user_data,
                    'persona_data': persona_data,
                    'fila': fila_actual
                })
                print(f"DEBUG: Fila {fila_actual} agregada a registros temporales")
            else:
                errores.append({
                    'fila': fila_actual,
                    'errores_usuario': ["Datos de usuario inválidos"],
                    'errores_persona': ["Datos de persona inválidos"]
                })
                print(f"DEBUG: Error de validación en fila {fila_actual}")
        
        print(f"DEBUG: Registros temporales: {len(registros_temporales)}")
        print(f"DEBUG: Duplicados: {len(duplicados)}")
        print(f"DEBUG: Errores: {len(errores)}")
        print(f"DEBUG: Matriculados existentes: {matriculados_existentes}")
        
        # Si hay duplicados o errores NO registramos nada nuevo
        if duplicados or errores:
            mensaje_partes = []
            if matriculados_existentes > 0:
                mensaje_partes.append(f"{matriculados_existentes} estudiante(s) existentes fueron matriculados.")
            if len(registros_temporales) > 0:
                mensaje_partes.append(f"{len(registros_temporales)} estudiante(s) pendientes de crear (hay errores).")
            if duplicados:
                mensaje_partes.append(f"{len(duplicados)} advertencia(s) de duplicados.")
            if errores:
                mensaje_partes.append(f"{len(errores)} error(es) encontrado(s).")
            
            mensaje_final = "\n".join(mensaje_partes)
            
            return JsonResponse({
                'success': True,
                'status': 'warning',
                'message': mensaje_final,
                'agregados': 0,
                'matriculados_existentes': matriculados_existentes,
                'duplicados': duplicados,
                'errores': errores
            })
        
        # Si todo está bien, registramos los datos nuevos
        print(f"DEBUG: Iniciando creación de {len(registros_temporales)} estudiantes")
        
        try:
            with transaction.atomic():
                for registro in registros_temporales:
                    user_data = registro['user_data']
                    persona_data = registro['persona_data']
                    fila = registro['fila']
                    
                    print(f"DEBUG: Creando estudiante fila {fila} - {user_data['username']}")
                    
                    # Crear grupo si no existe
                    grupo, created = Group.objects.get_or_create(name='Estudiantes')
                    if created:
                        print(f"DEBUG: Grupo 'Estudiantes' creado")
                    
                    # Crear usuario
                    usuario = User.objects.create_user(
                        username=user_data['username'],
                        first_name=user_data['first_name'],
                        last_name=user_data['last_name'],
                        email=user_data['email'],
                        password=user_data['username']
                    )
                    usuario.groups.add(grupo)
                    print(f"DEBUG: Usuario creado - ID: {usuario.pk}, Username: {usuario.username}")
                    
                    # Crear persona
                    persona = Personas.objects.create(
                        fk_id_usuario=usuario,
                        per_segundo_nombre=persona_data['per_segundo_nombre'],
                        per_segundo_apellido=persona_data['per_segundo_apellido'],
                        per_cedula=persona_data['per_cedula'],
                        per_telefono=persona_data['per_telefono'],
                        per_fecha_nacimiento=persona_data['per_fecha_nacimiento']
                    )
                    print(f"DEBUG: Persona creada - ID: {persona.pk}, Cédula: {persona.per_cedula}")
                    
                    # Crear estudiante
                    estudiante = Estudiantes.objects.create(fk_id_persona=persona)
                    print(f"DEBUG: Estudiante creado - ID: {estudiante.pk}")
                    
                    # Matricular en la clase
                    matricula = Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
                    print(f"DEBUG: Matrícula creada - ID: {matricula.pk}, Clase: {clase.pk}, Estudiante: {estudiante.pk}")
                    
                    agregados += 1
                    
        except Exception as e:
            print(f"DEBUG: Error en transacción: {str(e)}")
            import traceback
            traceback.print_exc()
            return JsonResponse({
                'success': False,
                'message': f'Error al crear estudiantes: {str(e)}'
            })
        
        print(f"DEBUG: Proceso completado - {agregados} estudiantes creados, {matriculados_existentes} matriculados")
        
        # Verificar que se crearon las matrículas
        total_matriculas = Matriculas.objects.filter(fk_clase=clase).count()
        print(f"DEBUG: Total matrículas en clase {clase.pk}: {total_matriculas}")
        
        # Preparar mensaje final
        mensaje_partes = []
        if agregados > 0:
            mensaje_partes.append(f"{agregados} estudiante(s) nuevo(s) importado(s) y matriculado(s).")
        if matriculados_existentes > 0:
            mensaje_partes.append(f"{matriculados_existentes} estudiante(s) existentes fueron matriculados.")
        
        mensaje_final = "\n".join(mensaje_partes) if mensaje_partes else "No se procesaron estudiantes."
        
        return JsonResponse({
            'success': True,
            'status': 'success',
            'message': mensaje_final,
            'agregados': agregados,
            'matriculados_existentes': matriculados_existentes,
            'duplicados': [],
            'errores': [],
            'debug_info': {
                'total_matriculas_clase': total_matriculas,
                'clase_id': clase.pk
            }
        })
    
    return JsonResponse({'success': False, 'message': 'Solicitud inválida'})

def descargar_plantilla_estudiantes(request):
    # Crear archivo Excel
    wb = Workbook()
    ws = wb.active
    ws.title = "Estudiantes"

    # Encabezados ordenados y estilizados
    columnas = ['nombre', 'segundo_nombre', 'apellido', 'segundo_apellido', 'cedula', 'telefono', 'email']
    ws.append(columnas)

    for cell in ws[1]:
        cell.font = Font(bold=True)

    # Fila de ejemplo (valores como texto, conservando ceros)
    ejemplo = ['Juan', 'Carlos', 'Pérez', 'González', '0991234567', '0912345678', 'juan.perez@example.com']
    ws.append(ejemplo)

    # Aplicar formato texto explícito a cédula y teléfono (columnas 5 y 6: E y F)
    for row in ws.iter_rows(min_row=2, max_row=2, min_col=5, max_col=6):
        for cell in row:
            cell.number_format = '@'

    # Ajuste de anchos
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[column].width = max_length + 2

    # Preparar archivo para descarga
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    response = HttpResponse(
        output,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename=plantilla_estudiantes.xlsx'
    return response
