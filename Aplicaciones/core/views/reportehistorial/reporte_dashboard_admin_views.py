from django.http import HttpResponse
from ...decorators import admin_required
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods
import weasyprint
from ...models import Clases, Avance_Matriculados
from django.db.models import Avg

# METODO PARA CREAR REPORTE GENERAL (PDF) DE LOS MÓDULOS Y PROMEDIO TOTAL
@admin_required
@require_http_methods(["GET"])
def reporte_dashboard_modulos_admin(request):
    try:
        modulo_id = request.GET.get('modulo_id')
        if modulo_id:
            clases = Clases.objects.filter(fk_modulo_id=modulo_id)
        else:
            clases = Clases.objects.all()
        datos = []
        total = 0
        count = 0
        for clase in clases:
            promedio = Avance_Matriculados.objects.filter(
                fk_matricula__fk_clase=clase
            ).aggregate(promedio=Avg('avm_nota_final'))['promedio']
            if promedio is not None:
                docente = clase.fk_docente.fk_id_persona.fk_id_usuario.get_full_name() if clase.fk_docente else "Sin Docente"
                datos.append({
                    'clase': clase.cla_nombre,
                    'docente': docente,
                    'promedio': round(promedio, 2)
                })
                total += promedio
                count += 1
        promedio_general = round(total / count, 2) if count else 0
        html_string = render_to_string('reportes/pdf_dashboard_modulos_admin.html', {
            'datos': datos,
            'promedio_general': promedio_general
        })
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="reporte_dashboard.pdf"'
        weasyprint.HTML(string=html_string).write_pdf(response)
        return response
    except Exception as e:
        return HttpResponse(f"Error al generar el reporte: {str(e)}")
