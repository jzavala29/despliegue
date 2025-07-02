from django.shortcuts import get_object_or_404, render
from ...models import Estudiantes, Matriculas,Niveles,IntentoNivel
from ...decorators import estudiante_required
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime


@estudiante_required
def reporte_estudiante_index(request):
    estudiante = Estudiantes.objects.get(fk_id_persona__fk_id_usuario=request.user)

    # Traer todas las clases del estudiante (con módulo incluido)
    matriculas = Matriculas.objects.filter(
        fk_estudiante=estudiante
    ).select_related('fk_clase__fk_modulo')

    # Construir estructura: módulo + clase + niveles + matrícula
    modulos_con_niveles = []
    for matricula in matriculas:
        modulo = matricula.fk_clase.fk_modulo
        clase = matricula.fk_clase
        niveles = modulo.niveles.filter(niv_estado=True).order_by('orden')
        
        modulos_con_niveles.append({
            'modulo': modulo,
            'clase': clase,
            'niveles': niveles,
            'matricula': matricula  # 👈 aquí la agregamos
        })

    contexto = {
        'modulos_con_niveles': modulos_con_niveles
    }
    return render(request, 'masterestudiante/reporte/Index.html', contexto)


@estudiante_required
def reporte_pdf_nivel(request, matricula_id, nivel_id):
    estudiante = Estudiantes.objects.get(fk_id_persona__fk_id_usuario=request.user)

    matricula = get_object_or_404(Matriculas, pk=matricula_id, fk_estudiante=estudiante)
    nivel = get_object_or_404(Niveles, pk=nivel_id)
    intentos = IntentoNivel.objects.filter(fk_matricula=matricula, fk_nivel=nivel)

    if intentos.exists():
        notas = [i.in_nota for i in intentos if i.in_nota is not None]
        promedio = sum(notas) / len(notas) if notas else 0
        promedio = Decimal(promedio).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    else:
        promedio = None

    context = {
        'estudiante': estudiante,
        'matricula': matricula,
        'nivel': nivel,
        'intentos': intentos,
        'promedio': promedio,
        'fecha_reporte': datetime.now()
    }

    html_string = render_to_string('masterestudiante/reporte/Reporte_Nivel_pdf.html', context)
    html = HTML(string=html_string, base_url=request.build_absolute_uri())
    pdf = html.write_pdf()

    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="reporte_nivel_{nivel.niv_id}.pdf"'
    return response