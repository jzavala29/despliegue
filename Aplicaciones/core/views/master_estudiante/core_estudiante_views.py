# views.py - Sin cache para que siempre esté actualizado
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.db.models import Count, Avg, Max, Q, Prefetch
from django.http import JsonResponse
from django.contrib import messages
import logging
from ...models import *
import json
from ...decorators import estudiante_required

# Configurar logger
logger = logging.getLogger('Aplicaciones.core.views')

@estudiante_required
def core_estudiante(request):
    """Dashboard para Estudiantes"""
    try:
        logger.info(f"Usuario {request.user.username} accedió al dashboard estudiante")
        # Obtener el estudiante actual
        try:
            persona = Personas.objects.select_related('fk_id_usuario').get(fk_id_usuario=request.user)
            estudiante = Estudiantes.objects.select_related('fk_id_persona__fk_id_usuario').get(fk_id_persona=persona)
        except (Personas.DoesNotExist, Estudiantes.DoesNotExist):
            return render(request, 'error.html', {'mensaje': 'Usuario no es estudiante'})
        
        # SIN CACHE - Siempre datos frescos
        # Obtener todas las matrículas del estudiante con prefetch
        matriculas = Matriculas.objects.select_related(
            'fk_clase__fk_modulo'
        ).filter(
            fk_estudiante=estudiante,
            mat_estado=True
        )
        
        print(f"DEBUG: Matrículas encontradas: {matriculas.count()}")  # Debug
        for matricula in matriculas:
            print(f"DEBUG: Clase: {matricula.fk_clase.cla_nombre}")  # Debug
        
        # Datos iniciales (sin filtros) con optimización
        clases = Clases.objects.select_related('fk_modulo').filter(
            cla_id__in=matriculas.values_list('fk_clase_id', flat=True)
        ).distinct()
        
        print(f"DEBUG: Clases encontradas: {clases.count()}")  # Debug
        
        # Calcular estadísticas generales
        total_clases = clases.count()
        
        # Total de intentos de todas las clases - optimizado
        total_intentos = IntentoNivel.objects.filter(
            fk_matricula__in=matriculas.values_list('mat_id', flat=True)
        ).count()
        
        print(f"DEBUG: Total intentos: {total_intentos}")  # Debug
        
        # Calcular nota promedio general - optimizado
        promedio_general = Avance_Matriculados.objects.filter(
            fk_matricula__in=matriculas.values_list('mat_id', flat=True),
            avm_nota_final__isnull=False
        ).aggregate(promedio=Avg('avm_nota_final'))['promedio']
        
        promedio_general = round(promedio_general, 2) if promedio_general else 0
        
        # Datos para los gráficos (historial general) - limitado y optimizado
        intentos_generales = IntentoNivel.objects.select_related(
            'fk_nivel',
            'fk_matricula__fk_clase'
        ).filter(
            fk_matricula__in=matriculas.values_list('mat_id', flat=True)
        ).order_by('-in_fecha_creacion')[:50]  # Limitar a últimos 50 intentos
        
        historial_intentos = []
        for intento in intentos_generales:
            historial_intentos.append({
                'fecha': intento.in_fecha_creacion.strftime('%Y-%m-%d %H:%M'),
                'nota': float(intento.in_nota) if intento.in_nota else 0,
                'nivel': intento.fk_nivel.niv_nombre,
                'clase': intento.fk_matricula.fk_clase.cla_nombre
            })
        
        # Revertir para mostrar cronológicamente
        historial_intentos.reverse()
        
        context = {
            'total_clases': total_clases,
            'total_intentos': total_intentos,
            'promedio_general': promedio_general,
            'clases': clases,
            'historial_intentos': json.dumps(historial_intentos),
            'user': request.user,
            'titulo': 'Dashboard Estudiante'
        }
        # Mensaje de bienvenida seguro
        try:
            if not request.session.get('welcome_shown'):
                messages.success(request, f'Bienvenido al dashboard, {request.user.get_full_name() or request.user.username}')
                request.session['welcome_shown'] = True
        except Exception as e:
            logger.warning(f"No se pudo mostrar mensaje de bienvenida: {e}")
        # SIN CACHE para que siempre esté actualizado
        return render(request, 'masterestudiante/core/Index.html', context)
    except Exception as e:
        logger.error(f"Error en dashboard_docente: {e}")
        try:
            messages.error(request, 'Ocurrió un error al cargar el dashboard')
        except:
            pass
        return redirect('loguin_index')

