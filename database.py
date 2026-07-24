# ============================================================
# DATABASE — Capa de persistencia del proyecto Chaski
# Universidad Nacional del Altiplano — Programacion Orientada a Objetos
# ============================================================


from datetime import datetime                      # para las columnas de fecha

import pandas as pd                                # solo se usa en el seed para leer el Excel
from flask_sqlalchemy import SQLAlchemy            # ORM que mapea clases a tablas SQLite
from sqlalchemy import text                        # para la mini-migracion de columnas nuevas
from werkzeug.security import (generate_password_hash,   # encripta la contrasena (hash seguro)
                               check_password_hash)      # verifica una contrasena contra su hash

# Instancia global del ORM; se conecta a la app con db.init_app(app)
db = SQLAlchemy()


# ─────────────────────────────────────────────────────────────
# MODELOS DE TABLAS (cada clase = una tabla en chaski.db)
# ─────────────────────────────────────────────────────────────

class Usuario(db.Model):
    """Tabla de turistas registrados en /registro (ahora con login propio)."""

    __tablename__ = "usuario"                                          # nombre explicito de la tabla
    id = db.Column(db.Integer, primary_key=True)                       # identificador unico autoincremental
    nombre = db.Column(db.String(120), nullable=False)                 # nombre completo del turista
    edad = db.Column(db.Integer, nullable=False)                       # edad validada entre 1 y 110
    nacionalidad = db.Column(db.String(60), default="Peruano")         # nacionalidad elegida en el formulario
    primera_visita = db.Column(db.Boolean, default=False)              # True si es su primera vez en Puno
    creado = db.Column(db.DateTime, default=datetime.utcnow)           # fecha y hora de registro

    # ── CREDENCIALES DEL LOGIN PROPIO ──
    # correo: sirve como nombre de usuario. Es UNICO. Se permite NULL en el
    # esquema SOLO para que los usuarios antiguos (creados antes del login)
    # no rompan la BD; para TODO registro nuevo, app.py lo exige obligatorio.
    correo = db.Column(db.String(120), unique=True, nullable=True)     # correo unico (usuario del login)
    # contrasena_hash: SIEMPRE guarda el hash de werkzeug, NUNCA texto plano.
    contrasena_hash = db.Column(db.String(255), nullable=True)         # contrasena encriptada

    # Relacion 1-a-muchos: un usuario tiene muchas recomendaciones
    recomendaciones = db.relationship("Recomendacion", backref="usuario", lazy=True)
    # Relacion 1-a-muchos: un usuario tiene muchos favoritos
    favoritos = db.relationship("Favorito", backref="usuario", lazy=True)

    # ── Encapsulamiento POO: la contrasena solo se toca via estos metodos ──
    def establecer_contrasena(self, contrasena: str):
        """Encripta la contrasena y guarda SOLO el hash (nunca el texto plano)."""
        self.contrasena_hash = generate_password_hash(contrasena)      # hash seguro de werkzeug

    def verificar_contrasena(self, contrasena: str) -> bool:
        """Compara una contrasena ingresada contra el hash guardado."""
        if not self.contrasena_hash:                                   # usuario antiguo sin contrasena...
            return False                                               # ...nunca puede iniciar sesion
        return check_password_hash(self.contrasena_hash, contrasena)  # True si coincide


def migrar_columnas_usuario():
    """
    Mini-migracion para bases de datos ya existentes (chaski.db creado
    ANTES del login): agrega las columnas correo y contrasena_hash con
    ALTER TABLE si faltan, sin borrar los datos que ya hay. En bases
    nuevas no hace nada (create_all ya crea las columnas).
    """
    filas = db.session.execute(text("PRAGMA table_info(usuario)")).fetchall()  # columnas actuales de la tabla
    columnas = {f[1] for f in filas}                                   # nombres de las columnas existentes
    if not columnas:                                                   # la tabla aun no existe...
        return                                                         # ...create_all la creara completa
    if "correo" not in columnas:                                       # falta la columna correo?
        db.session.execute(text(
            "ALTER TABLE usuario ADD COLUMN correo VARCHAR(120)"))     # la agrega (NULL para los antiguos)
        # Indice UNICO aparte (SQLite no permite UNIQUE en ADD COLUMN);
        # los NULL de los usuarios antiguos NO chocan entre si.
        db.session.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_usuario_correo ON usuario (correo)"))
    if "contrasena_hash" not in columnas:                              # falta la columna del hash?
        db.session.execute(text(
            "ALTER TABLE usuario ADD COLUMN contrasena_hash VARCHAR(255)"))  # la agrega
    db.session.commit()                                                # guarda los cambios de esquema


