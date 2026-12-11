import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# CONFIGURACIÓN DE CARPETA SEGURA PARA EL DISCO DURO (VOLUMEN)
DATABASE_DIR = '/app/data'
if os.environ.get('PORT') or os.environ.get('DATABASE_URL'):  # Si está en internet (Railway)
    if not os.path.exists(DATABASE_DIR):
        os.makedirs(DATABASE_DIR, exist_ok=True)
    DATABASE_PATH = os.path.join(DATABASE_DIR, 'medidores.db')
else:
    DATABASE_PATH = 'medidores.db'

# Inicializamos Flask
app = Flask(__name__)

# LLAVE SECRETA: Clave para encriptar las sesiones de usuario de forma segura
app.secret_key = os.environ.get("SECRET_KEY")

# CONTROL DE TIEMPO: Cierre automático a los 1 minutos de inactividad
from datetime import timedelta

@app.before_request
def controlar_tiempo_sesion():
    session.permanent = True
    app.permanent_session_lifetime = timedelta(minutes=3) # Ajustado a 3 minutos estándar
    if 'logeado' in session:
        session.modified = True


# Credenciales fijas de acceso para tu sistema

USUARIO_ADMIN = os.environ.get("USUARIO_ADMIN")

CLAVE_ADMIN = os.environ.get("CLAVE_ADMIN")

USUARIO_LECTOR = os.environ.get("USUARIO_LECTOR")

CLAVE_LECTOR = os.environ.get("CLAVE_LECTOR")


# BASE DE DATOS LOCAL PERMANENTE E INFALIBLE BLINDADA
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DATABASE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Inicialización limpia de la base de datos
db = SQLAlchemy()
db.init_app(app)

# Modelo de Tabla SQL

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    rol = db.Column(db.String(20), nullable=False, default='lector')
    activo = db.Column(db.Boolean, default=True)
    fecha_creacion = db.Column(db.DateTime, default=datetime.utcnow)

class RegistroMedidor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.Date, default=datetime.utcnow)
    lectura_p1 = db.Column(db.Float, nullable=False)
    lectura_p2 = db.Column(db.Float, nullable=False)
    monto_boleta = db.Column(db.Float, nullable=True)
    consumo_p1 = db.Column(db.Float, default=0.0)
    consumo_p2 = db.Column(db.Float, default=0.0)
    porcentaje_p1 = db.Column(db.Float, default=0.0)
    porcentaje_p2 = db.Column(db.Float, default=0.0)
    pago_p1 = db.Column(db.Float, default=0.0)
    pago_p2 = db.Column(db.Float, default=0.0)

# RUTA: PANTALLA DE LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        usuario = Usuario.query.filter_by(username=username).first()
        if usuario:
            if not usuario.activo:
                error = 'Este usuario está desactivado.'
                return render_template('login.html', error=error)
            
            if check_password_hash(usuario.password_hash, password):
                session['logeado'] = True
                session['username'] = usuario.username
                session['role'] = 'admin' if usuario.rol == 'admin' else 'viewer'
                return redirect(url_for('index'))
        
        if username == USUARIO_ADMIN and password == CLAVE_ADMIN:
            session['logeado'] = True
            session['role'] = 'admin'
            return redirect(url_for('index'))
        elif username == USUARIO_LECTOR and password == CLAVE_LECTOR:
            session['logeado'] = True
            session['role'] = 'viewer'
            return redirect(url_for('index'))
        else:
            error = 'Usuario o contraseña incorrectos. Inténtalo de nuevo.'
    return render_template('login.html', error=error)

# RUTA: CERRAR SESIÓN
@app.route('/logout')
def logout():
    session.pop('logeado', None)
    session.pop('role', None)
    session.pop('username', None)
    return redirect(url_for('login'))

