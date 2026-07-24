# ============================================================
# MODELOS — Clases POO del proyecto Chaski
# Universidad Nacional del Altiplano — Programacion Orientada a Objetos
# ============================================================

import re                                          # expresiones regulares (slug)
import unicodedata                                 # normalizacion de tildes (slug)
from abc import ABC, abstractmethod                # clases abstractas de Python
from urllib.parse import quote_plus                # codificar nombres en URLs de Maps


class LugarBase(ABC):
    """Clase base abstracta para cualquier lugar recomendable por la app."""

    def __init__(self, nombre: str, descripcion: str, lat: float, lon: float, tip: str = ""):
        self._nombre = nombre                      # nombre visible del lugar (privado)
        self._descripcion = descripcion            # descripcion breve (privada)
        self._lat = lat                            # latitud GPS (privada)
        self._lon = lon                            # longitud GPS (privada)
        self._tip = tip                            # consejo o nota util (privada)

    # ── Getters de solo lectura (encapsulamiento) ──
    @property
    def nombre(self) -> str:
        return self._nombre                        # expone el nombre sin permitir modificarlo

    @property
    def descripcion(self) -> str:
        return self._descripcion                   # expone la descripcion de solo lectura

    @property
    def lat(self) -> float:
        return self._lat                           # expone la latitud de solo lectura

    @property
    def lon(self) -> float:
        return self._lon                           # expone la longitud de solo lectura

    @property
    def tip(self) -> str:
        return self._tip                           # expone el consejo de solo lectura

    # ── Metodo abstracto: cada subclase decide que mostrar ──
    @abstractmethod
    def ficha(self) -> dict:
        """Retorna {etiqueta: valor} con los datos a mostrar en pantalla."""
        raise NotImplementedError                  # obliga a implementarlo en las subclases

    # ── Metodo abstracto adicional: cada subclase expone su precio
    #    con su propia logica (POLIMORFISMO) ──
    @abstractmethod
    def precio_estimado(self) -> str:
        """Retorna el precio o costo referencial del lugar."""
        raise NotImplementedError                  # obliga a implementarlo en las subclases

    # ── Metodo comun reutilizado por todas las subclases ──
    def url_google_maps(self, lat_origen: float = None, lon_origen: float = None) -> str:
        """Construye el link de Google Maps. Si hay ubicacion de origen,
        traza la ruta completa; si no, solo apunta al destino."""
        if lat_origen is not None and lon_origen is not None:          # si conocemos el origen del usuario...
            return (f"https://www.google.com/maps/dir/{lat_origen},{lon_origen}/"
                    f"{self._lat},{self._lon}/?travelmode=driving")    # ...ruta completa origen -> destino
        return (f"https://www.google.com/maps/dir/?api=1&destination="
                f"{self._lat},{self._lon}&travelmode=driving")         # solo destino: Maps usa el GPS real


class LugarTuristico(LugarBase):
    """Atractivo turistico principal (sitio arqueologico, isla, mirador, etc.)."""

    def __init__(self, clave: str, nombre: str, descripcion: str, distancia: str,
                 entrada: str, duracion: str, dificultad: str, transporte: str,
                 tip: str, lat: float, lon: float, provincia: str = "",
                 categorias: set = None):
        super().__init__(nombre, descripcion, lat, lon, tip)   # inicializa la parte comun heredada
        self._clave = clave                        # slug unico, ej. 'sillustani'
        self._distancia = distancia                # distancia desde Puno, ej. '34 km'
        self._entrada = entrada                    # costo de entrada, ej. 'S/ 15.00'
        self._duracion = duracion                  # duracion estimada de la visita
        self._dificultad = dificultad              # dificultad: Baja / Media / Alta
        self._transporte = transporte              # como llegar al lugar
        self._provincia = provincia                # provincia o zona del lugar
        self._categorias = set(categorias or [])   # categorias de interes (vienen de la BD)

    @property
    def clave(self) -> str:
        return self._clave                         # expone la clave de solo lectura

    @property
    def entrada(self) -> str:
        return self._entrada                       # expone la entrada de solo lectura

    @property
    def distancia(self) -> str:
        return self._distancia                     # expone la distancia de solo lectura

    @property
    def duracion(self) -> str:
        return self._duracion                      # expone la duracion de solo lectura

    @property
    def provincia(self) -> str:
        return self._provincia                     # expone la provincia de solo lectura

    @property
    def zona(self) -> str:
        return self._provincia                     # alias: en las tarjetas se muestra como zona

    @property
    def categorias(self) -> set:
        return set(self._categorias)               # copia defensiva del set de categorias

    # ── Polimorfismo: implementacion propia de ficha() ──
    def ficha(self) -> dict:
        return {
            "Provincia": self._provincia,          # provincia del lugar
            "Distancia": self._distancia,          # distancia desde Puno
            "Entrada": self._entrada,              # costo de entrada
            "Duracion": self._duracion,            # duracion de la visita
            "Dificultad": self._dificultad,        # nivel de dificultad
            "Transporte": self._transporte,        # medio de transporte sugerido
            "Consejo": self._tip,                  # consejo practico
        }

    # ── Polimorfismo: el precio de un sitio turistico es su entrada ──
    def precio_estimado(self) -> str:
        return self._entrada                       # retorna el costo de entrada


