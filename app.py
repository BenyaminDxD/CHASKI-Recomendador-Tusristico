# ============================================================
# CHASKI — Servidor Flask (version FINAL con base de datos)
# Universidad Nacional del Altiplano — POO
# ============================================================
# Modo de ejecuciion:  python app.py , abrir http://localhost:5000  y para observar los datos abrir http://127.0.0.1:5000/admin?clave=chaski2026 


import os                                          # variables de entorno y rutas
import json                                        # serializar los hechos del historial
import random                                      # rotacion entre lugares con puntaje similar
from functools import wraps                        # para el decorador @login_requerido

from flask import (Flask, render_template, request,    # nucleo de Flask
                   redirect, url_for, session)

from database import (db, Usuario, Lugar, LugarGastronomia,   # ORM y tablas
                      Recomendacion, Favorito, seed_db,
                      migrar_columnas_usuario,     # agrega columnas de login a BDs antiguas
                      ORDEN_CATEGORIAS_GASTRO)
from modelos import (COLUMNAS_CATEGORIA,           # categorias de interes del proyecto
                     lugar_principal_desde_fila,   # fabrica: fila BD -> LugarTuristico
                     lugar_catalogo_desde_fila,    # fabrica: fila BD -> LugarExcel
                     lugar_gastronomico_desde_fila)  # fabrica: fila BD -> LugarGastronomico
from sistema_experto import construir_motor, calcular_score_hibrido  # motor de IA
from arbol_decisiones import ArbolDecisiones       # segundo modelo de IA

BASE = os.path.dirname(os.path.abspath(__file__))  # carpeta donde vive app.py


# ── Etiquetas legibles de los hechos, para el modo explicacion ──
ETIQUETAS_HECHOS = {
    "interes_arqueologia": "te interesa la arqueologia",
    "interes_naturaleza": "te interesa la naturaleza y el lago",
    "interes_cultura": "te interesa la cultura andina",
    "interes_misticismo": "te interesa el misticismo",
    "interes_aventura": "te interesa la aventura",
    "interes_fotografia": "te interesa la fotografia",
    "interes_historia": "te interesa la historia",
    "interes_colonial": "te interesa lo colonial",
    "interes_vivencial": "te interesa el turismo vivencial",
    "tiempo_pocas_horas": "tienes pocas horas",
    "tiempo_medio_dia": "tienes medio dia",
    "tiempo_dia_completo": "tienes el dia completo",
    "presupuesto_bajo": "tu presupuesto es economico",
    "presupuesto_medio": "tu presupuesto es moderado",
    "presupuesto_alto": "tu presupuesto es holgado",
    "transporte_propio": "tienes transporte propio",
}

# ── Intereses que se muestran como chips en /preferencias ──
INTERESES = {
    "interes_arqueologia": "Arqueologia",
    "interes_naturaleza": "Naturaleza",
    "interes_cultura": "Cultura andina",
    "interes_misticismo": "Misticismo",
    "interes_aventura": "Aventura",
    "interes_fotografia": "Fotografia",
    "interes_historia": "Historia colonial",
    "interes_vivencial": "Turismo vivencial",
    "interes_colonial": "Arquitectura colonial",
}


# ─────────────────────────────────────────────────────────────
# CONFIGURACION DE LA APP Y DE LA BASE DE DATOS
# ─────────────────────────────────────────────────────────────

app = Flask(__name__)                              # crea la aplicacion Flask

# SEGURIDAD: la clave secreta sale de una variable de entorno;
# el valor por defecto SOLO es para desarrollo local.
app.secret_key = os.environ.get("CHASKI_SECRET_KEY", "chaski-dev-no-usar-en-produccion")

# Clave simple del panel /admin (tambien configurable por entorno)
ADMIN_CLAVE = os.environ.get("CHASKI_ADMIN_CLAVE", "chaski2026")

# La BD SQLite se guarda como chaski.db junto a app.py
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE, "chaski.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False   # apaga senales innecesarias del ORM

db.init_app(app)                                   # conecta el ORM con la aplicacion


def cargar_catalogo_desde_bd():
    """
    FUENTE DE DATOS UNIFICADA: construye los objetos POO leyendo la BD.
    Retorna:
      - principales: dict {clave: LugarTuristico} (los 14 lugares estrella)
      - catalogo:    list [LugarExcel] (los 103 lugares del Excel migrados)
      - gastronomia: dict {categoria: [LugarGastronomico]}
    """
    principales = {}                               # dict de lugares principales
    catalogo = []                                  # lista del catalogo regional
    for fila in Lugar.query.order_by(Lugar.id).all():  # recorre TODA la tabla Lugar
        if fila.tipo == "principal":               # si es uno de los 14 principales...
            principales[fila.clave] = lugar_principal_desde_fila(fila)  # ...LugarTuristico
        else:                                      # si viene del Excel migrado...
            catalogo.append(lugar_catalogo_desde_fila(fila))            # ...LugarExcel

    gastronomia = {}                               # dict categoria -> lista de locales
    for local in LugarGastronomia.query.order_by(LugarGastronomia.id).all():  # recorre los locales
        gastronomia.setdefault(local.categoria, []).append(
            lugar_gastronomico_desde_fila(local))  # construye el objeto POO del local

    ordenada = {c: gastronomia[c] for c in ORDEN_CATEGORIAS_GASTRO
                if c in gastronomia}               # respeta el orden original de pestanas
    for c, locales in gastronomia.items():         # agrega categorias no previstas al final
        if c not in ordenada:
            ordenada[c] = locales
    return principales, catalogo, ordenada         # retorna las tres estructuras


