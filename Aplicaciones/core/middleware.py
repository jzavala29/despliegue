from django.shortcuts import redirect
from django.urls import resolve, Resolver404
from django.contrib import messages
from django.http import JsonResponse
import logging

logger = logging.getLogger('Aplicaciones.core.views')

class LoginAndNoCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

        # Nombres de URL públicas (no requieren autenticación)
        self.exempt_urls = [
            'loguin_index',
            'loguin_index_alt',
            'enviar_codigo',
            'verificar_codigo',
            'nueva_contrasena',  # ✅ CRÍTICO: Asegurar que esté aquí
            'iniciar_sesion',
            'cerrar_sesion',
            'admin:login',
            'admin:logout',
            'admin:index',
            'error_404',
            'service_worker',
            'manifest',
        ]

        # Paths adicionales permitidos directamente (por si no hay url_name)
        self.exempt_paths = [
            '/loguin/',
            '/enviar_codigo/',
            '/verificar_codigo/',
            '/nueva_contrasena/',  # ✅ CRÍTICO: Asegurar que esté aquí también
        ]

        # URLs protegidas y los roles requeridos para acceder
        self.protected_urls = {
            'core_admin': ['Administradores'],
            'obtener_datos_admin': ['Administradores'],
            'core_docente': ['Docentes'],
            'core_estudiante': ['Estudiantes'],
        }

    def __call__(self, request):
        try:
            resolved = resolve(request.path_info)
            current_url = resolved.url_name
        except Resolver404:
            logger.warning(f"URL no encontrada: {request.path_info}")
            response = self.get_response(request)
            return self.add_no_cache_headers(response)

        # 🔧 SOLUCIÓN 1: Logging mejorado para debugging
        logger.info(f"=== MIDDLEWARE DEBUG ===")
        logger.info(f"Path: {request.path_info}")
        logger.info(f"URL Name: {current_url}")
        logger.info(f"Method: {request.method}")
        logger.info(f"User: {request.user}")
        logger.info(f"Is authenticated: {request.user.is_authenticated}")
        logger.info(f"Is AJAX: {request.headers.get('X-Requested-With') == 'XMLHttpRequest'}")

        # Determinar si la URL es pública
        is_public = (
            (current_url in self.exempt_urls) or
            (request.path_info in self.exempt_paths) or
            (request.path_info.startswith('/admin/')) or  # ✅ SOLUCIÓN 2: Permitir admin paths
            (current_url and current_url.startswith('admin:'))  # ✅ Admin URLs
        )

        if is_public:
            logger.info(f"✅ Ruta pública permitida: {request.path_info} (nombre: {current_url})")
            response = self.get_response(request)
            return self.add_no_cache_headers(response)

        # Verificar si el usuario está autenticado
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        user = request.user

        if not user.is_authenticated:
            logger.warning(f"❌ Usuario no autenticado intentando acceder a: {current_url or request.path_info}")
            if is_ajax:
                return JsonResponse({
                    'success': False,
                    'error': 'Sesión expirada. Por favor, inicia sesión nuevamente.',
                    'redirect': True,
                    'redirect_url': '/loguin/'
                }, status=401)
            else:
                return redirect('loguin_index')

        # Verificar permisos por rol si la URL está protegida
        permiso = self.check_permissions(request, current_url, is_ajax)
        if permiso:
            return permiso

        logger.info(f"✅ Acceso permitido para {user.username} a {current_url or request.path_info}")
        response = self.get_response(request)
        return self.add_no_cache_headers(response)

    def check_permissions(self, request, current_url, is_ajax=False):
        """Verificar si el usuario tiene permisos para la URL actual"""
        if current_url not in self.protected_urls:
            logger.debug(f"URL {current_url} no requiere protección específica")
            return None  # No requiere protección

        required_roles = self.protected_urls[current_url]
        user = request.user

        # Superusuario tiene acceso completo
        if user.is_superuser:
            logger.debug(f"Superuser {user.username} accediendo a {current_url}")
            return None

        user_groups = list(user.groups.values_list('name', flat=True))
        has_permission = any(role in user_groups for role in required_roles)

        if has_permission:
            logger.debug(f"Usuario {user.username} con roles {user_groups} accede a {current_url}")
            return None
        else:
            logger.warning(f"Usuario {user.username} sin permisos para {current_url}. Grupos: {user_groups}, Requeridos: {required_roles}")
            if is_ajax:
                return JsonResponse({
                    'success': False,
                    'error': f'No tienes permisos para acceder a esta página. Roles requeridos: {", ".join(required_roles)}',
                    'redirect': True,
                    'redirect_url': '/loguin/'
                }, status=403)
            else:
                try:
                    messages.error(request, f'No tienes permisos para acceder a esta página. Roles requeridos: {", ".join(required_roles)}')
                except Exception as e:
                    logger.error(f"Error al agregar mensaje: {e}")
                return redirect('loguin_index')

    def add_no_cache_headers(self, response):
        """Agregar encabezados para evitar caché"""
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response