class Lugar(db.Model):
    """
    Tabla unica del catalogo turistico. REEMPLAZA la lectura del Excel:
    guarda los 103 lugares del Excel (tipo='catalogo') y los 14 lugares
    principales que antes estaban quemados en modelos.py (tipo='principal').
    """

    __tablename__ = "lugar"                                            # nombre explicito de la tabla
    id = db.Column(db.Integer, primary_key=True)                       # identificador unico autoincremental
    clave = db.Column(db.String(120), unique=True, nullable=False)     # slug unico, ej. 'sillustani'
    nombre = db.Column(db.String(200), nullable=False)                 # nombre visible, ej. 'Sillustani'
    zona = db.Column(db.String(120), default="")                       # zona o provincia del lugar
    descripcion = db.Column(db.Text, default="")                       # descripcion breve del lugar
    precio = db.Column(db.String(120), default="")                     # precio referencial como texto
    categorias = db.Column(db.String(300), default="")                 # categorias separadas por comas
    satisfaccion = db.Column(db.Float, default=4.0)                    # promedio de feedback (parte en 4.0)
    visitas = db.Column(db.Integer, default=0)                         # cuantas veces fue recomendado

    # ── Columnas extra SOLO para los 14 lugares principales (nulas en el catalogo) ──
    tipo = db.Column(db.String(20), default="catalogo")                # 'principal' o 'catalogo'
    nota = db.Column(db.String(300), default="")                       # columna 'Notas / Fuente' del Excel
    distancia = db.Column(db.String(120), nullable=True)               # distancia desde Puno, ej. '34 km'
    entrada = db.Column(db.String(120), nullable=True)                 # costo de entrada, ej. 'S/ 15.00'
    duracion = db.Column(db.String(120), nullable=True)                # duracion de la visita
    dificultad = db.Column(db.String(60), nullable=True)               # dificultad: Baja / Media / Alta
    transporte = db.Column(db.String(120), nullable=True)              # como llegar al lugar
    tip = db.Column(db.String(300), nullable=True)                     # consejo practico para el turista
    lat = db.Column(db.Float, nullable=True)                           # latitud GPS (solo principales)
    lon = db.Column(db.Float, nullable=True)                           # longitud GPS (solo principales)


class LugarGastronomia(db.Model):
    """
    Tabla aparte para gastronomia y ocio: sus campos (rating, resenas,
    direccion) son distintos a los del catalogo turistico, por eso es
    mas limpio separarla de la tabla Lugar.
    """

    __tablename__ = "lugar_gastronomia"                                # nombre explicito de la tabla
    id = db.Column(db.Integer, primary_key=True)                       # identificador unico autoincremental
    nombre = db.Column(db.String(200), nullable=False)                 # nombre del local
    categoria = db.Column(db.String(60), nullable=False)               # Restaurantes, Bares, Parques, etc.
    rating = db.Column(db.Float, default=0.0)                          # calificacion de Google Maps
    resenas = db.Column(db.Integer, default=0)                         # numero de resenas en Google Maps
    direccion = db.Column(db.String(200), default="")                  # direccion fisica en Puno
    precio = db.Column(db.String(120), default="")                     # rango de consumo, ej. 'Medio (S/30-60)'
    tip = db.Column(db.String(300), default="")                        # recomendacion o dato util
    lat = db.Column(db.Float, nullable=True)                           # latitud GPS del local
    lon = db.Column(db.Float, nullable=True)                           # longitud GPS del local