def construir_stats():
    """
    Estadisticas REALES desde la BD para el motor y el score hibrido:
    {nombre_lugar: {"satisfaccion": float, "visitantes": int}}.
    Reemplaza los valores fijos de antes (satisfaccion=4.0, visitantes=1000).
    """
    stats = {}                                     # dict de estadisticas
    for fila in Lugar.query.all():                 # recorre todos los lugares de la BD
        stats[fila.nombre] = {
            "satisfaccion": fila.satisfaccion or 4.0,  # promedio real del feedback
            "visitantes": fila.visitas or 0,           # veces que fue recomendado
        }
    return stats                                   # retorna las estadisticas


# ── Arranque: crea tablas, hace el seed UNA vez y carga el catalogo ──
with app.app_context():                            # contexto de aplicacion para usar la BD
    db.create_all()                                # crea las tablas si no existen
    migrar_columnas_usuario()                      # agrega correo/contrasena_hash a BDs antiguas sin borrar datos
    if seed_db(os.path.join(BASE, "Lugares_Turisticos_Puno-6.xlsx")):  # migra el Excel solo si la BD esta vacia
        print(">> Seed inicial ejecutado: catalogo migrado a chaski.db")  # aviso en consola
    LUGARES_TURISTICOS, CATALOGO, GASTRONOMIA_OCIO = cargar_catalogo_desde_bd()  # objetos POO desde la BD

# Dict con TODOS los lugares (principales + catalogo) indexados por clave,
# usado por favoritos y por el historial para resolver cualquier clave.
TODOS_LUGARES = {**{l.clave: l for l in CATALOGO}, **LUGARES_TURISTICOS}

ZONAS = sorted({l.zona for l in CATALOGO if l.zona})   # zonas unicas para el filtro de /explorar

arbol = ArbolDecisiones(LUGARES_TURISTICOS)        # arbol de decisiones con lugares de la BD


def obtener_motor(stats):
    """Construye el motor con estadisticas FRESCAS de la BD (recibidas
    como parametro para leer la BD UNA sola vez por consulta)."""
    return construir_motor(stats, LUGARES_TURISTICOS)  # motor con datos reales


def _tokens_nombre(texto: str) -> set:
    """Palabras significativas de un nombre, sin tildes, para emparejar fotos."""
    import unicodedata                             # normalizacion local (solo se usa aqui)
    s = "".join(ch for ch in unicodedata.normalize("NFD", str(texto).lower())
                if unicodedata.category(ch) != "Mn")   # quita tildes
    return {w for w in "".join(c if c.isalnum() else " " for c in s).split()
            if len(w) >= 4}                        # palabras de 4+ letras


# Mapa clave_principal -> clave_catalogo con el nombre mas parecido, para que la foto del catalogo sirva tambien al lugar principal  sin duplicar archivos de imagen.
FOTO_ALIAS = {}
for _cp, _lp in LUGARES_TURISTICOS.items():        # recorre los 14 principales
    _tp = _tokens_nombre(_lp.nombre)               # tokens del nombre principal
    _mejor, _mejor_n = None, 0                     # mejor candidato del catalogo
    for _lc in CATALOGO:                           # compara contra los 103
        _n = len(_tp & _tokens_nombre(_lc.nombre)) # palabras en comun
        if _n > _mejor_n:                          # nuevo mejor?
            _mejor_n, _mejor = _n, _lc.clave
    if _mejor_n >= 1:                              # al menos una palabra comun
        FOTO_ALIAS[_cp] = _mejor                   # registra el alias
# Ajuste manual: 'Pukara' y 'Pucará' son el mismo lugar con distinta ortografia
FOTO_ALIAS["pukara"] = "complejo_arqueologico_y_museo_litico_de_pucara"
FOTO_ALIAS["lampa"] = "templo_santiago_apostol_y_catacumbas"


def fotos_fondo(maximo: int = 10):
    """Lista de URLs de fotos de static/imagenes/ para el fondo dinamico.
    Se barajan para que cada carga muestre un orden distinto."""
    carpeta = os.path.join(BASE, "static", "imagenes")
    urls = []
    try:
        for nombre in os.listdir(carpeta):         # recorre la carpeta de fotos
            if nombre.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                urls.append(url_for("static", filename=f"imagenes/{nombre}"))
    except OSError:                                # carpeta ausente: sin fotos
        pass
    random.shuffle(urls)                           # orden distinto en cada carga
    return urls[:maximo]                           # como maximo 'maximo' fotos


# Principales que en realidad son PUEBLOS/ZONAS y no un atractivo puntual;
# al recomendar, se resuelven al lugar turistico concreto del catalogo.
ZONA_DE_PRINCIPAL = {
    "lampa": "Lampa",
    "juli": "Juli",
    "capachica": "Península de Capachica",
    "chucuito": "Chucuito",
}


