import logging
from django.http import JsonResponse,HttpResponse
from django.shortcuts import redirect, get_object_or_404
from ...decorators import admin_required
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from datetime import datetime 
import weasyprint # Libreria para generar PDF
from ...models import Modulos,Clases, Avance_Matriculados
from django.db.models import Avg

# METODO PARA CREAR REPORTE GENERAL (PDF) DE LOS MÓDULOS Y PROMEDIO TOTAL
@admin_required
@require_http_methods(["GET"]) # Solo aceptar solicitudes GET
def reporte_dashboard_modulos_admin(request):
    try:
        modulo_id = request.GET.get('modulo_id') # Obtener el ID del módulo enviado por GET
        # Si no se proporciona el módulo, regresar al dashboard
        if not modulo_id:
            return JsonResponse({'success': False, 'message': 'Debe seleccionar un módulo para generar el reporte.'})
        # Obtener el módulo
        modulo = get_object_or_404(Modulos, pk=modulo_id)
        if not modulo:
            return JsonResponse({'success': False, 'message': 'El módulo seleccionado no existe.'})
        # Filtrar las clases del módulo seleccionado
        clases = Clases.objects.filter(fk_modulo_id=modulo_id)
        if not clases.exists():
            return JsonResponse({'success': False, 'message': 'No hay clases asociadas al módulo seleccionado.'})
        datos = []
        suma_promedios = 0
        total_clases = 0
        for clase in clases:
            try:
                # Obtener el promedio de la clase
                avance = Avance_Matriculados.objects.filter(fk_matricula__fk_clase=clase)
                promedio_clase = avance.aggregate(promedio=Avg('avm_nota_final'))['promedio']
                # Si el promedio no es None, agregarlo a la lista
                if promedio_clase is not None:
                    total_clases +=1
                    suma_promedios += promedio_clase
                    # Verificar si la relación de docente existe correctamente
                    docente_nombre = "Sin docente asignado"
                    if hasattr(clase, 'fk_docente') and clase.fk_docente:
                        persona = getattr(clase.fk_docente, 'fk_id_persona', None)
                        if persona and hasattr(persona, 'fk_id_usuario') and persona.fk_id_usuario:
                            docente_nombre = persona.fk_id_usuario.get_full_name() or persona.fk_id_usuario.username
                    # Agregar datos de la clase
                    datos.append({
                        'clase': clase.cla_nombre,
                        'docente': docente_nombre,
                        'promedio': round(promedio_clase, 2)
                    })
            except Exception as e:
                continue # Continuar con la siguiente clase si falla esta
       # Calcular el promedio general
        if total_clases == 0:
            promedio_general = 0
        else:
            promedio_general = round(suma_promedios / total_clases, 2) # Calcular el promedio general
        # Preparar el contexto para el PDF
        contexto = {
            'datos': datos,
            'modulo': modulo,
            'promedio_general': promedio_general,
            'fecha': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }
        # Renderizar el contenido HTML para el PDF usando una plantilla
        html_string = render_to_string('reportes/pdf_dashboard_modulos_admin.html', contexto)
        # Crear el PDF con weasyprint
        pdf_file = weasyprint.HTML(string=html_string).write_pdf()
        # Preparar la respuesta HTTP con el PDF para descarga
        response = HttpResponse(pdf_file, content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="Reporte_{modulo.mod_nombre}.pdf"'  # Mostrar en navegador (no descarga automática)
        return response  # Devolver el PDF para que el navegador lo descargue
    except Exception as e:
        return JsonResponse({'success': False, 'message': 'Ocurrió un error al generar el reporte.'})