class Recomendacion(db.Model):
    """Historial: cada fila es una recomendacion #1 entregada en /resultado."""

    __tablename__ = "recomendacion"                                     # nombre explicito de la tabla
    id = db.Column(db.Integer, primary_key=True)                        # identificador unico autoincremental
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"),     # FK: a que usuario se le recomendo
                           nullable=False)
    lugar_clave = db.Column(db.String(120), nullable=False)             # clave del lugar recomendado
    hechos = db.Column(db.Text, default="[]")                           # hechos del motor guardados como JSON
    util = db.Column(db.Boolean, nullable=True)                         # feedback: True/False, None = sin votar
    fecha = db.Column(db.DateTime, default=datetime.utcnow)             # cuando se genero la recomendacion


class Favorito(db.Model):
    """Lugares que el usuario guardo en 'mi viaje'."""

    __tablename__ = "favorito"                                          # nombre explicito de la tabla
    id = db.Column(db.Integer, primary_key=True)                        # identificador unico autoincremental
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuario.id"),     # FK: dueno del favorito
                           nullable=False)
    lugar_clave = db.Column(db.String(120), nullable=False)             # clave del lugar guardado
    fecha = db.Column(db.DateTime, default=datetime.utcnow)             # cuando se guardo
    # Restriccion: un usuario no puede guardar el mismo lugar dos veces
    __table_args__ = (db.UniqueConstraint("usuario_id", "lugar_clave",
                                          name="uq_usuario_lugar"),)


# ─────────────────────────────────────────────────────────────
# DATOS SEMILLA — 14 lugares principales 
# ─────────────────────────────────────────────────────────────