@estudiante_required
def obtener_niveles_por_clase(request):
    """Endpoint AJAX para obtener niveles de una clase específica - SIN CACHE"""
    clase_id = request.GET.get('clase_id')
    
    print(f"DEBUG: Obteniendo niveles para clase_id: {clase_id}")  # Debug
    
    if not clase_id:
        return JsonResponse({'niveles': []})
    
    try:
        # SIN CACHE - Siempre datos frescos
        # Obtener niveles del módulo de esa clase
        clase = Clases.objects.select_related('fk_modulo').get(cla_id=clase_id)
        niveles = Niveles.objects.filter(
            fk_modulo=clase.fk_modulo,
            niv_estado=True
        ).order_by('orden')
        
        print(f"DEBUG: Niveles encontrados: {niveles.count()}")  # Debug
        
        niveles_data = []
        for nivel in niveles:
            niveles_data.append({
                'id': nivel.niv_id,
                'nombre': nivel.niv_nombre
            })
            print(f"DEBUG: Nivel: {nivel.niv_nombre}")  # Debug
        
        return JsonResponse({'niveles': niveles_data})
        
    except Exception as e:
        print(f"DEBUG ERROR: {str(e)}")  # Debug
        return JsonResponse({'error': str(e)}, status=400)

@estudiante_required
def obtener_estadisticas_filtradas(request):
    """Endpoint AJAX para obtener estadísticas filtradas - SIN CACHE"""
    clase_id = request.GET.get('clase_id')
    nivel_id = request.GET.get('nivel_id')
    
    print(f"🔍 DEBUG: clase_id={clase_id}, nivel_id={nivel_id}")
    
    try:
        # Obtener el estudiante
        persona = Personas.objects.get(fk_id_usuario=request.user)
        estudiante = Estudiantes.objects.get(fk_id_persona=persona)
        print(f"🧑 DEBUG: Estudiante encontrado: {estudiante}")
        
        # VERIFICAR TODAS LAS MATRÍCULAS DEL ESTUDIANTE
        todas_matriculas = Matriculas.objects.filter(
            fk_estudiante=estudiante,
            mat_estado=True
        )
        print(f"📚 DEBUG: Total matrículas activas: {todas_matriculas.count()}")
        for mat in todas_matriculas:
            print(f"   - Matrícula ID: {mat.mat_id}, Clase: {mat.fk_clase.cla_nombre} (ID: {mat.fk_clase.cla_id})")
        
        # Base de matrículas del estudiante
        matriculas_query = Matriculas.objects.filter(
            fk_estudiante=estudiante,
            mat_estado=True
        )
        
        # Aplicar filtros
        if clase_id:
            print(f"🔍 DEBUG: Filtrando por clase_id: {clase_id}")
            matriculas_query = matriculas_query.filter(fk_clase_id=clase_id)
            print(f"📊 DEBUG: Matrículas filtradas por clase: {matriculas_query.count()}")
            
            # VERIFICAR QUE LA MATRÍCULA EXISTE
            if matriculas_query.count() == 0:
                print(f"❌ DEBUG: NO se encontró matrícula para clase_id={clase_id}")
                print("   Clases disponibles:")
                for mat in todas_matriculas:
                    print(f"   - Clase ID: {mat.fk_clase.cla_id}")
                return JsonResponse({
                    'total_intentos': 0,
                    'promedio': 0,
                    'historial': [],
                    'error': f'No hay matrícula para la clase {clase_id}'
                })
        
        matriculas_ids = list(matriculas_query.values_list('mat_id', flat=True))
        print(f"🆔 DEBUG: IDs de matrículas a usar: {matriculas_ids}")
        
        # VERIFICAR LA ESTRUCTURA DE LA TABLA IntentoNivel
        print(f"🔍 DEBUG: Verificando modelo IntentoNivel...")
        print(f"   Campos del modelo: {[field.name for field in IntentoNivel._meta.fields]}")
        
        # Verificar el primary key
        pk_field = IntentoNivel._meta.pk
        print(f"   Primary key: {pk_field.name}")
        
        # VERIFICAR DATOS CRUDOS
        print(f"🗄️ DEBUG: Verificando datos crudos en base de datos...")
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM intento_nivel")
            total_intentos_db = cursor.fetchone()[0]
            print(f"   Total registros en tabla intento_nivel: {total_intentos_db}")
            
            cursor.execute(f"SELECT COUNT(*) FROM intento_nivel WHERE fk_matricula_id = {matriculas_ids[0] if matriculas_ids else 'NULL'}")
            intentos_matricula = cursor.fetchone()[0] if matriculas_ids else 0
            print(f"   Intentos para matrícula {matriculas_ids[0] if matriculas_ids else 'N/A'}: {intentos_matricula}")
            
            # Mostrar algunos registros
            cursor.execute("SELECT id, fk_matricula_id, in_nota FROM intento_nivel LIMIT 5")
            registros = cursor.fetchall()
            print(f"   Primeros 5 registros:")
            for reg in registros:
                print(f"     ID: {reg[0]}, Matrícula: {reg[1]}, Nota: {reg[2]}")
        
        # VERIFICAR INTENTOS POR MATRÍCULA - MÁS DETALLADO
        print(f"🔎 DEBUG: Verificando intentos detalladamente...")
        for mat_id in matriculas_ids:
            intentos_por_mat = IntentoNivel.objects.filter(fk_matricula_id=mat_id)
            print(f"   - Matrícula {mat_id}: {intentos_por_mat.count()} intentos")
            
            # Mostrar algunos intentos si existen
            for i, intento in enumerate(intentos_por_mat[:3]):
                print(f"     Intento {i+1}: ID={intento.pk}, Nota={intento.in_nota}, Nivel={intento.fk_nivel.niv_nombre}, Fecha={intento.in_fecha_creacion}")
        
        # VERIFICAR TODOS LOS INTENTOS DEL ESTUDIANTE
        print(f"🔍 DEBUG: Verificando TODOS los intentos del estudiante...")
        todas_matriculas_ids = list(todas_matriculas.values_list('mat_id', flat=True))
        todos_intentos = IntentoNivel.objects.filter(fk_matricula_id__in=todas_matriculas_ids)
        print(f"📊 DEBUG: Total intentos del estudiante: {todos_intentos.count()}")
        
        for intento in todos_intentos:
            matricula_clase = intento.fk_matricula.fk_clase.cla_nombre
            print(f"   Intento ID={intento.pk}: Matrícula={intento.fk_matricula_id}, Clase={matricula_clase}, Nota={intento.in_nota}")
        
        # VERIFICAR PROBLEMA DE FOREIGN KEY
        print(f"🔗 DEBUG: Verificando foreign keys...")
        for mat_id in matriculas_ids:
            print(f"   Buscando intentos con fk_matricula_id={mat_id}")
            intentos_direct = IntentoNivel.objects.filter(fk_matricula_id=mat_id)
            intentos_fk = IntentoNivel.objects.filter(fk_matricula__mat_id=mat_id)
            print(f"   - Con fk_matricula_id: {intentos_direct.count()}")
            print(f"   - Con fk_matricula__mat_id: {intentos_fk.count()}")
            
            if intentos_direct.count() != intentos_fk.count():
                print(f"   ⚠️  DIFERENCIA DETECTADA!")
        
        # Calcular intentos - PROBANDO AMBAS FORMAS
        intentos_query1 = IntentoNivel.objects.filter(fk_matricula_id__in=matriculas_ids)
        intentos_query2 = IntentoNivel.objects.filter(fk_matricula__mat_id__in=matriculas_ids)
        
        print(f"🎯 DEBUG: Intentos método 1 (fk_matricula_id__in): {intentos_query1.count()}")
        print(f"🎯 DEBUG: Intentos método 2 (fk_matricula__mat_id__in): {intentos_query2.count()}")
        
        # Usar el método que funcione
        if intentos_query1.count() > 0:
            intentos_query = intentos_query1
            print("✅ Usando método 1")
        else:
            intentos_query = intentos_query2
            print("✅ Usando método 2")
        print(f"🎯 DEBUG: Intentos base (sin filtro nivel): {intentos_query.count()}")
        
        if nivel_id:
            print(f"🔍 DEBUG: Filtrando por nivel_id: {nivel_id}")
            intentos_query = intentos_query.filter(fk_nivel_id=nivel_id)
            print(f"📊 DEBUG: Intentos filtrados por nivel: {intentos_query.count()}")
        
        total_intentos = intentos_query.count()
        print(f"📈 DEBUG: Total intentos final: {total_intentos}")
        
        # Calcular promedio
        if nivel_id:
            # Si es por nivel específico, obtener la mejor nota de ese nivel
            mejor_nota = intentos_query.aggregate(Max('in_nota'))['in_nota__max']
            promedio = float(mejor_nota) if mejor_nota else 0
            print(f"🏆 DEBUG: Mejor nota del nivel: {promedio}")
        else:
            # Si es por clase o general, calcular promedio de mejores notas por nivel
            avances_query = Avance_Matriculados.objects.filter(
                fk_matricula_id__in=matriculas_ids,
                avm_nota_final__isnull=False
            )
            
            if clase_id:
                # Filtrar por niveles de la clase seleccionada
                clase = Clases.objects.select_related('fk_modulo').get(cla_id=clase_id)
                niveles_ids = Niveles.objects.filter(
                    fk_modulo=clase.fk_modulo
                ).values_list('niv_id', flat=True)
                print(f"🎯 DEBUG: Niveles del módulo {clase.fk_modulo.mod_nombre}: {list(niveles_ids)}")
                avances_query = avances_query.filter(fk_nivel_id__in=niveles_ids)
            
            avances_count = avances_query.count()
            print(f"📊 DEBUG: Avances encontrados: {avances_count}")
            
            promedio_calc = avances_query.aggregate(Avg('avm_nota_final'))['avm_nota_final__avg']
            promedio = round(promedio_calc, 2) if promedio_calc else 0
            print(f"📊 DEBUG: Promedio calculado: {promedio}")
        
        # Obtener historial para gráfico
        intentos_historial = intentos_query.select_related(
            'fk_nivel',
            'fk_matricula__fk_clase'
        ).order_by('-in_fecha_creacion')[:30]
        
        print(f"📈 DEBUG: Intentos para historial: {intentos_historial.count()}")
        
        historial = []
        for i, intento in enumerate(reversed(intentos_historial)):
            dato_historial = {
                'fecha': intento.in_fecha_creacion.strftime('%Y-%m-%d %H:%M'),
                'nota': float(intento.in_nota) if intento.in_nota else 0,
                'nivel': intento.fk_nivel.niv_nombre,
                'clase': intento.fk_matricula.fk_clase.cla_nombre
            }
            historial.append(dato_historial)
            if i < 3:  # Solo mostrar los primeros 3 en debug
                print(f"   Historial {i+1}: {dato_historial}")
        
        result = {
            'total_intentos': total_intentos,
            'promedio': promedio,
            'historial': historial
        }
        
        print(f"✅ DEBUG: Resultado final - intentos: {total_intentos}, promedio: {promedio}, historial: {len(historial)} items")
        
        return JsonResponse(result)
        
    except Exception as e:
        print(f"❌ DEBUG ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=400)