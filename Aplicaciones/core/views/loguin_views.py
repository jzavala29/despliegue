import traceback
import json
import logging
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.db.models import Q
from django.core.mail import send_mail, BadHeaderError
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import timedelta
import random
import re

# Configurar logging
logger = logging.getLogger('Aplicaciones.core.views')

# FUNCIÓN AUXILIAR PARA OBTENER URL DE REDIRECCIÓN SEGÚN EL ROL
def get_redirect_url_by_role(user):
    """Retorna la URL de redirección según el rol del usuario"""
    if user.is_superuser:
        return 'admin:index'
    elif user.groups.filter(name='Administradores').exists():
        return 'core_admin'
    elif user.groups.filter(name='Docentes').exists():
        return 'core_docente'
    elif user.groups.filter(name='Estudiantes').exists():
        return 'core_estudiante'
    else:
        return None

# FUNCIÓN AUXILIAR PARA REDIRIGIR SEGÚN EL ROL
def redirect_by_role(user, request):
    """Redirige al usuario según su rol/grupo"""
    redirect_url = get_redirect_url_by_role(user)
    
    if redirect_url:
        return redirect(redirect_url)
    else:
        logout(request)
        messages.error(request, 'Tu cuenta no tiene permisos asignados. Contacta al administrador.')
        logger.warning(f"Usuario sin rol asignado deslogueado: {user.username}")
        return redirect('loguin_index')

# VISTA DE INICIO DE SESION
def index(request):
    if request.user.is_authenticated:
        return redirect_by_role(request.user, request)
    return render(request, 'loguin/Index.html')

# METODO PARA INICIAR SESION
@csrf_protect
@require_http_methods(["GET", "POST"])
def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect_by_role(request.user, request)
    
    if request.method == 'GET':
        return render(request, 'loguin/Index.html')
    
    try:
        identificador = request.POST.get('identificador', '').strip()
        clave = request.POST.get('password', '').strip()
        
        if not identificador or not clave:
            error_msg = 'Usuario/email y contraseña son requeridos'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'estado': False, 'mensaje': error_msg}, status=400)
            else:
                messages.error(request, error_msg)
                return render(request, 'loguin/Index.html')
        
        usuario = None
        try:
            usuario = User.objects.get(
                Q(username=identificador) | Q(email=identificador)
            )
        except User.DoesNotExist:
            logger.warning(f"Intento de login fallido: usuario/email '{identificador}' no encontrado")
            error_msg = 'Usuario, email o contraseña incorrectos'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'estado': False, 'mensaje': error_msg}, status=401)
            else:
                messages.error(request, error_msg)
                return render(request, 'loguin/Index.html')
        except User.MultipleObjectsReturned:
            logger.error(f"Múltiples usuarios encontrados para '{identificador}'")
            error_msg = 'Error en la configuración de usuarios'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'estado': False, 'mensaje': error_msg}, status=500)
            else:
                messages.error(request, error_msg)
                return render(request, 'loguin/Index.html')
        
        if not usuario.is_active:
            logger.warning(f"Intento de login con usuario inactivo: {usuario.username}")
            error_msg = 'Esta cuenta está desactivada'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'estado': False, 'mensaje': error_msg}, status=401)
            else:
                messages.error(request, error_msg)
                return render(request, 'loguin/Index.html')
        
        usuario_autenticado = authenticate(request, username=usuario.username, password=clave)
        
        if usuario_autenticado is not None:
            redirect_url_name = get_redirect_url_by_role(usuario_autenticado)
            
            if not redirect_url_name:
                logger.warning(f"Intento de login de usuario sin rol: {usuario_autenticado.username}")
                error_msg = 'Tu cuenta no tiene permisos asignados. Contacta al administrador.'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'estado': False, 'mensaje': error_msg}, status=403)
                else:
                    messages.error(request, error_msg)
                    return render(request, 'loguin/Index.html')
            
            login(request, usuario_autenticado)
            logger.info(f"Login exitoso para usuario: {usuario_autenticado.username}")
            
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'estado': True, 
                    'mensaje': 'Login exitoso',
                    'redirect_url': redirect_url_name
                })
            else:
                return redirect(redirect_url_name)
        else:
            logger.warning(f"Credenciales incorrectas para usuario: {identificador}")
            error_msg = 'Usuario o contraseña incorrectos'
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'estado': False, 'mensaje': error_msg}, status=401)
            else:
                messages.error(request, error_msg)
                return render(request, 'loguin/Index.html')
            
    except Exception as e:
        logger.error(f"Error en iniciar_sesion: {str(e)}\n{traceback.format_exc()}")
        error_msg = 'Ocurrió un error interno, intenta nuevamente'
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'estado': False, 'mensaje': error_msg}, status=500)
        else:
            messages.error(request, error_msg)
            return render(request, 'loguin/Index.html')