DATOS_PRINCIPALES = [
    # Cada diccionario es una fila de la tabla Lugar con tipo='principal'
    dict(clave="sillustani", nombre="Sillustani",
         descripcion="Torres funerarias preincas (chullpas) junto a la Laguna Umayo.",
         distancia="34 km de Puno", entrada="S/ 15.00", duracion="3-4 horas",
         dificultad="Baja", transporte="Tour organizado / taxi",
         tip="Lleva abrigo y protector solar. Mejor en la manana.",
         lat=-15.7214, lon=-70.1590, zona="Puno (distrito Atuncolla)",
         precio="S/ 15.00", categorias="arqueologia,historia,fotografia"),
    dict(clave="uros", nombre="Islas Uros",
         descripcion="Islas flotantes de totora habitadas por la comunidad Uro.",
         distancia="5 km del puerto", entrada="S/ 15.00", duracion="3-4 horas",
         dificultad="Baja", transporte="Lancha turistica",
         tip="Sal temprano. Lleva efectivo para artesanias.",
         lat=-15.8194, lon=-69.9714, zona="Puno",
         precio="S/ 15.00", categorias="naturaleza,cultura,fotografia"),
    dict(clave="taquile", nombre="Isla Taquile",
         descripcion="Isla con textiles patrimonio UNESCO y vistas del Titicaca.",
         distancia="45 km de Puno", entrada="S/ 10.00", duracion="6-8 horas",
         dificultad="Media", transporte="Lancha turistica",
         tip="Combina con Islas Uros. Prueba la trucha fresca.",
         lat=-15.7725, lon=-69.6840, zona="Puno",
         precio="S/ 10.00", categorias="cultura,naturaleza,aventura,vivencial"),
    dict(clave="cutimbo", nombre="Cutimbo",
         descripcion="Chullpas y pinturas rupestres de 8,000 anios. Poco concurrido.",
         distancia="22 km de Puno", entrada="S/ 5.00", duracion="2-3 horas",
         dificultad="Media", transporte="Transporte propio",
         tip="Ideal para fotografos y aventureros.",
         lat=-16.0208, lon=-70.0051, zona="Puno (distrito Pichacani)",
         precio="S/ 5.00", categorias="arqueologia,aventura,fotografia"),
    dict(clave="pukara", nombre="Pukara",
         descripcion="Ciudad preinca con templo y museo arqueologico.",
         distancia="80 km de Puno", entrada="S/ 10.00", duracion="2-3 horas",
         dificultad="Baja", transporte="Transporte propio / bus",
         tip="Combina con artesania de toros Pukara.",
         lat=-15.0426, lon=-70.3688, zona="Lampa (distrito Pucara)",
         precio="S/ 10.00", categorias="arqueologia,historia,cultura"),
    dict(clave="aramu_muru", nombre="Aramu Muru",
         descripcion="Portal de piedra inca, la Puerta de los Dioses.",
         distancia="35 km de Puno", entrada="Gratuita", duracion="1-2 horas",
         dificultad="Baja", transporte="Transporte propio",
         tip="Lugar mistico. Perfecto al atardecer.",
         lat=-16.1705, lon=-69.5412, zona="Chucuito (cerca de Juli)",
         precio="Gratuita", categorias="misticismo,fotografia"),
    dict(clave="amantani", nombre="Isla Amantani",
         descripcion="Isla del Titicaca con turismo vivencial y los cerros Pachatata y Pachamama.",
         distancia="36 km de Puno (3h en lancha)", entrada="S/ 10.00 + S/ 20-30 hospedaje familiar",
         duracion="1-2 dias (incluye noche en la isla)", dificultad="Media",
         transporte="Lancha turistica",
         tip="Lleva un pequeno regalo para la familia anfitriona.",
         lat=-15.6662, lon=-69.7108, zona="Puno (distrito Amantani)",
         precio="S/ 10.00 + hospedaje", categorias="vivencial,naturaleza,misticismo"),
    dict(clave="chucuito", nombre="Chucuito (Inca Uyo)",
         descripcion="Templo de la Fertilidad de epoca inca-colonial, a orillas del lago.",
         distancia="18 km de Puno", entrada="S/ 5.00", duracion="1 hora",
         dificultad="Baja", transporte="Combi / colectivo",
         tip="Combinalo con una parada corta en el camino.",
         lat=-15.8922, lon=-69.8888, zona="Puno (distrito Chucuito)",
         precio="S/ 5.00", categorias="historia,misticismo,arqueologia"),
    dict(clave="juli", nombre="Juli",
         descripcion="La 'Roma de America': cuatro iglesias coloniales con arte virreinal.",
         distancia="80 km de Puno", entrada="S/ 5.00 por templo", duracion="3-4 horas",
         dificultad="Baja", transporte="Bus / colectivo",
         tip="Visita el templo de San Pedro y San Juan de Letran.",
         lat=-16.2122, lon=-69.4592, zona="Chucuito",
         precio="S/ 5.00 por templo", categorias="colonial,historia"),
    dict(clave="lampa", nombre="Lampa",
         descripcion="La 'Ciudad Rosada', con catacumbas y la Capilla Sixtina del Altiplano.",
         distancia="79 km de Puno", entrada="S/ 5.00 (iglesia y catacumbas)", duracion="2-3 horas",
         dificultad="Baja", transporte="Bus / colectivo",
         tip="Las catacumbas tienen restos humanos reales.",
         lat=-15.3597, lon=-70.3672, zona="Lampa",
         precio="S/ 5.00", categorias="colonial,historia,misticismo"),
    dict(clave="capachica", nombre="Capachica / Llachon",
         descripcion="Peninsula con comunidades de turismo vivencial y miradores al Titicaca.",
         distancia="64 km de Puno", entrada="S/ 20.00 (turismo vivencial)", duracion="1-2 dias",
         dificultad="Media", transporte="Bus + combi/lancha",
         tip="Experiencia con familias locales y gastronomia tipica.",
         lat=-15.7252, lon=-69.7868, zona="Puno (distrito Capachica)",
         precio="S/ 20.00", categorias="vivencial,naturaleza"),
    dict(clave="catedral_puno", nombre="Catedral de Puno",
         descripcion="Catedral barroca-mestiza ubicada en la Plaza de Armas de Puno.",
         distancia="Centro de Puno", entrada="Gratuita", duracion="30-45 minutos",
         dificultad="Baja", transporte="A pie",
         tip="Ideal si tienes pocas horas libres en la ciudad.",
         lat=-15.8402, lon=-70.0219, zona="Puno (ciudad)",
         precio="Gratuita", categorias="colonial,historia"),
    dict(clave="kuntur_wasi", nombre="Mirador Kuntur Wasi",
         descripcion="Mirador con vista panoramica de la ciudad de Puno y el Lago Titicaca.",
         distancia="1.5 km del centro", entrada="S/ 2.00", duracion="1-2 horas",
         dificultad="Media (escaleras)", transporte="A pie / taxi",
         tip="Mejor al atardecer, lleva agua para la subida.",
         lat=-15.8472, lon=-70.0300, zona="Puno (ciudad)",
         precio="S/ 2.00", categorias="fotografia,naturaleza,aventura"),
    dict(clave="museo_dreyer", nombre="Museo Carlos Dreyer",
         descripcion="Museo con coleccion de arte precolombino, colonial y republicano.",
         distancia="Centro de Puno", entrada="S/ 10.00 extranjero / S/ 5.00 nacional",
         duracion="1 hora", dificultad="Baja", transporte="A pie",
         tip="Combinalo con la Catedral, estan a pocas cuadras.",
         lat=-15.8409, lon=-70.0227, zona="Puno (ciudad)",
         precio="S/ 5.00 - S/ 10.00", categorias="arqueologia,historia,cultura"),
]