class LugarGastronomico(LugarBase):
    """Restaurante, bar, discoteca, heladeria o parque (datos de Google Maps)."""

    def __init__(self, nombre: str, categoria: str, rating: float, resenas: int,
                 direccion: str, precio: str, tip: str, lat: float, lon: float):
        super().__init__(nombre, descripcion="", lat=lat, lon=lon, tip=tip)  # parte comun heredada
        self._clave = clave_desde_nombre(nombre)    # slug para buscar su foto (P1: fotos reales)
        self._categoria = categoria                # tipo de local: Restaurantes, Bares, etc.
        self._rating = rating                      # calificacion de Google Maps
        self._resenas = resenas                    # numero de resenas en Google Maps
        self._direccion = direccion                # direccion fisica en Puno
        self._precio = precio                      # rango de consumo, ej. 'Medio (S/30-60)'

    @property
    def clave(self) -> str:
        return self._clave                         # slug del nombre, para buscar su foto

    @property
    def rating(self) -> float:
        return self._rating                        # expone el rating de solo lectura

    @property
    def categoria(self) -> str:
        return self._categoria                     # expone la categoria de solo lectura

    # ── Polimorfismo: implementacion distinta de ficha() ──
    def ficha(self) -> dict:
        llenas = round(self._rating)               # estrellas llenas segun el rating
        estrellas = "★" * llenas + "☆" * (5 - llenas)  # dibuja las estrellas como texto
        return {
            "Calificacion": f"{estrellas}  {self._rating:.1f}  ({self._resenas:,} resenas)",
            "Direccion": self._direccion,          # direccion del local
            "Precio": self._precio,                # rango de consumo
            "Tip": self._tip,                      # recomendacion util
        }

    # ── Polimorfismo: el precio de un local es su rango de consumo ──
    def precio_estimado(self) -> str:
        return self._precio                        # retorna el rango de consumo


class LugarExcel(LugarBase):
    """
    Lugar del catalogo regional (los 103 lugares de las 13 provincias,
    originalmente en el Excel y ahora en la tabla Lugar de la BD).
    No tiene coordenadas GPS verificadas: la ruta en Google Maps se
    resuelve por nombre. Tercer ejemplo de HERENCIA y POLIMORFISMO.

    NOTA (bug corregido): antes esta clase estaba definida DOS veces
    con constructores distintos. Se dejo UNA sola version, con el
    parametro `nota` que es como la usa app.py.
    """

    def __init__(self, clave: str, nombre: str, zona: str, descripcion: str,
                 precio: str, nota: str, categorias: set):
        super().__init__(nombre, descripcion, lat=0.0, lon=0.0, tip=nota)  # la nota se guarda como tip
        self._clave = clave                        # slug unico del lugar
        self._zona = zona                          # zona o provincia
        self._precio = precio                      # precio referencial como texto
        self._categorias = set(categorias)         # categorias marcadas para este lugar

    @property
    def clave(self) -> str:
        return self._clave                         # expone la clave de solo lectura

    @property
    def zona(self) -> str:
        return self._zona                          # expone la zona de solo lectura

    @property
    def provincia(self) -> str:
        return self._zona                          # alias: compatibilidad con las tarjetas

    @property
    def categorias(self) -> set:
        return set(self._categorias)               # copia defensiva del set de categorias

    # ── Polimorfismo: ficha propia del catalogo ──
    def ficha(self) -> dict:
        ficha = {"Zona": self._zona, "Precio": self._precio}  # datos basicos del catalogo
        if self._tip:                              # si hay nota del Excel...
            ficha["Nota"] = self._tip              # ...se agrega a la ficha
        return ficha                               # retorna la ficha completa

    # ── Polimorfismo: su precio es el del catalogo ──
    def precio_estimado(self) -> str:
        return self._precio                        # retorna el precio referencial

    # ── Polimorfismo: sin GPS, Google Maps resuelve por nombre ──
    def url_google_maps(self, lat_origen=None, lon_origen=None) -> str:
        destino = quote_plus(f"{self._nombre}, {self._zona}, Puno, Peru")  # texto de busqueda
        return (f"https://www.google.com/maps/dir/?api=1"
                f"&destination={destino}&travelmode=driving")  # ruta por nombre del lugar