def lugar_concreto_de(clave_principal: str, intereses: set):
    """Si la recomendacion es una zona (p. ej. Lampa), devuelve el lugar
    turistico CONCRETO de esa zona que mejor encaja con los intereses del
    usuario (con rotacion entre empates). Si no es zona, devuelve None."""
    zona = ZONA_DE_PRINCIPAL.get(clave_principal)  # ¿es un principal tipo zona?
    if not zona:
        return None                                # ya es un lugar concreto
    candidatos = [l for l in CATALOGO if l.zona == zona]  # atractivos de la zona
    if not candidatos:
        return None                                # zona sin lugares en el Excel
    puntuados = [(len(l.categorias & intereses), l) for l in candidatos]
    random.shuffle(puntuados)                      # rompe empates al azar
    puntuados.sort(key=lambda x: x[0], reverse=True)   # mejor coincidencia primero
    return puntuados[0][1]                         # el atractivo ganador


def imagen_de(clave: str):
    """Busca foto en static/imagenes/ probando la clave y su alias del catalogo."""
    candidatas = [clave]                           # primero su propia clave
    if clave in FOTO_ALIAS:                        # y luego la del lugar
        candidatas.append(FOTO_ALIAS[clave])       # equivalente del catalogo
    for c in candidatas:
        for ext in ("jpg", "jpeg", "png", "webp"): # extensiones soportadas
            if os.path.exists(os.path.join(BASE, "static", "imagenes", f"{c}.{ext}")):
                return url_for("static", filename=f"imagenes/{c}.{ext}")  # URL de la foto
    return None                                    # sin foto: la plantilla usa un degradado


app.jinja_env.globals["imagen_de"] = imagen_de
app.jinja_env.globals["fotos_fondo"] = fotos_fondo     # expone la funcion a las plantillas


def claves_favoritas():
    """Set con las claves de lugares guardados por el usuario actual
    (para pintar el corazon lleno/vacio en las tarjetas)."""
    usuario_id = session.get("usuario_id")         # id del usuario en sesion
    if not usuario_id:                             # si no hay usuario registrado...
        return set()                               # ...no tiene favoritos
    favs = Favorito.query.filter_by(usuario_id=usuario_id).all()  # favoritos del usuario
    return {f.lugar_clave for f in favs}           # solo las claves


app.jinja_env.globals["claves_favoritas"] = claves_favoritas  # disponible en todas las plantillas


def login_requerido(vista):
    """
    Decorador reutilizable: exige un usuario logueado para entrar a la vista.
    - Si no hay session["usuario_id"], redirige a /login.
    - Si el id de la sesion ya no existe en la BD (sesion vieja o BD
      reiniciada), limpia la sesion y tambien redirige a /login.
    """
    @wraps(vista)                                  # conserva nombre y docstring de la vista original
    def envoltura(*args, **kwargs):                # funcion que envuelve a la vista protegida
        usuario_id = session.get("usuario_id")     # id del usuario en la sesion
        if not usuario_id:                         # si no hay nadie logueado...
            return redirect(url_for("login"))      # ...lo manda a iniciar sesion
        if db.session.get(Usuario, usuario_id) is None:  # la sesion apunta a un usuario borrado?
            session.clear()                        # limpia la sesion invalida
            return redirect(url_for("login"))      # y lo manda a iniciar sesion
        return vista(*args, **kwargs)              # todo bien: ejecuta la vista original
    return envoltura                               # retorna la vista envuelta


# ─────────────────────────────────────────────────────────────
# RUTAS
# ─────────────────────────────────────────────────────────────

def _elegir_destino_bienvenida():
    """Elige al azar un lugar del catalogo como destino de bienvenida,
    priorizando los que tienen foto para que la tarjeta luzca real."""
    con_foto = [l for l in CATALOGO if imagen_de(l.clave)]  # lugares con foto
    lugar = random.choice(con_foto if con_foto else CATALOGO)  # eleccion al azar
    return {"clave": lugar.clave, "nombre": lugar.nombre, "zona": lugar.zona}


@app.route("/")
def portada():
    """Portada elegante: solo logo, nombre, frase y boton Registrarse.
    Si el usuario ya inicio sesion, pasa directo al menu principal."""
    if "usuario_id" in session:                    # sesion activa...
        return redirect(url_for("bienvenida"))     # ...directo al menu principal
    return render_template("portada.html")         # portada de acceso


@app.route("/inicio")
def bienvenida():
    if "usuario_id" not in session:                # sin sesion iniciada...
        return redirect(url_for("portada"))        # ...primero la portada
    destino = session.get("destino_bienvenida")    # destino elegido al entrar
    if not destino:                                # (sesiones antiguas sin destino)
        destino = _elegir_destino_bienvenida()
        session["destino_bienvenida"] = destino
    return render_template("bienvenida.html", destino=destino)      # pantalla de inicio