# ─────────────────────────────────────────────────────────────
# DATOS SEMILLA — Gastronomia y ocio
# Cada tupla: (nombre, categoria, rating, resenas, direccion, precio, tip, lat, lon)
# ─────────────────────────────────────────────────────────────

DATOS_GASTRONOMIA = [
    ("Mojsa Restaurant", "Restaurantes", 4.4, 1642, "Jr. Lima 635, Puno", "Medio (S/30-60)",
     "Cocina punena gourmet. Recomendado: alpaca a la parrilla y trucha curada.", -15.8404, -70.0276),
    ("Sushi Ten Bento", "Restaurantes", 4.8, 309, "Ancash 239, Puno", "Medio-alto (S/40-70)",
     "Unico restaurante japones autentico de la ciudad.", -15.8420, -70.0284),
    ("PIZZCO Pizzas & Drinks", "Restaurantes", 4.8, 424, "Jr. Puno 513, Puno", "Medio (S/25-45)",
     "Pizzas artesanales, buen ambiente, abierto hasta las 11:30pm.", -15.8411, -70.0283),
    ("Cafe Bar de la Casa del Corregidor", "Restaurantes", 4.3, 1058, "Jr. Deustua 576, Puno", "Medio (S/20-40)",
     "Patio colonial muy bonito, ideal para desayuno o brunch.", -15.8404, -70.0288),
    ("The Secret Beer Bar Pilsencita", "Bares", 4.9, 163, "Centro de Puno (cerca de Jr. Lima)", "Medio (S/15-30)",
     "Bar escondido tipo 'speakeasy' con cervezas artesanales peruanas.", -15.8402, -70.0271),
    ("Positive Rock 'n Reggae", "Bares", 4.3, 276, "Jr. Lima 378, Puno", "Medio (S/15-35)",
     "Musica en vivo, buenos cocteles (Coca Sour), ambiente relajado.", -15.8388, -70.0281),
    ("Discoteca Bryndis", "Vida Nocturna", 4.5, 2, "Jr. Libertad 235, Puno", "Medio",
     "Discoteca local bien calificada (pocas resenas todavia).", -15.8390, -70.0272),
    ("Bonnelato", "Heladerias", 4.8, 38, "Av. Circunvalacion Sur 603, Puno", "Medio (S/5-10)",
     "Helados artesanales de sabores andinos unicos.", -15.8446, -70.0277),
    ("Julpi Gelato", "Heladerias", 4.0, 21, "Moquegua 334, Puno", "Bajo (S/3-8)",
     "Gelato italiano, sabores locales como chicha morada.", -15.8400, -70.0263),
    ("Plaza Mayor de Puno", "Parques", 4.4, 10529, "Centro historico de Puno", "Gratuito",
     "Plaza principal junto a la Catedral. Ideal para caminar al atardecer.", -15.8406, -70.0280),
    ("Pino Park", "Parques", 4.3, 5317, "Jr. Lima, Puno", "Gratuito",
     "Parque rodeado de restaurantes y tiendas.", -15.8378, -70.0281),
    ("Parque de la Cultura", "Parques", 4.0, 715, "Jr. Cahuide 204, Puno", "Gratuito",
     "Cerca del mercado central, buen lugar para ver la vida local.", -15.8387, -70.0242),

    # ── Ampliacion (coordenadas obtenidas de los enlaces de Google Maps proporcionados; rating/resenas usan un valor referencial 4.0/0
    #  porque Google Maps no expone esos datos via enlace compartido — ──
    ("Pollería Parador Chicken", "Pollerias", 4.0, 0, "Jr. Lima, Puno (cdra. 3, cerca de Parque Pino)",
     "Bajo-medio (S/15-25)", "Pollo a la brasa, buena opcion para grupos.", -15.8372365, -70.0265899),
    ("Pollería El Rancho", "Pollerias", 4.0, 0, "Jr. Lima, Puno (cdra. 3)",
     "Bajo-medio (S/15-25)", "Pollo a la brasa, cerca del Parador Chicken.", -15.8373863, -70.0270805),
    ("Helados Chep's", "Heladerias", 4.0, 0, "Jr. Lima, Puno (frente al Parque Pino)",
     "Bajo (S/3-8)", "Heladeria clasica de la calle Lima, ideal para el paseo por el centro.", -15.8382183, -70.0281396),
    ("Ekekos Restobar Pizzeria", "Restaurantes", 4.0, 0, "Jr. Lima 365, Puno",
     "Medio (S/20-40)", "Pizzas a lena y platos de pasta, abierto hasta tarde, ambiente internacional.", -15.8382183, -70.0281396),
    ("Moha", "Bares", 4.0, 0, "Jr. Lima, Puno (zona de bares del centro)",
     "Medio (S/20-40)", "Lounge bar de la calle Lima.", -15.8382183, -70.0281396),
    ("Pacha", "Vida Nocturna", 4.0, 0, "Jr. Lima, Puno (zona de bares del centro)",
     "Medio (S/20-40)", "Discoteca/lounge de la calle Lima.", -15.8382183, -70.0281396),
    ("Tulipans Restaurant & Pizzeria", "Restaurantes", 4.0, 0, "Jr. Lima, Puno",
     "Medio (S/20-40)", "Restaurante y pizzeria en la calle Lima.", -15.8382183, -70.0281396),
    ("Domino", "Vida Nocturna", 4.0, 0, "Puno (centro)",
     "Medio (S/20-40)", "Local de vida nocturna del centro de Puno.", -15.8391972, -70.0282227),
    ("The Simp Zone", "Bares", 4.0, 0, "Puno (centro)",
     "Medio (S/20-40)", "Bar del centro de Puno.", -15.8383057, -70.0287629),
]

