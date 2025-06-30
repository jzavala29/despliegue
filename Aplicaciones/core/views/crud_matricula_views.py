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
    
@admin_required
def vista_tabla_matriculados(request, cla_id):
    matriculas = Matriculas.objects.filter(fk_clase=cla_id).order_by(
        'fk_estudiante__fk_id_persona__fk_id_usuario__last_name',
        'fk_estudiante__fk_id_persona__per_segundo_apellido'
    )
    return render(request, 'matricula/Tabla_Matriculados.html', {'matriculas': matriculas})


@require_POST
@admin_required
def eliminar_matricula(request, matricula_id):
    try:
        matricula = Matriculas.objects.get(pk=matricula_id)
        matricula.delete()
        return JsonResponse({'success': True, 'message': 'Matrícula eliminada correctamente'})
    except Matriculas.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Matrícula no encontrada'})


@csrf_exempt
@admin_required
def importar_estudiantes_excel(request):
    """
    Importa estudiantes desde un archivo Excel y los matricula en una clase específica.
    Retorna un JSON estructurado para mostrar en SweetAlert.
    """
    
    # Verificar método y archivo
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': 'Método no permitido'})
    
    if not request.FILES.get('archivo'):
        return JsonResponse({'success': False, 'message': 'No se ha seleccionado ningún archivo'})
    
    try:
        archivo_excel = request.FILES['archivo']
        cla_id = request.POST.get('cla_id')
        
        # Verificar que cla_id existe
        if not cla_id:
            return JsonResponse({'success': False, 'message': 'ID de clase no proporcionado'})
        
        clase = get_object_or_404(Clases, pk=cla_id)
        
        # Verificar que el archivo es Excel
        if not archivo_excel.name.endswith(('.xlsx', '.xls')):
            return JsonResponse({
                'success': False, 
                'message': 'Formato de archivo no válido',
                'detail': 'El archivo debe ser un Excel (.xlsx o .xls)'
            })
        
        # Leer el archivo Excel
        try:
            df = pd.read_excel(archivo_excel, dtype=str)
        except Exception as e:
            return JsonResponse({
                'success': False, 
                'message': 'Error al leer el archivo Excel',
                'detail': str(e)
            })
        
        # Verificar que el DataFrame no esté vacío
        if df.empty:
            return JsonResponse({
                'success': False, 
                'message': 'Archivo vacío',
                'detail': 'El archivo Excel no contiene datos'
            })
        
        # Verificar columnas requeridas
        columnas_requeridas = ['cedula', 'nombre', 'apellido']
        columnas_faltantes = [col for col in columnas_requeridas if col not in df.columns]
        
        if columnas_faltantes:
            return JsonResponse({
                'success': False, 
                'message': 'Columnas requeridas faltantes',
                'detail': f'Se requieren las columnas: {", ".join(columnas_faltantes)}',
                'missing_columns': columnas_faltantes
            })
        
        # Inicializar contadores y listas de resultados
        resultado = {
            'estudiantes_nuevos': 0,
            'estudiantes_matriculados': 0,
            'total_procesados': 0,
            'errores': [],
            'advertencias': [],
            'exitosos': []
        }
        
        # Procesar cada fila del Excel
        for index, row in df.iterrows():
            fila_numero = index + 2  # +2 porque empezamos en fila 1 y el header es fila 1
            resultado['total_procesados'] += 1
            
            try:
                # Procesar y limpiar datos de la fila
                datos_fila = procesar_datos_fila(row, fila_numero)
                
                if not datos_fila['valido']:
                    resultado['errores'].extend(datos_fila['errores'])
                    continue
                
                # Procesar estudiante
                resultado_estudiante = procesar_estudiante(datos_fila, clase, fila_numero)
                
                if resultado_estudiante['success']:
                    if resultado_estudiante['tipo'] == 'nuevo':
                        resultado['estudiantes_nuevos'] += 1
                        resultado['exitosos'].append(f"Fila {fila_numero}: {datos_fila['nombre']} {datos_fila['apellido']} - Estudiante creado y matriculado")
                    elif resultado_estudiante['tipo'] == 'existente':
                        resultado['estudiantes_matriculados'] += 1
                        resultado['exitosos'].append(f"Fila {fila_numero}: {datos_fila['nombre']} {datos_fila['apellido']} - Estudiante existente matriculado")
                else:
                    if resultado_estudiante['es_advertencia']:
                        resultado['advertencias'].append(f"Fila {fila_numero}: {resultado_estudiante['message']}")
                    else:
                        resultado['errores'].append(f"Fila {fila_numero}: {resultado_estudiante['message']}")
                        
            except Exception as e:
                resultado['errores'].append(f"Fila {fila_numero}: Error inesperado - {str(e)}")
                continue
        
        # Generar respuesta estructurada
        return generar_respuesta_final(resultado)
    
    except Exception as e:
        return JsonResponse({
            'success': False, 
            'message': 'Error interno del servidor',
            'detail': str(e),
            'type': 'server_error'
        })