@app.route("/registro", methods=["GET", "POST"])
def registro():
    error = None                                   # mensaje de error del formulario
    if request.method == "POST":                   # si el usuario envio el formulario...
        nombre = request.form.get("nombre", "").strip()    # nombre ingresado
        edad = request.form.get("edad", "").strip()        # edad ingresada
        correo = request.form.get("correo", "").strip().lower()   # correo en minusculas (usuario del login)
        contrasena = request.form.get("contrasena", "")            # contrasena en texto SOLO en memoria
        if not nombre:                             # valida que haya nombre
            error = "Por favor ingresa tu nombre."
        elif not edad.isdigit() or not (1 <= int(edad) <= 110):  # valida la edad
            error = "Ingresa una edad valida."
        elif not correo or "@" not in correo or "." not in correo:  # valida forma basica del correo
            error = "Ingresa un correo valido."
        elif len(contrasena) < 6:                  # exige un minimo de seguridad
            error = "La contrasena debe tener al menos 6 caracteres."
        elif Usuario.query.filter_by(correo=correo).first():  # el correo ya esta registrado?
            error = "Ese correo ya esta registrado. Inicia sesion o usa otro correo."
        else:
            # ── ENLACE USUARIO-SESION: crea la fila en la tabla Usuario ──
            usuario = Usuario(
                nombre=nombre,                     # nombre del turista
                edad=int(edad),                    # edad validada
                nacionalidad=request.form.get("nacionalidad", "Peruano"),  # nacionalidad elegida
                primera_visita=request.form.get("primera") == "si",        # primera vez en Puno?
                correo=correo,                     # correo unico para el login
            )
            usuario.establecer_contrasena(contrasena)  # guarda SOLO el hash (nunca texto plano)
            db.session.add(usuario)                # agrega la fila a la sesion del ORM
            db.session.commit()                    # guarda en chaski.db (asigna el id)

            session["usuario_id"] = usuario.id     # queda LOGUEADO tras registrarse
            session["destino_bienvenida"] = _elegir_destino_bienvenida()  # bienvenida al azar
            session["usuario"] = {                 # copia ligera para mostrar en pantalla
                "nombre": nombre,
                "edad": int(edad),
                "nacionalidad": usuario.nacionalidad,
                "primera_visita": usuario.primera_visita,
            }
            session.pop("recomendacion_id", None)  # limpia el historial de la sesion anterior
            return redirect(url_for("bienvenida"))     # bienvenida con destino aleatorio (P3-P4)
    return render_template("registro.html", error=error)  # muestra el formulario


@app.route("/login", methods=["GET", "POST"])
def login():
    """Inicio de sesion con correo + contrasena guardados en la BD."""
    error = None                                   # mensaje de error del formulario
    if request.method == "POST":                   # si el usuario envio credenciales...
        correo = request.form.get("correo", "").strip().lower()   # correo en minusculas
        contrasena = request.form.get("contrasena", "")            # contrasena ingresada
        usuario = Usuario.query.filter_by(correo=correo).first()  # busca el usuario por correo
        if usuario is not None and usuario.verificar_contrasena(contrasena):  # credenciales correctas?
            session["usuario_id"] = usuario.id     # enlaza la sesion con el usuario de la BD
            session["destino_bienvenida"] = _elegir_destino_bienvenida()  # bienvenida al azar
            session["usuario"] = {                 # copia ligera para mostrar en pantalla
                "nombre": usuario.nombre,
                "edad": usuario.edad,
                "nacionalidad": usuario.nacionalidad,
                "primera_visita": usuario.primera_visita,
            }
            session.pop("recomendacion_id", None)  # limpia rastros de la sesion anterior
            session.pop("hechos", None)            # el usuario elegira preferencias de nuevo
            return redirect(url_for("bienvenida"))     # bienvenida con destino aleatorio (P3-P4)
        # SEGURIDAD: mensaje generico, sin revelar si fallo el correo o la contrasena
        error = "Correo o contrasena incorrectos."
    return render_template("login.html", error=error)  # muestra el formulario de login


@app.route("/logout")
def logout():
    """Cierra la sesion del usuario y regresa a la bienvenida."""
    session.clear()                                # borra usuario_id, hechos y todo lo demas
    return redirect(url_for("portada"))            # vuelve a la portada de acceso


@app.route("/preferencias", methods=["GET", "POST"])
@login_requerido
def preferencias():
    error = None                                   # mensaje de error del formulario
    if request.method == "POST":                   # si el usuario envio sus preferencias...
        claves_interes = request.form.getlist("intereses")  # chips de interes marcados
        if not claves_interes:                     # valida que haya al menos un interes
            error = "Selecciona al menos un tipo de turismo."
        else:
            hechos = list(claves_interes)          # los intereses son los primeros hechos

            tiempo = request.form.get("tiempo", "tiempo_dia_completo")  # tiempo disponible
            hechos.append(tiempo)                  # agrega el hecho de tiempo
            if tiempo == "tiempo_pocas_horas":     # pocas horas tambien cubre medio dia
                hechos.append("tiempo_medio_dia")

            presupuesto = request.form.get("presupuesto", "presupuesto_medio")  # presupuesto
            hechos.append(presupuesto)             # agrega el hecho de presupuesto
            if presupuesto == "presupuesto_alto":  # presupuesto alto tambien cubre medio
                hechos.append("presupuesto_medio")

            if request.form.get("transporte") == "on":     # si tiene transporte propio...
                hechos.append("transporte_propio")         # ...se agrega el hecho

            session["hechos"] = hechos             # guarda los hechos en la sesion
            return redirect(url_for("resultado"))  # pasa al resultado
    return render_template("preferencias.html", intereses=INTERESES, error=error)