#RUT: PÁGINA DE USUARIOS (ADMINISTRADOR)
@app.route('/usuarios', methods=['GET', 'POST'])
def usuarios():

    if not session.get('logeado'):
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return redirect(url_for('index'))

    if request.method == 'POST':

        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        rol = request.form.get('rol')

        nuevo_usuario = Usuario(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            rol=rol,
            activo=True
        )

        db.session.add(nuevo_usuario)
        db.session.commit()

        # Notificación de usuario creado
        flash('Usuario creado correctamente.', 'success')

        return redirect(url_for('usuarios'))

    usuarios = Usuario.query.all()

    return render_template(
        'usuarios.html',
        usuarios=usuarios
    )

@app.route('/toggle-usuario/<int:id>', methods=['POST'])
def toggle_usuario(id):

    if not session.get('logeado'):
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return redirect(url_for('index'))

    usuario = Usuario.query.get_or_404(id)

    # Cambiar estado del usuario
    usuario.activo = not usuario.activo

    db.session.commit()

    # Mostrar notificación según el nuevo estado
    if usuario.activo:
        flash('Usuario activado correctamente.', 'success')
    else:
        flash('Usuario desactivado correctamente.', 'success')

    return redirect(url_for('usuarios'))

@app.route('/cambiar-password/<int:id>', methods=['GET', 'POST'])
def cambiar_password(id):

    if not session.get('logeado'):
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return redirect(url_for('index'))

    usuario = Usuario.query.get_or_404(id)

    if request.method == 'POST':

        nueva_password = request.form.get('password', '')

        if not nueva_password.strip():
            flash('La contraseña no puede estar vacía.', 'error')
            return redirect(url_for('cambiar_password', id=id))

        usuario.password_hash = generate_password_hash(nueva_password)

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception('Error al actualizar contraseña')
            flash('No se pudo actualizar la contraseña.', 'error')
            return redirect(url_for('cambiar_password', id=id))

        flash('Contraseña actualizada correctamente.', 'success')

        return redirect(url_for('usuarios'))

    return render_template('cambiar_password.html', usuario=usuario)


@app.route('/editar-usuario/<int:id>', methods=['GET', 'POST'])
def editar_usuario(id):

    if not session.get('logeado'):
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return redirect(url_for('index'))

    usuario = Usuario.query.get_or_404(id)

    if request.method == 'POST':

        usuario.username = request.form.get('username')
        usuario.email = request.form.get('email')
        usuario.rol = request.form.get('rol')

        db.session.commit()

        # Notificación de actualización exitosa
        flash('Usuario actualizado correctamente.', 'success')

        return redirect(url_for('usuarios'))

    return render_template(
        'editar_usuario.html',
        usuario=usuario
    )


