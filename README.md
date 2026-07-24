# 🧭 Chaski — Sistema Recomendador de Rutas Turísticas para la Región Puno

> Aplicación web con Flask, SQLite, sistema experto *forward chaining* y árbol de decisiones.
> Proyecto de **Programación Orientada a Objetos II** — Universidad Nacional del Altiplano, Puno.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0+-000000?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![Licencia](https://img.shields.io/badge/Licencia-MIT-green?style=flat-square)

---

## 📖 Descripción

**Chaski** —nombre del mensajero del Tahuantinsuyo— resuelve un problema concreto del turismo en Puno: existen más de cien atractivos documentados en trece provincias, pero ninguna herramienta cruza las preferencias reales del visitante con ese catálogo para entregar una recomendación justificada.

El sistema captura cuatro dimensiones del viajero (intereses, tiempo disponible, presupuesto y transporte) y las procesa con dos modelos de inteligencia artificial simbólica complementarios, entregando destinos ordenados y **explicando qué reglas motivaron cada recomendación**.

## ✨ Características

| | Funcionalidad |
|---|---|
| 🧠 | **Sistema experto** con 36 reglas y encadenamiento hacia adelante |
| 🌳 | **Árbol de decisiones** navegable pregunta por pregunta |
| 📊 | **Score híbrido** que combina reglas, categorías, popularidad y satisfacción real |
| 🔍 | **Modo explicación**: muestra las reglas que se dispararon y por qué |
| 🗺️ | **117 lugares** (14 principales + 103 del catálogo regional en 13 provincias) |
| 🍽️ | **21 establecimientos** de gastronomía y ocio en seis categorías |
| 🔐 | **Autenticación propia** con contraseñas cifradas (werkzeug) |
| ⭐ | **Favoritos** persistentes por usuario |
| 📈 | **Panel administrativo** con métricas agregadas de uso |
| 📍 | **Rutas en Google Maps** desde la ubicación GPS del navegador |

---

## 🚀 Instalación

```bash
# Clonar el repositorio
git clone https://github.com/Nietoo2006/chaski.git
cd chaski

# Crear entorno virtual (recomendado)
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
.venv\Scripts\activate           # Windows

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar
python app.py
```

Abre **http://localhost:5000** en el navegador.

En el **primer arranque** la aplicación crea `chaski.db` y ejecuta la siembra automática: migra los 103 lugares del Excel, los 14 lugares principales y la gastronomía a la base de datos. Desde ese momento todo se lee de SQLite y el archivo Excel deja de utilizarse.

> Para reiniciar la base desde cero: elimina `chaski.db` y vuelve a ejecutar `python app.py` (el Excel debe estar presente solo para ese re-sembrado).

### Variables de entorno

| Variable | Uso | Valor por defecto |
|---|---|---|
| `CHASKI_SECRET_KEY` | Clave secreta de las sesiones Flask | `chaski-dev-no-usar-en-produccion` |
| `CHASKI_ADMIN_CLAVE` | Clave del panel `/admin?clave=...` | `chaski2026` |

⚠️ Los valores por defecto son **solo para desarrollo local**. Define ambas variables antes de cualquier despliegue.

Copia `.env.example` como `.env` y ajusta los valores:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # genera una clave segura
```

---

## 🖼️ Sobre las imágenes

Las 126 fotografías de `static/imagenes/` están optimizadas como JPEG progresivo a un ancho máximo de 1400 px y calidad 82. El conjunto pesa **26 MB** en lugar de los 471 MB de los PNG originales, sin pérdida perceptible en pantalla.

El código resuelve las extensiones dinámicamente (`imagen_de()` prueba `.jpg`, `.jpeg`, `.png` y `.webp`), así que puedes sustituir cualquier foto sin tocar el código: basta con respetar el *slug* del lugar como nombre de archivo.

---

## 🏗️ Arquitectura

```
chaski/
├── app.py                    # Servidor Flask: 13 rutas HTTP y orquestación
├── database.py               # Capa ORM: 5 tablas, migración y siembra inicial
├── modelos.py                # Dominio POO: jerarquía de lugares + fábricas
├── sistema_experto.py        # Motor forward chaining + score híbrido
├── arbol_decisiones.py       # Segundo modelo: árbol navegable
├── requirements.txt
├── templates/                # 13 plantillas Jinja2 con Tailwind CSS
│   ├── base.html
│   ├── portada.html
│   ├── registro.html
│   ├── login.html
│   ├── preferencias.html
│   ├── resultado.html
│   ├── explorar.html
│   ├── gastronomia.html
│   ├── arbol.html
│   ├── favoritos.html
│   └── admin.html
├── static/imagenes/          # 126 fotografías de los destinos
└── docs/
    ├── uml/                  # 5 diagramas PlantUML
    └── informe/              # Informe técnico en LaTeX
```

### Capas

| Capa | Módulo | Responsabilidad |
|---|---|---|
| Presentación | `templates/` | Interfaz móvil con Jinja2 y Tailwind |
| Controlador | `app.py` | Rutas HTTP, sesión y orquestación |
| Dominio | `modelos.py` | Jerarquía POO y funciones de fábrica |
| Inteligencia | `sistema_experto.py`, `arbol_decisiones.py` | Inferencia y puntuación |
| Persistencia | `database.py` | Tablas ORM sobre SQLite |

---

## 🎓 Pilares POO aplicados

**Abstracción** — `LugarBase` hereda de `ABC` y declara los métodos abstractos `ficha()` y `precio_estimado()`, que toda subclase está obligada a implementar.

**Encapsulamiento** — Todos los atributos usan prefijo `_` y se exponen exclusivamente mediante `@property` de solo lectura. El manejo de contraseñas queda confinado a `establecer_contrasena()` y `verificar_contrasena()`, de modo que resulta estructuralmente difícil almacenar texto plano por descuido.

**Herencia** — Tres clases concretas derivan de `LugarBase`:

| Clase | Cantidad | Particularidad |
|---|---|---|
| `LugarTuristico` | 14 | Coordenadas GPS verificadas, entrada, duración, dificultad |
| `LugarExcel` | 103 | Catálogo regional sin GPS; ruta resuelta por nombre |
| `LugarGastronomico` | 21 | Calificación y reseñas de Google Maps |

**Polimorfismo** — `precio_estimado()` responde con datos de naturaleza distinta según el tipo: costo de entrada, rango de consumo o precio referencial. `LugarExcel` sobrescribe además `url_google_maps()` para resolver el destino por nombre en lugar de coordenadas.

**Factory** — Las funciones de fábrica en `modelos.py` convierten filas planas de la base en objetos con comportamiento.

---

## 🧠 Motor de inferencia

El sistema experto implementa **encadenamiento hacia adelante**: parte de los hechos declarados, dispara las reglas cuyas condiciones se satisfacen y agrega las conclusiones a la memoria de trabajo. El ciclo se repite mientras se produzcan hechos nuevos.

Esa repetición habilita el encadenamiento entre niveles. Las reglas de segundo nivel operan sobre conclusiones previas:

```python
# Primer nivel: hechos del usuario → destino
motor.agregar_regla(["interes_naturaleza", "tiempo_dia_completo"],
                    "recomendar_uros", ...)

motor.agregar_regla(["interes_cultura", "tiempo_dia_completo",
                     "presupuesto_medio"],
                    "recomendar_taquile", ...)

# Segundo nivel: conclusiones previas → ruta combinada
motor.agregar_regla(["recomendar_uros", "recomendar_taquile"],
                    "recomendar_ruta_lago",
                    "RUTA DEL LAGO: Uros (mañana) + Taquile (tarde).", 4.8)
```

### Score híbrido

Las conclusiones se reordenan combinando cuatro factores normalizados:

```
score = 0.50 · reglas + 0.30 · categorías + 0.10 · popularidad + 0.10 · satisfacción
```

El peso dominante recae sobre las reglas expertas; los tres factores restantes actúan como ajuste fino. La popularidad y la satisfacción provienen de datos reales acumulados en la base, de modo que **el sistema mejora sus recomendaciones conforme acumula retroalimentación**.

---

## 🗄️ Modelo de datos

| Tabla | Contenido |
|---|---|
| `usuario` | Turistas registrados con credenciales cifradas |
| `lugar` | 117 filas; el campo `tipo` distingue *principal* de *catalogo* |
| `lugar_gastronomia` | 21 establecimientos con rating y dirección |
| `recomendacion` | Historial con los hechos serializados en JSON |
| `favorito` | Lugares guardados, con unicidad compuesta por usuario |

---

## 🌐 Rutas

| Ruta | Método | Función |
|---|---|---|
| `/` | GET | Portada de acceso |
| `/inicio` | GET | Bienvenida con destino destacado |
| `/registro` | GET·POST | Alta de usuario con cifrado |
| `/login` | GET·POST | Autenticación |
| `/logout` | GET | Cierre de sesión |
| `/preferencias` | GET·POST | Captura de hechos |
| `/resultado` | GET | Inferencia y recomendaciones 🔒 |
| `/feedback` | POST | Valoración y recálculo de satisfacción |
| `/favorito/<clave>` | POST | Alternancia de favorito 🔒 |
| `/favoritos` | GET | Lugares guardados 🔒 |
| `/explorar` | GET | Catálogo con filtros |
| `/gastronomia` | GET | Locales por categoría |
| `/arbol` | GET·POST | Árbol de decisiones |
| `/admin` | GET | Panel de métricas 🔑 |

🔒 requiere sesión · 🔑 requiere clave de administrador

---

## 📊 Diagramas UML

Los cinco diagramas están en `docs/uml/` como archivos PlantUML:

| Archivo | Contenido |
|---|---|
| `01_clases_dominio.puml` | Jerarquía `LugarBase` y sus especializaciones |
| `02_clases_persistencia.puml` | Entidades ORM y sus relaciones |
| `03_casos_de_uso.puml` | Interacciones de visitante, turista y administrador |
| `04_secuencia_recomendacion.puml` | Flujo completo de una consulta |
| `05_actividad_forward_chaining.puml` | Lógica del ciclo de inferencia |

**Para renderizarlos:** pega el contenido en [plantuml.com/plantuml](https://www.plantuml.com/plantuml/uml/) o instala la extensión *PlantUML* en VS Code (`Alt+D` para previsualizar).

---

## 📈 Métricas del proyecto

| Indicador | Valor |
|---|---:|
| Módulos Python | 5 |
| Clases definidas | 10 |
| Líneas de código Python | 1 146 |
| Plantillas HTML | 13 |
| Reglas del sistema experto | 36 |
| Rutas HTTP | 13 |
| Tablas en la base | 5 |
| Lugares catalogados | 117 |
| Provincias cubiertas | 13 |
| Fotografías | 126 |

---

## 🛠️ Tecnologías

`Python 3.11` · `Flask 3.0` · `Flask-SQLAlchemy 3.1` · `SQLite 3` · `Jinja2` · `Tailwind CSS` · `Leaflet` · `Werkzeug` · `pandas` · `openpyxl`

---

## 🔮 Trabajo futuro

- [ ] Batería de pruebas unitarias con `pytest` sobre el motor de inferencia
- [ ] Rol de administrador integrado en la tabla `usuario`
- [ ] Coordenadas GPS para los 103 lugares del catálogo regional
- [ ] Ordenamiento geográfico de rutas por proximidad real
- [ ] Interfaz multilingüe (inglés y quechua)
- [ ] Despliegue con PostgreSQL

---

## 👥 Autores

| Nombre | Código |
|---|---|
| Nieto Paco, Juan Diego | 251126 |
| Chuquimia Arroyo, Benjamín | — |
| Hermosilla Coila, Abraham | — |

**Docente:** Mg. Aldo Hernán Zanabria Gálvez
**Curso:** Programación Orientada a Objetos II — Semestre III
**Escuela Profesional de Ingeniería de Sistemas — UNA Puno**

---

## 📄 Licencia

Distribuido bajo licencia MIT. Ver [`LICENSE`](LICENSE) para más información.