@app.route("/resultado")
@login_requerido
def resultado():
    hechos = session.get("hechos", [])             # hechos elegidos en /preferencias
    if not hechos:                                 # si no hay hechos...
        return redirect(url_for("preferencias"))   # ...regresa a preferencias

    usuario = session.get("usuario", {})           # datos ligeros del usuario para la vista
    usuario_id = session.get("usuario_id")         # id del usuario en la BD

    stats = construir_stats()                      # lee las estadisticas de la BD UNA sola vez
    motor = obtener_motor(stats)                   # motor con estadisticas frescas de la BD
    motor.reset()                                  # limpia la memoria de trabajo
    for h in hechos:                               # carga cada hecho del usuario
        motor.agregar_hecho(h)
    conclusiones = motor.inferir()                 # ejecuta el Forward Chaining
    conclusiones = calcular_score_hibrido(         # aplica el filtrado hibrido
        conclusiones, stats, TODOS_LUGARES, hechos)  # reutiliza las mismas estadisticas

    # ── Rotacion (variedad entre visitas): los lugares cuyo puntaje difiere
    #    en menos de 0.05 se consideran "empatados" y se barajan entre si,
    #    de modo que perfiles iguales no reciban SIEMPRE el mismo orden. ──
    grupos = {}                                    # puntaje redondeado -> lugares
    for c in conclusiones:                         # agrupa por bandas de 0.05
        banda = round(c.get("score_hibrido", 0) / 0.05)
        grupos.setdefault(banda, []).append(c)
    conclusiones = []                              # reconstruye la lista final
    for banda in sorted(grupos, reverse=True):     # de mayor a menor puntaje
        random.shuffle(grupos[banda])              # baraja SOLO dentro del empate
        conclusiones.extend(grupos[banda])

    lugares = [c for c in conclusiones if "ruta" not in c["conclusion"]]  # recomendaciones de lugares

    # ── # Selecciona aleatoriamente uno de los 3 mejores, dando mayor probabilidad al lugar con mejor puntaje para variar las recomendaciones. ──
    if len(lugares) > 1:
        candidatos = lugares[:3]                   # los 3 mejores puntajes
        pesos = [max(c.get("score_hibrido", 0.0), 0.01) ** 3
                 for c in candidatos]              # peso proporcional al score^3
        elegido = random.choices(candidatos, weights=pesos, k=1)[0]  # ruleta
        lugares.remove(elegido)                    # lo quita de su posicion...
        lugares.insert(0, elegido)                 # ...y lo pone de primero
    rutas = [c for c in conclusiones if "ruta" in c["conclusion"]]        # rutas combinadas

    top = None                                     # mejor conclusion
    lugar = None                                   # objeto del lugar recomendado
    explicacion = []                               # reglas disparadas en lenguaje natural
    feedback_util = None                           # voto actual del usuario (None = sin votar)

    if lugares:                                    # si el motor recomendo algo...
        top = lugares[0]                           # la primera es la mejor puntuada
        clave = top["conclusion"].replace("recomendar_", "")  # clave del lugar #1
        lugar = LUGARES_TURISTICOS.get(clave)      # objeto POO del lugar

        # ── HISTORIAL: guarda la recomendacion #1 en la BD ──
        if usuario_id:                             # solo si hay usuario registrado
            hechos_json = json.dumps(sorted(hechos))   # hechos serializados y ordenados
            rec_id = session.get("recomendacion_id")   # ultima recomendacion de esta sesion
            rec = db.session.get(Recomendacion, rec_id) if rec_id else None  # la busca en la BD
            misma = (rec is not None and rec.usuario_id == usuario_id       # es la misma consulta?
                     and rec.hechos == hechos_json and rec.lugar_clave == clave)
            if not misma:                          # solo crea una fila si la consulta es NUEVA
                rec = Recomendacion(usuario_id=usuario_id,   # a quien se le recomendo
                                    lugar_clave=clave,       # que lugar salio #1
                                    hechos=hechos_json)      # con que hechos se genero
                db.session.add(rec)                # agrega la fila del historial
                fila_lugar = Lugar.query.filter_by(clave=clave).first()  # fila del lugar en la BD
                if fila_lugar:                     # si existe...
                    fila_lugar.visitas = (fila_lugar.visitas or 0) + 1   # ...suma una visita
                db.session.commit()                # guarda historial + contador
                session["recomendacion_id"] = rec.id   # recuerda la fila para el feedback
            feedback_util = rec.util               # voto ya emitido (para pintar los botones)

        # Modo explicacion: reglas disparadas en lenguaje natural
        explicaciones = motor.explicaciones        # explicaciones registradas por el motor
        for item in conclusiones:                  # recorre todas las conclusiones
            exp = explicaciones.get(item["conclusion"])    # explicacion de la conclusion
            if not exp:                            # si no hay explicacion...
                continue                           # ...se salta
            clave_i = item["conclusion"].replace("recomendar_", "")  # clave del lugar
            lugar_i = LUGARES_TURISTICOS.get(clave_i)  # objeto del lugar
            nombre_i = lugar_i.nombre if lugar_i else item["conclusion"]  # nombre visible
            condiciones = " Y ".join(              # condiciones en lenguaje natural
                ETIQUETAS_HECHOS.get(c, c.replace("_", " "))
                for c in exp["condiciones"])
            explicacion.append({
                "regla": exp["regla_num"],         # numero de regla disparada
                "condiciones": condiciones,        # texto SI...
                "nombre": nombre_i,                # texto ENTONCES...
            })

    # La ubicacion del usuario se obtiene en el navegador (GPS/WiFi, tiempo real y precisa) con la API de geolocalizacion; ver el script en resultado.html
    # script en resultado.html. 
    # El link de Google Maps lleva solo el destino: Maps usa la ubicacion real del dispositivo como origen.
    url_maps = lugar.url_google_maps() if lugar else None  # link a Google Maps

    # Sugerencias del catalogo completo (103 lugares) segun intereses:
    # cuenta cuantas categorias de la BD coinciden con los intereses.
    intereses_usuario = {h.replace("interes_", "") for h in hechos
                         if h.startswith("interes_")}      # intereses sin prefijo
    del_catalogo = []                              # tarjetas de sugerencias
    if intereses_usuario:                          # solo si el usuario marco intereses
        nombre_top = lugar.nombre.lower() if lugar else ""  # evita repetir el lugar #1
        completos, parciales = [], []              # separa por nivel de coincidencia
        for lc in CATALOGO:                        # recorre el catalogo de la BD
            coincidencias = len(lc.categorias & intereses_usuario)  # intereses en comun
            if coincidencias == 0:                 # sin relacion con lo marcado
                continue                           # no se sugiere (filtro estricto)
            if lc.nombre.lower() in nombre_top or nombre_top in lc.nombre.lower():
                continue                           # no repetir el lugar principal
            if coincidencias == len(intereses_usuario):
                completos.append(lc)               # cumple TODOS los intereses marcados
            else:
                parciales.append((coincidencias, lc))  # cumple solo algunos
        random.shuffle(completos)                  # variedad entre visitas (rotacion)
        random.shuffle(parciales)                  # baraja antes de ordenar: rompe empates
        parciales.sort(key=lambda x: x[0], reverse=True)   # mas coincidencias primero
        candidatos = ([(len(intereses_usuario), lc) for lc in completos]
                      + parciales)                 # prioridad: matches completos
        del_catalogo = [{"lugar": lc, "match": int(100 * n / len(intereses_usuario))}
                        for n, lc in candidatos[:6]]       # top 6 con porcentaje real

    # Si el ganador es una ZONA (Lampa, Juli, Capachica, Chucuito), se
    # resuelve al lugar turistico CONCRETO de esa zona segun los intereses.
    concreto = (lugar_concreto_de(top["conclusion"].replace("recomendar_", ""),
                                  intereses_usuario)
                if top else None)
    if concreto:                                   # zona resuelta a un atractivo:
        url_maps = concreto.url_google_maps()      # Maps apunta al lugar concreto

    return render_template(
        "resultado.html",
        concreto=concreto,
        usuario=usuario, top=top, lugar=lugar, del_catalogo=del_catalogo,
        clave=top["conclusion"].replace("recomendar_", "") if top else None,
        explicacion=explicacion, rutas=rutas,
        url_maps=url_maps,
        n_hechos=len(hechos),
        feedback_util=feedback_util,               # estado del voto para los botones
        registrado=bool(usuario_id),               # hay usuario en la BD?
    )