# ─────────────────────────────────────────────────────────────
# UTILIDADES
# ─────────────────────────────────────────────────────────────

def clave_desde_nombre(nombre: str) -> str:
    """Genera la clave/slug de un lugar: minusculas, sin tildes, con _."""
    s = str(nombre).lower().strip()                # minusculas y sin espacios extremos
    s = "".join(ch for ch in unicodedata.normalize("NFD", s)
                if unicodedata.category(ch) != "Mn")  # elimina tildes y diacriticos
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")   # reemplaza simbolos por guion bajo
    return s                                       # retorna el slug final


# Columnas/categorias de interes del proyecto (mismo orden del Excel original)
COLUMNAS_CATEGORIA = ["arqueologia", "naturaleza", "cultura", "misticismo",
                      "aventura", "fotografia", "historia", "colonial", "vivencial"]


# ─────────────────────────────────────────────────────────────
# FUNCIONES DE FABRICA — construyen objetos POO desde filas de la BD
# (patron Factory simple: la BD guarda datos planos, aqui se
#  convierten en objetos con comportamiento)
# ─────────────────────────────────────────────────────────────

def _categorias_de(fila_db) -> set:
    """Convierte el texto 'a,b,c' de la BD en un set de categorias."""
    texto = fila_db.categorias or ""               # texto de categorias (puede estar vacio)
    return {c.strip() for c in texto.split(",") if c.strip()}  # separa por comas y limpia


def lugar_principal_desde_fila(fila_db) -> LugarTuristico:
    """Construye un LugarTuristico desde una fila tipo='principal' de la tabla Lugar."""
    return LugarTuristico(
        clave=fila_db.clave,                       # slug unico
        nombre=fila_db.nombre,                     # nombre visible
        descripcion=fila_db.descripcion or "",     # descripcion breve
        distancia=fila_db.distancia or "",         # distancia desde Puno
        entrada=fila_db.entrada or "",             # costo de entrada
        duracion=fila_db.duracion or "",           # duracion de la visita
        dificultad=fila_db.dificultad or "",       # nivel de dificultad
        transporte=fila_db.transporte or "",       # transporte sugerido
        tip=fila_db.tip or "",                     # consejo practico
        lat=fila_db.lat,                           # latitud GPS
        lon=fila_db.lon,                           # longitud GPS
        provincia=fila_db.zona or "",              # provincia / zona
        categorias=_categorias_de(fila_db),        # categorias desde la BD
    )


def lugar_catalogo_desde_fila(fila_db) -> LugarExcel:
    """Construye un LugarExcel desde una fila tipo='catalogo' de la tabla Lugar."""
    return LugarExcel(
        clave=fila_db.clave,                       # slug unico
        nombre=fila_db.nombre,                     # nombre visible
        zona=fila_db.zona or "",                   # zona / provincia
        descripcion=fila_db.descripcion or "",     # descripcion breve
        precio=fila_db.precio or "",               # precio referencial
        nota=fila_db.nota or "",                   # nota / fuente del catalogo
        categorias=_categorias_de(fila_db),        # categorias desde la BD
    )


def lugar_gastronomico_desde_fila(fila_db) -> LugarGastronomico:
    """Construye un LugarGastronomico desde una fila de la tabla LugarGastronomia."""
    return LugarGastronomico(
        nombre=fila_db.nombre,                     # nombre del local
        categoria=fila_db.categoria,               # tipo de local
        rating=fila_db.rating or 0.0,              # calificacion de Google Maps
        resenas=fila_db.resenas or 0,              # numero de resenas
        direccion=fila_db.direccion or "",         # direccion fisica
        precio=fila_db.precio or "",               # rango de consumo
        tip=fila_db.tip or "",                     # recomendacion util
        lat=fila_db.lat or 0.0,                    # latitud GPS
        lon=fila_db.lon or 0.0,                    # longitud GPS
    )
