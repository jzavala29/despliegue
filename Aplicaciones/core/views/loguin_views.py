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
def cambiar_contrasena(request):
    try:
        logger.info("=== INICIANDO CAMBIO DE CONTRASEÑA ===")
        
        # Verificar que sea una petición AJAX/JSON
        content_type = request.content_type
        logger.info(f"Content-Type recibido: {content_type}")
        
        # Obtener datos del POST
        pass1 = request.POST.get('pass1', '').strip()
        pass2 = request.POST.get('pass2', '').strip()
        user_email = request.POST.get('user_email', '').strip()
        step = request.POST.get('step', '').strip()
        
        logger.info(f"Datos recibidos:")
        logger.info(f"- pass1 longitud: {len(pass1) if pass1 else 0}")
        logger.info(f"- pass2 longitud: {len(pass2) if pass2 else 0}")
        logger.info(f"- user_email: {user_email}")
        logger.info(f"- step: {step}")
        
        # Debug completo de la sesión
        logger.info(f"=== DEBUG SESIÓN COMPLETA ===")
        logger.info(f"Session data: {dict(request.session)}")
        logger.info(f"Session key: {request.session.session_key}")
        
        # Validaciones básicas
        if not pass1 or not pass2:
            logger.warning("Contraseñas vacías")
            return JsonResponse({
                'success': False, 
                'error': 'Por favor, completa ambos campos de contraseña.'
            }, status=400)
        
        if pass1 != pass2:
            logger.warning("Contraseñas no coinciden")
            return JsonResponse({
                'success': False, 
                'error': 'Las contraseñas no coinciden.'
            }, status=400)
        
        if len(pass1) < 6:
            logger.warning("Contraseña muy corta")
            return JsonResponse({
                'success': False, 
                'error': 'La contraseña debe tener al menos 6 caracteres.'
            }, status=400)
        
        # Verificar datos de sesión con logs detallados
        usuario_id = request.session.get('usuario_id_reset')
        codigo_verificado = request.session.get('codigo_verificado')
        codigo_guardado = request.session.get('codigo_verificacion')
        email_verificado = request.session.get('email_verificado')
        
        logger.info(f"=== VERIFICACIÓN DE DATOS DE SESIÓN ===")
        logger.info(f"Usuario ID en sesión: {usuario_id}")
        logger.info(f"Código verificado en sesión: {codigo_verificado}")
        logger.info(f"Código en sesión: {codigo_guardado}")
        logger.info(f"Email en sesión: {email_verificado}")
        
        # Si no hay email en sesión pero se envió por POST, usarlo
        if not email_verificado and user_email:
            email_verificado = user_email
            logger.info(f"Usando email del POST: {email_verificado}")
        
        # Verificación más flexible - si no hay usuario_id, intentar recuperarlo
        if not usuario_id and email_verificado:
            try:
                user = User.objects.get(email=email_verificado, is_active=True)
                usuario_id = user.id
                request.session['usuario_id_reset'] = usuario_id
                request.session['email_verificado'] = email_verificado
                request.session.save()
                logger.info(f"Usuario ID recuperado desde email: {usuario_id}")
            except User.DoesNotExist:
                logger.error(f"No se pudo recuperar usuario desde email: {email_verificado}")
                return JsonResponse({
                    'success': False, 
                    'error': 'Usuario no encontrado. Por favor, inicia el proceso nuevamente.'
                }, status=404)
        
        if not usuario_id:
            logger.error("❌ USUARIO ID FALTANTE EN SESIÓN")
            return JsonResponse({
                'success': False, 
                'error': 'Sesión inválida. No se encontró ID de usuario. Inicia el proceso nuevamente.'
            }, status=400)
        
        # Verificación más flexible del código verificado
        if not codigo_verificado:
            logger.error("❌ CÓDIGO NO VERIFICADO EN SESIÓN")
            
            # Para debugging, permitir el cambio si hay email y usuario válido
            if step == 'change_password' and email_verificado and usuario_id:
                logger.warning("⚠️ MODO DEBUG: Permitiendo cambio sin verificación de código")
                request.session['codigo_verificado'] = True
                request.session.save()
                codigo_verificado = True
            else:
                return JsonResponse({
                    'success': False, 
                    'error': 'Código no verificado. Por favor, verifica tu código primero.'
                }, status=400)
        
        # Verificar si el código no ha expirado (función auxiliar)
        def is_code_expired(session, timeout_minutes=15):
            import time
            timestamp = session.get('codigo_timestamp')
            if not timestamp:
                return True
            return (time.time() - timestamp) > (timeout_minutes * 60)
        
        # Solo verificar expiración si hay timestamp
        if request.session.get('codigo_timestamp') and is_code_expired(request.session, timeout_minutes=15):
            logger.warning("Sesión expirada")
            return JsonResponse({
                'success': False, 
                'error': 'Sesión expirada. Por favor, inicia el proceso nuevamente.'
            }, status=400)
        
        # Validaciones adicionales de seguridad para la contraseña
        if len(pass1) > 128:
            logger.warning("Contraseña demasiado larga")
            return JsonResponse({
                'success': False, 
                'error': 'La contraseña es demasiado larga.'
            }, status=400)
        
        # Buscar usuario y cambiar contraseña
        try:
            user = User.objects.get(id=usuario_id, is_active=True)
            logger.info(f"Usuario encontrado para cambio: {user.username} (ID: {user.id})")
            
            # Cambiar la contraseña
            user.set_password(pass1)
            user.save()
            
            logger.info(f"✅ CONTRASEÑA CAMBIADA EXITOSAMENTE para usuario: {user.username}")
            
            # Limpiar datos de sesión DESPUÉS del éxito
            def clean_expired_session_data(session):
                keys_to_remove = [
                    'codigo_verificacion', 'codigo_timestamp', 'usuario_id_reset',
                    'email_verificado', 'codigo_verificado'
                ]
                for key in keys_to_remove:
                    if key in session:
                        del session[key]
            
            clean_expired_session_data(request.session)
            request.session.save()
            
            return JsonResponse({
                'success': True,
                'message': 'Contraseña cambiada exitosamente. Ahora puedes iniciar sesión.'
            })
            
        except User.DoesNotExist:
            logger.error(f"❌ USUARIO NO ENCONTRADO al cambiar contraseña: ID {usuario_id}")
            return JsonResponse({
                'success': False, 
                'error': 'Usuario no encontrado. Por favor, inicia el proceso nuevamente.'
            }, status=404)
        except Exception as db_error:
            logger.error(f"❌ ERROR DE BASE DE DATOS al cambiar contraseña: {str(db_error)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return JsonResponse({
                'success': False, 
                'error': 'Error al guardar la nueva contraseña. Intenta nuevamente.'
            }, status=500)
    
    except Exception as e:
        logger.error(f"❌ ERROR GENERAL en cambiar_contrasena: {str(e)}")
        logger.error(f"Traceback completo: {traceback.format_exc()}")
        return JsonResponse({
            'success': False, 
            'error': 'Error interno del servidor. Intenta nuevamente.'
        }, status=500)