@app.route("/feedback", methods=["POST"])
def feedback():
    """Recibe el pulgar arriba/abajo de resultado.html y ajusta la
    satisfaccion REAL del lugar (alimenta el score hibrido)."""
    rec_id = session.get("recomendacion_id")       # recomendacion actual de la sesion
    voto = request.form.get("voto")                # 'si' (util) o 'no' (no util)
    rec = db.session.get(Recomendacion, rec_id) if rec_id else None  # fila del historial
    if rec is not None and voto in ("si", "no"):   # valida que exista y el voto sea correcto
        rec.util = (voto == "si")                  # guarda el feedback en el historial

        # ── Ajuste de la satisfaccion del lugar ──
        # Cada pulgar arriba vale 5.0 y cada pulgar abajo vale 2.0.
        # Se incluye un voto base de 4.0 (el valor inicial) para que
        # el primer voto no dispare el promedio a un extremo.
        votos = Recomendacion.query.filter(
            Recomendacion.lugar_clave == rec.lugar_clave,   # votos de ese lugar
            Recomendacion.util.isnot(None)).all()           # solo filas con voto
        puntajes = [5.0 if v.util else 2.0 for v in votos]  # convierte votos a puntajes
        promedio = (4.0 + sum(puntajes)) / (1 + len(puntajes))  # promedio con voto base

        fila_lugar = Lugar.query.filter_by(clave=rec.lugar_clave).first()  # fila del lugar
        if fila_lugar:                             # si el lugar existe en la BD...
            fila_lugar.satisfaccion = round(promedio, 2)    # ...actualiza su satisfaccion
        db.session.commit()                        # guarda voto + satisfaccion
    return redirect(url_for("resultado"))          # vuelve al resultado (botones pintados)


@app.route("/favorito/<clave>", methods=["POST"])
@login_requerido
def favorito_toggle(clave):
    """Boton 'Guardar en mi viaje': agrega o quita el lugar de favoritos."""
    usuario_id = session.get("usuario_id")         # id del usuario logueado (garantizado por el decorador)
    if clave not in TODOS_LUGARES:                 # la clave debe existir en el catalogo
        return redirect(request.referrer or url_for("explorar"))  # ignora claves invalidas
    fav = Favorito.query.filter_by(usuario_id=usuario_id,
                                   lugar_clave=clave).first()  # ya estaba guardado?
    if fav:                                        # si ya existia...
        db.session.delete(fav)                     # ...se quita (toggle)
    else:                                          # si no existia...
        db.session.add(Favorito(usuario_id=usuario_id,  # ...se guarda el favorito
                                lugar_clave=clave))
    db.session.commit()                            # persiste el cambio
    return redirect(request.referrer or url_for("favoritos"))  # regresa a la misma pagina