def procesar_datos_fila(row, fila_numero):
    """
    Procesa y valida los datos de una fila del Excel.
    """
    datos = {
        'valido': True,
        'errores': [],
        'nombre': str(row.get('nombre', '')).strip().upper(),
        'apellido': str(row.get('apellido', '')).strip().upper(),
        'segundo_nombre': str(row.get('segundo_nombre', '')).strip().upper(),
        'segundo_apellido': str(row.get('segundo_apellido', '')).strip().upper(),
        'cedula': str(row.get('cedula', '')).strip().replace('.', '').replace(',', ''),
        'telefono': str(row.get('telefono', '')).strip().replace('.', '').replace(',', ''),
        'email': str(row.get('email', '')).strip()
    }
    
    # Validar datos obligatorios
    if not datos['nombre'] or not datos['apellido']:
        datos['valido'] = False
        datos['errores'].append("Nombre y apellido son obligatorios")
    
    # Validar cédula
    if len(datos['cedula']) < 5 or not datos['cedula'].isdigit():
        datos['valido'] = False
        datos['errores'].append(f"Cédula inválida: {datos['cedula']}")
    
    # Generar email si no existe
    if not datos['email']:
        datos['email'] = f"{datos['cedula']}@example.com"
    
    return datos


def procesar_estudiante(datos, clase, fila_numero):
    """
    Procesa un estudiante individual: crea o matricula según corresponda.
    """
    try:
        with transaction.atomic():
            cedula = datos['cedula']
            
            # Verificar si el usuario ya existe
            usuario_existente = User.objects.filter(username=cedula).first()
            
            if usuario_existente:
                return manejar_usuario_existente(usuario_existente, clase, datos)
            
            # Verificar si existe persona con esta cédula pero sin usuario
            persona_existente = Personas.objects.filter(per_cedula=cedula).first()
            
            if persona_existente:
                return {
                    'success': False,
                    'message': f"Existe una persona con cédula {cedula} sin usuario asociado",
                    'es_advertencia': True
                }
            
            # Crear nuevo usuario, persona y estudiante
            return crear_nuevo_estudiante(datos, clase)
            
    except IntegrityError:
        return {
            'success': False,
            'message': f"Error de integridad: Usuario con cédula {datos['cedula']} ya existe",
            'es_advertencia': True
        }
    except Exception as e:
        return {
            'success': False,
            'message': f"Error inesperado: {str(e)}",
            'es_advertencia': False
        }


def manejar_usuario_existente(usuario, clase, datos):
    """
    Maneja el caso cuando el usuario ya existe en el sistema.
    """
    try:
        persona = Personas.objects.get(fk_id_usuario=usuario)
        estudiante = Estudiantes.objects.get(fk_id_persona=persona)
        
        # Verificar si ya está matriculado en esta clase
        if Matriculas.objects.filter(fk_clase=clase, fk_estudiante=estudiante).exists():
            return {
                'success': False,
                'message': f"Estudiante con cédula {datos['cedula']} ya está matriculado en esta clase",
                'es_advertencia': True
            }
        
        # Matricular estudiante existente
        Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
        return {
            'success': True,
            'tipo': 'existente',
            'message': 'Estudiante existente matriculado exitosamente'
        }
        
    except (Personas.DoesNotExist, Estudiantes.DoesNotExist):
        return {
            'success': False,
            'message': f"Usuario con cédula {datos['cedula']} existe pero no tiene perfil de estudiante completo",
            'es_advertencia': True
        }


def crear_nuevo_estudiante(datos, clase):
    """
    Crea un nuevo usuario, persona y estudiante, y lo matricula en la clase.
    """
    # Crear usuario
    usuario = User.objects.create_user(
        username=datos['cedula'],
        first_name=datos['nombre'],
        last_name=datos['apellido'],
        email=datos['email'],
        password=datos['cedula']
    )
    
    # Asignar al grupo de estudiantes
    grupo_estudiantes, _ = Group.objects.get_or_create(name="Estudiantes")
    usuario.groups.add(grupo_estudiantes)
    
    # Crear persona
    persona = Personas.objects.create(
        fk_id_usuario=usuario,
        per_segundo_nombre=datos['segundo_nombre'],
        per_segundo_apellido=datos['segundo_apellido'],
        per_cedula=datos['cedula'],
        per_telefono=datos['telefono'],
        per_fecha_nacimiento=None
    )
    
    # Crear estudiante
    estudiante = Estudiantes.objects.create(fk_id_persona=persona)
    
    # Matricular en la clase
    Matriculas.objects.create(fk_clase=clase, fk_estudiante=estudiante)
    
    return {
        'success': True,
        'tipo': 'nuevo',
        'message': 'Nuevo estudiante creado y matriculado exitosamente'
    }


def generar_respuesta_final(resultado):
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
