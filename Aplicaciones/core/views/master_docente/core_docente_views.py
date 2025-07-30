from django.shortcuts import render, redirect
from django.db.models import Count, Avg
from django.http import JsonResponse
from django.contrib import messages
import logging
from ...models import *
from ...decorators import docente_required

# Configurar logger
logger = logging.getLogger('Aplicaciones.core.views')

# Dashboard Principal - Docente
@docente_required
def dashboard_docente(request):
    """Dashboard para Docentes"""
    try: 
        logger.info(f"Usuario {request.user.username} accedió al dashboard docente")
        # Tu lógica original
        docente = Docentes.objects.get(fk_id_persona__fk_id_usuario=request.user) # Obtener el docente logueado
        total_clases = Clases.objects.filter(fk_docente=docente).count()
        total_estudiantes = Matriculas.objects.filter(
            fk_clase__fk_docente=docente
        ).values('fk_estudiante').distinct().count()
        # Obtener los módulos asignados al docente logueado
        modulos = Modulos.objects.filter(
            mod_estado=True,  # Solo módulos activos
            clases__fk_docente=docente,
            clases__cla_estado=True  # Solo clases activas
        )
        promedio_estudiantes = Avance_Matriculados.objects.filter(
            fk_matricula__fk_clase__fk_docente=docente
        ).aggregate(promedio=Avg('avm_nota_final'))['promedio']
        context = {
            'total_clases': total_clases,
            'total_estudiantes': total_estudiantes,
            'promedio_estudiantes': float(promedio_estudiantes) if promedio_estudiantes else 0,
            'modulos': modulos,
            'user': request.user,
            'titulo': 'Dashboard Docente'
        }
        # Mensaje de bienvenida seguro
        try:
            if not request.session.get('welcome_shown'):
                messages.success(request, f'Bienvenido al dashboard, {request.user.get_full_name() or request.user.username}')
                request.session['welcome_shown'] = True
        except Exception as e:
            logger.warning(f"No se pudo mostrar mensaje de bienvenida: {e}")
        return render(request, 'masterdocente/core/Index.html', context)
    except Exception as e:
        logger.error(f"Error en dashboard_docente: {e}")
        try:
            messages.error(request, 'Ocurrió un error al cargar el dashboard')
        except:
            pass
        return redirect('loguin_index')

# Vista para obtener los datos dinámicos del dashboard (llamada por AJAX)
@docente_required
def obtener_datos_dashboard(request):
    docente = Docentes.objects.get(fk_id_persona__fk_id_usuario=request.user)
    modulo_id = request.GET.get('modulo_id')

    if modulo_id:
        clases = Clases.objects.filter(cla_estado = True, fk_docente=docente, fk_modulo_id=modulo_id)
    else:
        clases = Clases.objects.filter(cla_estado = True, fk_docente=docente)

    labels = []
    values = []
    total_notas = 0
    total_clases = 0

    for clase in clases:
        matriculas = Matriculas.objects.filter(fk_clase=clase)
        promedio_clase = Avance_Matriculados.objects.filter(
            fk_matricula__in=matriculas,
            fk_nivel__fk_modulo=clase.fk_modulo
        ).aggregate(promedio=Avg('avm_nota_final'))['promedio']

        if promedio_clase is not None:
            labels.append(clase.cla_nombre)
            values.append(round(promedio_clase, 2))
            total_notas += promedio_clase
            total_clases += 1

    if total_clases > 0:
        promedio_general = round(total_notas / total_clases, 2)
    else:
        promedio_general = 0

    return JsonResponse({
        'labels': labels,
        'values': values,
        'promedio_general': promedio_general
    })