# METODO PARA CERRAR SESION
@login_required
def cerrar_sesion(request):
    """Cerrar sesión del usuario"""
    username = request.user.username if request.user.is_authenticated else "Usuario desconocido"
    logout(request)
    logger.info(f"Logout exitoso para usuario: {username}")
    
    if hasattr(request, '_messages'):
        list(messages.get_messages(request))
    
    response = redirect('loguin_index')
    response.delete_cookie('sessionid')
    response.delete_cookie('csrftoken')
    
    return response

# VISTA PARA MANEJAR ERRORES 404
def error_404(request):
    return render(request, 'pages/Page_404.html', status=404)

# FUNCIONES AUXILIARES PARA LA RECUPERACIÓN DE CONTRASEÑA
def is_valid_email(email):
    """Valida el formato del email"""
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(email_pattern, email) is not None

def generate_verification_code():
    """Genera un código de verificación de 6 dígitos"""
    return str(random.randint(100000, 999999))

def is_code_expired(session, timeout_minutes=10):
    """Verifica si el código ha expirado"""
    code_time = session.get('codigo_timestamp')
    if not code_time:
        return True
    
    code_time = timezone.datetime.fromisoformat(code_time)
    return timezone.now() - code_time > timedelta(minutes=timeout_minutes)

def clean_expired_session_data(session):
    """Limpia datos de sesión expirados"""
    keys_to_remove = ['codigo_verificacion', 'usuario_id_reset', 'codigo_timestamp', 'codigo_intentos']
    for key in keys_to_remove:
        if key in session:
            del session[key]





# VISTA PARA ENVIAR CÓDIGO DE VERIFICACIÓN - CORREGIDA
@csrf_exempt
@require_http_methods(["POST"])
def enviar_codigo(request):
    try:
        logger.info("=== INICIANDO ENVÍO DE CÓDIGO ===")
        
        email = request.POST.get('email', '').strip().lower()
        logger.info(f"Email recibido: '{email}'")
        
        # Validaciones básicas
        if not email:
            logger.warning("Email vacío recibido")
            return JsonResponse({
                'success': False, 
                'error': 'El correo electrónico es requerido.'
            }, status=400)
        
        if not is_valid_email(email):
            logger.warning(f"Email inválido: {email}")
            return JsonResponse({
                'success': False, 
                'error': 'Por favor, ingresa un correo electrónico válido.'
            }, status=400)
        
        # Buscar usuario por email
        try:
            user = User.objects.get(email=email, is_active=True)
            logger.info(f"Usuario encontrado: {user.username} (ID: {user.id})")
        except User.DoesNotExist:
            logger.warning(f"Usuario no encontrado para email: {email}")
            return JsonResponse({
                'success': False, 
                'error': 'No se encontró una cuenta activa registrada con ese correo electrónico.'
            }, status=404)
        
        # Generar nuevo código
        codigo = generate_verification_code()
        logger.info(f"Código generado: {codigo}")
        
        # LIMPIAR DATOS ANTERIORES DE SESIÓN
        clean_expired_session_data(request.session)
        
        # Guardar en sesión con timestamp
        request.session['codigo_verificacion'] = codigo
        request.session['usuario_id_reset'] = user.id
        request.session['codigo_timestamp'] = timezone.now().isoformat()
        request.session['codigo_intentos'] = 0
        request.session['codigo_verificado'] = False
        request.session['email_verificado'] = email  # Guardar email también
        
        # FORZAR GUARDADO DE SESIÓN
        request.session.save()
        
        logger.info(f"Datos guardados en sesión - Usuario ID: {user.id}")
        logger.info(f"Sesión completa: {dict(request.session)}")
        
        # Preparar el mensaje del correo
        nombre_usuario = user.first_name or user.username
        asunto = 'Código de Recuperación de Contraseña - Sistema Matemáticas'
        mensaje = f"""
Hola {nombre_usuario},

Has solicitado recuperar tu contraseña para el Sistema Matemáticas.

Tu código de verificación es: {codigo}

Este código es válido por 10 minutos y solo puede usarse una vez.

Si no solicitaste este cambio, por favor ignora este mensaje.

Saludos,
Equipo del Sistema Matemáticas
        """.strip()
        
        try:
            # Enviar email
            send_mail(
                subject=asunto,
                message=mensaje,
                from_email='sistema.matematicas@tudominio.com',
                recipient_list=[email],
                fail_silently=False,
            )
            
            logger.info(f"Código de recuperación enviado exitosamente a: {email}")
            
            return JsonResponse({
                'success': True,
                'nombre': nombre_usuario,
                'user_id': user.id,
                'message': 'Código enviado correctamente a tu correo electrónico.'
            })
            
        except BadHeaderError:
            logger.error(f"BadHeaderError al enviar correo a: {email}")
            return JsonResponse({
                'success': False, 
                'error': 'Error en el encabezado del correo. Intenta nuevamente.'
            }, status=500)
        except Exception as e:
            logger.error(f"Error al enviar correo a {email}: {str(e)}")
            return JsonResponse({
                'success': False, 
                'error': 'Error al enviar el correo electrónico. Verifica tu conexión a internet e intenta nuevamente.'
            }, status=500)
    
    except Exception as e:
        logger.error(f"Error general en enviar_codigo: {str(e)}\n{traceback.format_exc()}")
        return JsonResponse({
            'success': False, 
            'error': 'Error interno del servidor. Intenta nuevamente más tarde.'
        }, status=500)

