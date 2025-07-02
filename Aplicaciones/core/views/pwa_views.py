from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import cache_control
from django.contrib.staticfiles import finders
from django.shortcuts import render

@require_http_methods(["GET"])
@cache_control(max_age=86400)  # Cache por 24 horas
def manifest_json(request):
    manifest = {
        "name": "Mathe Kids - Matemáticas para Niños",
        "short_name": "MatheKids",
        "description": "Aplicación educativa de matemáticas para niños",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#4285f4",
        "orientation": "portrait-primary",
        "scope": "/",
        "lang": "es-EC",
        "categories": ["education", "kids", "mathematics"],
        "icons": [
            {
                "src": "/static/pwa/icon-48x48.png",
                "sizes": "48x48",
                "type": "image/png",
                "purpose": "maskable any"
            },
            {
                "src": "/static/pwa/icon-72x72.png",
                "sizes": "72x72",
                "type": "image/png",
                "purpose": "maskable any"
            },
            {
                "src": "/static/pwa/icon-96x96.png",
                "sizes": "96x96",
                "type": "image/png",
                "purpose": "maskable any"
            },
            {
                "src": "/static/pwa/icon-144x144.png",
                "sizes": "144x144",
                "type": "image/png",
                "purpose": "maskable any"
            },
            {
                "src": "/static/pwa/icon-192x192.png",
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "maskable any"
            },
            {
                "src": "/static/pwa/icon-512x512.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable any"
            }
        ]
    }
    return JsonResponse(manifest)

@require_http_methods(["GET"])
@cache_control(max_age=86400)
def service_worker(request):
    # Servir el service worker desde static files
    sw_path = finders.find('pwa/sw.js')
    if sw_path:
        with open(sw_path, 'r', encoding='utf-8') as f:
            content = f.read()
        return HttpResponse(content, content_type='application/javascript')
    else:
        return HttpResponse('', status=404)
    
    
    
def offline_view(request):
    return render(request, 'offline/Offline.html')