# RUTA: PÁGINA PRINCIPAL PROTEGIDA
@app.route('/', methods=['GET', 'POST'])
def index():
    if not session.get('logeado'):
        return redirect(url_for('login'))
        
    error_validacion = None
    role = session.get('role', 'viewer') # Capturamos el rol actual ('admin' o 'viewer')
    
    # Obtener el último registro base antes de cualquier acción de forma segura
    ultimo_registro = RegistroMedidor.query.order_by(RegistroMedidor.fecha.desc()).first()
        
    if request.method == 'POST':
        # ESCUDO DE PROTECCIÓN BACKEND: Si es un usuario visor, bloqueamos el intento de guardado
        if role != 'admin':
            return redirect(url_for('index'))
        try:
            lectura_actual_p1 = float(request.form.get('valor_p1', '').strip())
            lectura_actual_p2 = float(request.form.get('valor_p2', '').strip())
            monto = request.form.get('monto_boleta', '').strip()
            monto_total = float(monto) if monto else 0.0
        except (ValueError, TypeError):
            return "Las lecturas y el monto deben contener únicamente números.", 400
        
        fecha_str = request.form.get('fecha_lectura')
        fecha_objeto = datetime.strptime(fecha_str, '%Y-%m-%d').date() if fecha_str else datetime.utcnow().date()

        # VALIDACIÓN CRÍTICA EN EL SERVIDOR (Doble escudo con protección contra None)
        if ultimo_registro:
            # 1. Validación de Fecha
            if fecha_objeto <= ultimo_registro.fecha:
                error_validacion = f"⚠️ Error: La fecha seleccionada ({fecha_objeto.strftime('%d/%m/%Y')}) debe ser posterior a la del último registro guardado ({ultimo_registro.fecha.strftime('%d/%m/%Y')})."
                historial = RegistroMedidor.query.order_by(RegistroMedidor.fecha.desc()).all()
                fecha_hoy = datetime.now().strftime('%Y-%m-%d')
                return render_template('index.html', historial=historial, ultimo=ultimo_registro, error_validacion=error_validacion, role=role, fecha_hoy=fecha_hoy)
                
            # 2. Validación de Lecturas
            if lectura_actual_p1 < ultimo_registro.lectura_p1 or lectura_actual_p2 < ultimo_registro.lectura_p2:
                error_validacion = f"⚠️ Error: Las lecturas ingresadas no pueden ser menores al último registro guardado (Erick: {ultimo_registro.lectura_p1} kWh / Esteban: {ultimo_registro.lectura_p2} kWh)."
                historial = RegistroMedidor.query.order_by(RegistroMedidor.fecha.desc()).all()
                fecha_hoy = datetime.now().strftime('%Y-%m-%d')
                return render_template('index.html', historial=historial, ultimo=ultimo_registro, error_validacion=error_validacion, role=role, fecha_hoy=fecha_hoy)

        cons_p1, cons_p2 = 0.0, 0.0
        pct_p1, pct_p2 = 0.0, 0.0
        pago_p1, pago_p2 = 0.0, 0.0

        # Buscar la lectura inmediatamente anterior para el cálculo real del período
        ultima_lectura = RegistroMedidor.query.filter(RegistroMedidor.fecha < fecha_objeto)\
                                              .order_by(RegistroMedidor.fecha.desc())\
                                              .first()
        
        if ultima_lectura:
            cons_p1 = max(0.0, lectura_actual_p1 - ultima_lectura.lectura_p1)
            cons_p2 = max(0.0, lectura_actual_p2 - ultima_lectura.lectura_p2)
            consumo_total = cons_p1 + cons_p2
            
            if consumo_total > 0:
                pct_p1 = (cons_p1 / consumo_total) * 100
                pct_p2 = (cons_p2 / consumo_total) * 100
                pago_p1 = round((pct_p1 / 100) * monto_total, 0)
                pago_p2 = monto_total - pago_p1



        nuevo_registro = RegistroMedidor(
            fecha=fecha_objeto, lectura_p1=lectura_actual_p1, lectura_p2=lectura_actual_p2,
            monto_boleta=monto_total, consumo_p1=round(cons_p1, 2), consumo_p2=round(cons_p2, 2),
            porcentaje_p1=round(pct_p1, 1), porcentaje_p2=round(pct_p2, 1),
            pago_p1=pago_p1, pago_p2=pago_p2
        )
        db.session.add(nuevo_registro)
        db.session.commit()

        # Notificación de registro guardado
        flash('Registro de consumo guardado correctamente.', 'success')

        return redirect(url_for('index'))
    
    # RESPUESTA GENERAL OBLIGATORIA (Fuera del POST)
    historial = RegistroMedidor.query.order_by(RegistroMedidor.fecha.desc()).all()
    fecha_hoy = datetime.now().strftime('%Y-%m-%d')
    usuario_actual = session.get('username', 'Usuario')

    return render_template('index.html', historial=historial, ultimo=ultimo_registro, error_validacion=error_validacion, role=role, fecha_hoy=fecha_hoy, usuario_actual=usuario_actual)


    
# RUTA: ELIMINAR REGISTROS PROTEGIDA (BLINDADA AL 100% CONTRA ERRORES DE BASE DE DATOS VACÍA)
@app.route('/eliminar/<int:id>', methods=['POST'])
def eliminar(id):

    if not session.get('logeado'):
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return redirect(url_for('index'))

    # Buscar el registro que queremos eliminar
    registro = RegistroMedidor.query.get_or_404(id)

    # Eliminar el registro
    db.session.delete(registro)
    db.session.commit()

    # Mostrar notificación flotante
    flash('Registro eliminado correctamente.', 'success')

    return redirect(url_for('index'))


# Asegurar la creación de tablas dentro del contexto seguro
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=False)