# VISTA PARA VERIFICAR CÓDIGO - CORREGIDA
@csrf_exempt
@require_http_methods(["POST"])
def verificar_codigo(request):
    try:
        logger.info("=== INICIANDO VERIFICACIÓN DE CÓDIGO ===")
        
        codigo_ingresado = request.POST.get('codigo', '').strip()
        logger.info(f"Código ingresado: '{codigo_ingresado}'")
        
        # Validaciones básicas
        if not codigo_ingresado:
            logger.warning("Código vacío")
            return JsonResponse({
                'success': False, 
                'error': 'Por favor, ingresa el código de verificación.'
            }, status=400)
        
        if len(codigo_ingresado) != 6 or not codigo_ingresado.isdigit():
            logger.warning(f"Código con formato incorrecto: {codigo_ingresado}")
            return JsonResponse({
                'success': False, 
                'error': 'El código debe ser de 6 dígitos numéricos.'
            }, status=400)
        
        # Verificar si hay datos de sesión
        codigo_guardado = request.session.get('codigo_verificacion')
        usuario_id = request.session.get('usuario_id_reset')
        
        logger.info(f"Código guardado en sesión: '{codigo_guardado}'")
        logger.info(f"Usuario ID en sesión: {usuario_id}")
        logger.info(f"Sesión completa: {dict(request.session)}")
        
        if not codigo_guardado or not usuario_id:
            logger.warning("Datos de sesión faltantes")
            return JsonResponse({
                'success': False, 
                'error': 'Sesión expirada. Por favor, solicita un nuevo código.'
            }, status=400)
        
        # Verificar si el código ha expirado
        if is_code_expired(request.session):
            logger.warning("Código expirado")
            clean_expired_session_data(request.session)
            return JsonResponse({
                'success': False, 
                'error': 'El código ha expirado. Por favor, solicita uno nuevo.'
            }, status=400)
        
        # Controlar intentos fallidos
        intentos = request.session.get('codigo_intentos', 0)
        logger.info(f"Intentos actuales: {intentos}")
        
        if intentos >= 3:
            logger.warning(f"Demasiados intentos para usuario ID: {usuario_id}")
            clean_expired_session_data(request.session)
            return JsonResponse({
                'success': False, 
                'error': 'Demasiados intentos fallidos. Por favor, solicita un nuevo código.'
            }, status=400)
        
        # Verificar el código
        if codigo_ingresado == codigo_guardado:
            logger.info("✅ CÓDIGO CORRECTO")
            
            # Código correcto - resetear intentos y marcar como verificado
            request.session['codigo_intentos'] = 0
            request.session['codigo_verificado'] = True
            
            # FORZAR GUARDADO DE SESIÓN
            request.session.save()
            
            logger.info(f"Código verificado correctamente para usuario ID: {usuario_id}")
            logger.info(f"Estado de verificación guardado: {request.session.get('codigo_verificado')}")
            
            return JsonResponse({
                'success': True,
                'message': 'Código verificado correctamente.'
            })
        else:
            logger.warning("❌ CÓDIGO INCORRECTO")
            
            # Código incorrecto - incrementar intentos
            request.session['codigo_intentos'] = intentos + 1
            request.session.save()  # Guardar incremento de intentos
            
            intentos_restantes = 3 - (intentos + 1)
            
            logger.warning(f"Código incorrecto para usuario ID: {usuario_id}, intentos: {intentos + 1}")
            
            if intentos_restantes > 0:
                return JsonResponse({
                    'success': False, 
                    'error': f'Código incorrecto. Te quedan {intentos_restantes} intentos.'
                }, status=400)
            else:
                clean_expired_session_data(request.session)
                return JsonResponse({
                    'success': False, 
                    'error': 'Código incorrecto. Has agotado tus intentos. Solicita un nuevo código.'
                }, status=400)
    
    except Exception as e:
        logger.error(f"Error en verificar_codigo: {str(e)}\n{traceback.format_exc()}")
        return JsonResponse({
            'success': False, 
            'error': 'Error interno del servidor. Intenta nuevamente.'
        }, status=500)

