from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.db.models import Avg
from django.views.decorators.http import require_http_methods
import logging
from ..models import *
from ..decorators import admin_required
from django.views.decorators.http import require_GET

# Configurar logger
logger = logging.getLogger('Aplicaciones.core.views')

# ===== VISTAS PROTEGIDAS =====
@admin_required
def dashboard_admin(request):
    """Dashboard para Administradores"""
    try:
        logger.info(f"Usuario {request.user.username} accedió al dashboard admin") # Info del Logueo
        # Tu lógica original
        total_docentes = Docentes.objects.count()
        total_modulos = Modulos.objects.count()
        modulos = Modulos.objects.all()
        contexto = {
            'total_docentes': total_docentes,
            'total_modulos': total_modulos,
            'modulos': modulos,
            'user': request.user,
            'titulo': 'Dashboard Administrativo'
        }
        
        # Mensaje de bienvenida seguro
        try:
            if not request.session.get('welcome_shown'):
                messages.success(request, f'Bienvenido al dashboard, {request.user.get_full_name() or request.user.username}')
                request.session['welcome_shown'] = True
        except Exception as e:
            logger.warning(f"No se pudo mostrar mensaje de bienvenida: {e}")
        
        return render(request, 'core/index.html', contexto)
        
    except Exception as e:
        logger.error(f"Error en dashboard_admin: {e}")
        try:
            messages.error(request, 'Ocurrió un error al cargar el dashboard')
        except:
            pass
        return redirect('loguin_index')

# METOD PARA OBTENER EL TOP10 MEJORES CLASES Y EL TOTAL PROMEDO POR MODULO
@admin_required
def obtener_datos_dashboard_admin(request):
    try:
        # Top 10 clases
        top_clases = (
            Clases.objects
            .filter(cla_estado=True, fk_modulo__mod_estado=True, fk_docente__doc_estado=True)
            .annotate(promedio=Avg('matriculas__avance_matriculados__avm_nota_final'))
            .order_by('-promedio')[:10]
        )
        # Promedio por módulo
        promedio_modulos = (
            Modulos.objects
            .filter(mod_estado=True)
            .annotate(promedio=Avg('clases__matriculas__avance_matriculados__avm_nota_final'))
        )
        # Preparar datos para el frontend
        data_top_clases = []
        for clase in top_clases:
            data_top_clases.append({
                'clase': clase.cla_nombre,
                'promedio': clase.promedio or 0,
                'docente': f'{clase.fk_docente.fk_id_persona.fk_id_usuario.first_name} {clase.fk_docente.fk_id_persona.fk_id_usuario.last_name}'
            })
        data_promedio_modulos = []
        for modulo in promedio_modulos:
            data_promedio_modulos.append({
                'modulo': modulo.mod_nombre,
                'promedio': modulo.promedio or 0
            })
        return JsonResponse({
            'top_clases': data_top_clases,
            'promedio_modulos': data_promedio_modulos
        })
    except Exception as e:
        logger.error(f"Error al obtener datos del dashboard: {e}")
        return JsonResponse({'error': 'Ocurrió un error al obtener los datos'}, status=500)

# METOD PARA OBTENER LAS CLASES POR MODULO
@admin_required
@require_GET
def obtener_clases_por_modulo(request, modulo_id):
    try:
        clases = Clases.objects.filter(fk_modulo=modulo_id, cla_estado=True).order_by('cla_nombre')
        data = [{'id': c.cla_id, 'nombre': c.cla_nombre} for c in clases]
        return JsonResponse({'clases': data})
    except Exception as e:
        logger.error(f"Error al obtener clases: {e}")
        return JsonResponse({'error': 'Error al obtener clases'}, status=500)
    
# METOD PARA OBTENER LOS ESTUDIANTES POR CLASE Y TOP5 MEJORES ESTUDIANTES
@admin_required
@require_GET
def obtener_estudiantes_por_clase(request, clase_id):
    try:
        # Obtener todos los estudiantes matriculados en la clase (sin duplicados)
        matriculas = (
            Matriculas.objects
            .filter(fk_clase=clase_id, mat_estado=True)
            .select_related('fk_estudiante__fk_id_persona__fk_id_usuario')
        )
        estudiantes = []
        for matricula in matriculas:
            estudiante = matricula.fk_estudiante
            user = estudiante.fk_id_persona.fk_id_usuario
            # Calcular el promedio del estudiante en la clase
            promedio = (
                Avance_Matriculados.objects
                .filter(fk_matricula=matricula)
                .aggregate(promedio=Avg('avm_nota_final'))['promedio']
            )
            estudiantes.append({
                'id': estudiante.est_id,
                'nombre': f"{user.first_name} {user.last_name}",
                'nota': promedio if promedio is not None else 0
            })
        # Ordenar por nota descendente
        estudiantes_ordenados = sorted(estudiantes, key=lambda x: x['nota'], reverse=True)
        # Top 5 estudiantes para gráfica de dona
        top5 = estudiantes[:5]

        return JsonResponse({'estudiantes': estudiantes_ordenados, 'top5': top5})

    except Exception as e:
        logger.error(f"Error al obtener estudiantes: {e}")
        return JsonResponse({'error': 'Error al obtener estudiantes'}, status=500)

# ===== VISTA DE MANEJO DE ERRORES =====
def handle_permission_denied(request):
    """Manejar accesos denegados"""
    try:
        messages.error(request, 'No tienes permisos para acceder a esa página')
    except:
        pass
    return redirect('loguin_index')