@app.route("/favoritos")
@login_requerido
def favoritos():
    """Pagina 'Mi viaje': lista los lugares guardados por el usuario."""
    usuario_id = session.get("usuario_id")         # id del usuario logueado (garantizado por el decorador)
    favs = (Favorito.query.filter_by(usuario_id=usuario_id)
            .order_by(Favorito.fecha.desc()).all())    # favoritos mas recientes primero
    lugares = []                                   # tarjetas a mostrar
    for f in favs:                                 # recorre cada favorito
        obj = TODOS_LUGARES.get(f.lugar_clave)     # resuelve la clave a su objeto POO
        if obj:                                    # si el lugar existe...
            lugares.append({"lugar": obj, "fecha": f.fecha})  # ...se agrega con su fecha
    return render_template("favoritos.html", lugares=lugares,
                           usuario=session.get("usuario", {}))


@app.route("/explorar")
@login_requerido
def explorar():
    zona = request.args.get("zona", "")            # filtro de zona elegido
    categoria = request.args.get("categoria", "")  # filtro de categoria elegido
    lugares = CATALOGO                             # catalogo completo desde la BD
    if zona:                                       # aplica filtro de zona
        lugares = [l for l in lugares if l.zona == zona]
    if categoria:                                  # aplica filtro de categoria
        lugares = [l for l in lugares if categoria in l.categorias]
    return render_template("explorar.html", lugares=lugares, zonas=ZONAS,
                           zona=zona, categoria=categoria,
                           categorias=COLUMNAS_CATEGORIA, total=len(CATALOGO))


@app.route("/gastronomia")
@login_requerido
def gastronomia():
    categorias = list(GASTRONOMIA_OCIO.keys())     # pestanas desde la BD
    activa = request.args.get("categoria", categorias[0])  # pestana activa
    if activa not in GASTRONOMIA_OCIO:             # pestana invalida?
        activa = categorias[0]                     # vuelve a la primera
    lugares = []                                   # tarjetas de la pestana activa
    for lg in GASTRONOMIA_OCIO[activa]:            # recorre los locales de la categoria
        lugares.append({"lugar": lg, "url_maps": lg.url_google_maps()})  # objeto + link
    total = sum(len(v) for v in GASTRONOMIA_OCIO.values())  # total de locales verificados
    return render_template("gastronomia.html", categorias=categorias,
                           activa=activa, lugares=lugares, total=total)


@app.route("/arbol", methods=["GET", "POST"])
@login_requerido
def arbol_view():
    if request.args.get("reset"):                  # boton reiniciar
        session["arbol_camino"] = []               # borra el camino recorrido
        return redirect(url_for("arbol_view"))
    if request.args.get("back"):                   # boton atras
        camino = session.get("arbol_camino", [])   # camino actual
        session["arbol_camino"] = camino[:-1]      # quita la ultima respuesta
        return redirect(url_for("arbol_view"))

    camino = session.get("arbol_camino", [])       # camino recorrido hasta ahora

    if request.method == "POST":                   # el usuario respondio una pregunta
        respuesta = request.form.get("respuesta")  # respuesta elegida
        if respuesta:                              # si es valida...
            camino = camino + [respuesta]          # ...se agrega al camino
            session["arbol_camino"] = camino       # ...y se guarda en la sesion
        return redirect(url_for("arbol_view"))

    nodo = arbol.navegar(camino)                   # nodo alcanzado con el camino
    if nodo is None:                               # camino invalido (sesion vieja)
        session["arbol_camino"] = []               # reinicia el camino
        return redirect(url_for("arbol_view"))

    lugar = arbol.obtener_lugar(nodo)              # lugar recomendado si es hoja
    # Si la hoja es una ZONA (Lampa, Juli...), resolver al atractivo concreto
    concreto = lugar_concreto_de(lugar.clave, set()) if lugar else None
    url_maps = lugar.url_google_maps() if lugar else None  # link a Google Maps

    if concreto and lugar:                         # Maps al lugar concreto
        url_maps = concreto.url_google_maps()
    return render_template("arbol.html", nodo=nodo, camino=camino, concreto=concreto,
                           lugar=lugar, url_maps=url_maps)