# Orden fijo de las pestanas de gastronomia 
ORDEN_CATEGORIAS_GASTRO = ["Restaurantes", "Bares", "Vida Nocturna", "Heladerias", "Pollerias", "Parques"]

def _leer_excel(ruta_excel):
    """Lee el Excel de 103 lugares con la MISMA logica del app.py original."""
    df = pd.read_excel(ruta_excel, header=1)                           # la cabecera real esta en la fila 2
    cols = ["zona", "nombre", "descripcion", "precio", "notas",        # nombres cortos de columnas
            "arqueologia", "naturaleza", "cultura", "misticismo",
            "aventura", "fotografia", "historia", "colonial", "vivencial"]
    df.columns = cols                                                  # renombra las 14 columnas
    df = df.iloc[1:].reset_index(drop=True)                            # descarta la fila de titulos repetidos
    df = df.dropna(subset=["nombre"]).copy()                           # elimina filas sin nombre de lugar
    df["nombre"] = df["nombre"].str.strip()                            # limpia espacios en los nombres
    return df                                                          # retorna el DataFrame limpio


def seed_db(ruta_excel):
    """
    Migra TODO el catalogo a la base de datos UNA sola vez:
    - Los 14 lugares principales (DATOS_PRINCIPALES) con tipo='principal'.
    - Los 103 lugares del Excel con tipo='catalogo'.
    - La gastronomia (DATOS_GASTRONOMIA) a su tabla propia.
    Solo se ejecuta si la tabla Lugar esta vacia; despues del seed,
    el Excel ya no se vuelve a leer nunca.
    """
    # Importa aqui para evitar dependencias circulares con modelos.py
    from modelos import clave_desde_nombre, COLUMNAS_CATEGORIA

    if Lugar.query.first() is not None:                                # si ya hay lugares en la BD...
        return False                                                   # ...no hace nada (seed ya ejecutado)

    claves_usadas = set()                                              # controla claves unicas

    # ── 1) Sembrar primero los 14 lugares principales ──
    for datos in DATOS_PRINCIPALES:                                    # recorre cada lugar principal
        lugar = Lugar(tipo="principal", satisfaccion=4.0, visitas=0,   # crea la fila con valores base
                      **datos)                                         # y todos los campos del diccionario
        db.session.add(lugar)                                          # agrega la fila a la sesion
        claves_usadas.add(datos["clave"])                              # reserva la clave

    # ── 2) Sembrar los 103 lugares del Excel ──
    df = _leer_excel(ruta_excel)                                       # lee el Excel una unica vez
    for _, fila in df.iterrows():                                      # recorre cada fila del Excel
        nombre = str(fila["nombre"]).strip()                           # nombre limpio del lugar
        clave = clave_desde_nombre(nombre)                             # genera el slug del lugar
        while clave in claves_usadas:                                  # si la clave ya existe (repetidos)...
            clave = f"{clave}_{len(claves_usadas)}"                    # ...agrega un sufijo numerico
        claves_usadas.add(clave)                                       # reserva la clave final
        categorias = [c for c in COLUMNAS_CATEGORIA                    # detecta las categorias marcadas
                      if str(fila.get(c, "")).strip().upper() == "X"]  # con una 'X' en el Excel
        lugar = Lugar(                                                 # crea la fila del catalogo
            clave=clave,                                               # slug unico
            nombre=nombre,                                             # nombre visible
            zona=str(fila.get("zona", "") or "").strip(),              # zona / provincia
            descripcion=str(fila.get("descripcion", "") or "").strip(),  # descripcion breve
            precio=str(fila.get("precio", "") or "").strip(),          # precio referencial
            nota=str(fila.get("notas", "") or "").strip(),             # columna de notas / fuente
            categorias=",".join(categorias),                           # categorias como texto con comas
            tipo="catalogo",                                           # marca que viene del Excel
            satisfaccion=4.0,                                          # satisfaccion inicial
            visitas=0,                                                 # contador de visitas inicial
        )
        db.session.add(lugar)                                          # agrega la fila a la sesion

    # ── 3) Sembrar la gastronomia en su tabla aparte ──
    for (nombre, categoria, rating, resenas,                           # desempaqueta cada tupla
         direccion, precio, tip, lat, lon) in DATOS_GASTRONOMIA:
        local = LugarGastronomia(nombre=nombre, categoria=categoria,   # crea la fila del local
                                 rating=rating, resenas=resenas,
                                 direccion=direccion, precio=precio,
                                 tip=tip, lat=lat, lon=lon)
        db.session.add(local)                                          # agrega la fila a la sesion

    db.session.commit()                                                # guarda todo en chaski.db
    return True                                                        # indica que el seed se ejecuto