# VISTA PARA CAMBIAR CONTRASEÑA - COMPLETAMENTE CORREGIDA
@csrf_exempt
@require_http_methods(["POST"])
def nueva_contrasena(request):
    """Vista para cambiar contraseña después de verificación de código"""
    
    try:
        logger.info("=== INICIANDO CAMBIO DE CONTRASEÑA EN VISTA ===")
        logger.info(f"Método: {request.method}")
        logger.info(f"Content-Type: {request.content_type}")
        logger.info(f"Headers: {dict(request.headers)}")
        
        # Verificar que sea una petición AJAX
        if not request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            logger.warning("⚠️ No es petición AJAX")
        
        # Obtener datos del formulario
        new_password1 = request.POST.get('new_password1', '').strip()
        new_password2 = request.POST.get('new_password2', '').strip()
        
        logger.info(f"Password1 length: {len(new_password1)}")
        logger.info(f"Password2 length: {len(new_password2)}")
        
        # Validaciones básicas
        if not new_password1 or not new_password2:
            logger.error("❌ Contraseñas vacías")
            return JsonResponse({
                'success': False,
                'error': 'Por favor, completa ambos campos de contraseña.'
            })
        
        if new_password1 != new_password2:
            logger.error("❌ Contraseñas no coinciden")
            return JsonResponse({
                'success': False,
                'error': 'Las contraseñas no coinciden.'
            })
        
        if len(new_password1) < 6:
            logger.error("❌ Contraseña muy corta")
            return JsonResponse({
                'success': False,
                'error': 'La contraseña debe tener al menos 6 caracteres.'
            })
        
        # CRÍTICO: Verificar el estado de la sesión
        logger.info("=== VERIFICANDO SESIÓN ===")
        logger.info(f"Sesión completa: {dict(request.session)}")
        
        # Verificar si el código fue verificado
        codigo_verificado = request.session.get('codigo_verificado', False)
        usuario_id_reset = request.session.get('usuario_id_reset')
        email_verificado = request.session.get('email_verificado')
        
        logger.info(f"Código verificado: {codigo_verificado}")
        logger.info(f"Usuario ID: {usuario_id_reset}")
        logger.info(f"Email verificado: {email_verificado}")
        
        if not codigo_verificado:
            logger.error("❌ Código no verificado")
            return JsonResponse({
                'success': False,
                'error': 'Código de verificación no válido. Inicia el proceso nuevamente.'
            })
        
        if not usuario_id_reset:
            logger.error("❌ Usuario ID no encontrado en sesión")
            return JsonResponse({
                'success': False,
                'error': 'Sesión inválida. Inicia el proceso nuevamente.'
            })
        
        # Buscar el usuario
        try:
            usuario = User.objects.get(id=usuario_id_reset)
            logger.info(f"Usuario encontrado: {usuario.username} (ID: {usuario.id})")
        except User.DoesNotExist:
            logger.error(f"❌ Usuario no encontrado con ID: {usuario_id_reset}")
            return JsonResponse({
                'success': False,
                'error': 'Usuario no encontrado.'
            })
        
        # Cambiar la contraseña
        try:
            usuario.set_password(new_password1)  # Usar set_password en lugar de make_password
            usuario.save()
            logger.info(f"✅ Contraseña cambiada exitosamente para usuario: {usuario.username}")
            
            # Limpiar la sesión después del cambio exitoso
            request.session.pop('codigo_verificado', None)
            request.session.pop('usuario_id_reset', None)
            request.session.pop('email_verificado', None)
            request.session.pop('codigo_verificacion', None)
            request.session.pop('codigo_timestamp', None)
            request.session.pop('codigo_intentos', None)
            
            logger.info("🧹 Sesión limpiada exitosamente")
            
            return JsonResponse({
                'success': True,
                'message': 'Contraseña cambiada exitosamente.'
            })
            
        except Exception as save_error:
            logger.error(f"❌ Error al guardar contraseña: {save_error}")
            return JsonResponse({
                'success': False,
                'error': 'Error al cambiar la contraseña. Intenta nuevamente.'
            })
    
    except Exception as e:
        logger.error(f"❌ ERROR GENERAL EN CAMBIO DE CONTRASEÑA: {e}")
        logger.error(f"Tipo de error: {type(e)}")
        logger.error(f"Stack trace: {str(e)}")
        
        return JsonResponse({
            'success': False,
            'error': f'Error interno del servidor: {str(e)}'
        })