@app.route("/admin")
def admin():
    """Panel simple de estadisticas. Acceso: /admin?clave=chaski2026
    (o el valor de la variable de entorno CHASKI_ADMIN_CLAVE)."""
    if request.args.get("clave") != ADMIN_CLAVE:   # valida la clave de la URL
        return render_template("admin.html", autorizado=False), 403  # acceso denegado

    # ── LECTURA UNICA: 3 consultas en tota. Cada tabla se lee UNA vez y todos los indicadores se derivan de esas listas en memoria. ──
    usuarios = Usuario.query.order_by(Usuario.creado.desc()).all()  # todos los usuarios (1 consulta)
    recomendaciones = Recomendacion.query.all()    # historial completo (1 consulta)
    lugares_bd = Lugar.query.all()                 # catalogo completo (1 consulta)

    total_usuarios = len(usuarios)                 # total de turistas registrados
    total_recomendaciones = len(recomendaciones)   # total de recomendaciones dadas

    # ── Edad promedio de los visitantes (de la lista ya leida) ──
    edades = [u.edad for u in usuarios]            # todas las edades registradas
    edad_promedio = round(sum(edades) / len(edades), 1) if edades else 0  # promedio simple

    # ── UNA SOLA PASADA por el historial: cuenta lugares, zonas,
    #    intereses, votos y actividad por usuario al mismo tiempo ──
    zona_de = {l.clave: (l.zona or "Sin zona") for l in lugares_bd}      # mapa clave -> zona
    satisfaccion_de = {l.clave: l.satisfaccion for l in lugares_bd}      # mapa clave -> satisfaccion real
    conteo = {}                                    # clave -> veces recomendado
    conteo_zonas = {}                              # zona -> veces recomendada
    conteo_intereses = {}                          # interes -> veces pedido
    votos_por_lugar = {}                           # clave -> votos emitidos
    rec_por_usuario = {}                           # usuario_id -> n recomendaciones
    votos_total, positivos = 0, 0                  # feedback global
    for r in recomendaciones:                      # recorre el historial UNA vez
        conteo[r.lugar_clave] = conteo.get(r.lugar_clave, 0) + 1        # suma por lugar
        rec_por_usuario[r.usuario_id] = rec_por_usuario.get(r.usuario_id, 0) + 1  # suma por usuario
        zona = zona_de.get(r.lugar_clave)          # zona del lugar recomendado
        if zona:                                   # si el lugar existe en la BD...
            conteo_zonas[zona] = conteo_zonas.get(zona, 0) + 1          # ...suma a su zona
        if r.util is not None:                     # la fila tiene voto?
            votos_total += 1                       # cuenta el voto global
            votos_por_lugar[r.lugar_clave] = votos_por_lugar.get(r.lugar_clave, 0) + 1
            if r.util:                             # pulgar arriba?
                positivos += 1
        try:
            hechos = json.loads(r.hechos or "[]")  # deserializa los hechos guardados
        except ValueError:                         # JSON corrupto (no deberia pasar)
            hechos = []
        for h in hechos:                           # recorre los hechos de la consulta
            if h.startswith("interes_"):           # solo cuenta los intereses
                conteo_intereses[h] = conteo_intereses.get(h, 0) + 1

    # ── Favoritos: total y conteo por usuario en UNA consulta ──
    favoritos_bd = Favorito.query.all()            # todos los favoritos (1 consulta)
    total_favoritos = len(favoritos_bd)            # total de lugares guardados
    fav_por_usuario = {}                           # usuario_id -> n favoritos
    for f in favoritos_bd:                         # recorre los favoritos UNA vez
        fav_por_usuario[f.usuario_id] = fav_por_usuario.get(f.usuario_id, 0) + 1

    # ── TABLA DE USUARIOS (sin consultas extra: usa los mapas de arriba) ──
    usuarios_tabla = [{
        "nombre": u.nombre,                        # nombre del turista
        "edad": u.edad,                            # edad registrada
        "nacionalidad": u.nacionalidad or "-",     # nacionalidad elegida
        "primera": "Si" if u.primera_visita else "No",  # primera visita como texto
        "fecha": u.creado.strftime("%d/%m/%Y") if u.creado else "-",  # fecha dd/mm/aaaa
        "n_recomendaciones": rec_por_usuario.get(u.id, 0),   # sin consulta N+1
        "n_favoritos": fav_por_usuario.get(u.id, 0),         # sin consulta N+1
    } for u in usuarios]

    # ── Lugares mas recomendados (top 10, sin consultas dentro del bucle) ──
    mas_recomendados = [{
        "nombre": TODOS_LUGARES[clave].nombre if clave in TODOS_LUGARES else clave,
        "veces": n,                                # veces recomendado
        "satisfaccion": satisfaccion_de.get(clave, 4.0),  # satisfaccion actual (del mapa)
        "votos": votos_por_lugar.get(clave, 0),    # 0 => todavia es el 4.0 por defecto
    } for clave, n in sorted(conteo.items(), key=lambda x: x[1], reverse=True)[:10]]

    zonas_top = [{"nombre": z, "veces": n}         # lista ordenada para las barras
                 for z, n in sorted(conteo_zonas.items(),
                                    key=lambda x: x[1], reverse=True)]
    intereses_top = [{"nombre": INTERESES.get(h, h), "veces": n}   # etiqueta legible
                     for h, n in sorted(conteo_intereses.items(),
                                        key=lambda x: x[1], reverse=True)]
    pct_positivo = round(100 * positivos / votos_total) if votos_total else None  # % de utilidad

    return render_template("admin.html", autorizado=True,
                           total_usuarios=total_usuarios,
                           total_recomendaciones=total_recomendaciones,
                           total_favoritos=total_favoritos,
                           edad_promedio=edad_promedio,
                           usuarios_tabla=usuarios_tabla,
                           mas_recomendados=mas_recomendados,
                           zonas_top=zonas_top,
                           intereses_top=intereses_top,
                           votos_total=votos_total,
                           pct_positivo=pct_positivo)


if __name__ == "__main__":
    app.run(debug=True)                            # servidor de desarrollo en el puerto 5000
