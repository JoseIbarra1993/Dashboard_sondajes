# ⛏️ Dashboard de avance de sondajes

Control diario y mensual del avance de perforación (mapeo geológico) con **SQLite + Python (Streamlit)**.

## ¿Qué trae?

| Archivo | Para qué sirve |
|---|---|
| `app.py` | El dashboard (Streamlit) |
| `schema.sql` | Tablas `sondajes` y `meta_diaria` + vistas SQL diaria, semanal y mensual |
| `datos_ejemplo.sql` | 7 sondajes de prueba (se cargan con un botón en la app) |
| `requirements.txt` | Librerías que necesita Python |
| `.streamlit/config.toml` | Colores del tema |

**Pestañas de la app**
1. **📊 Control diario**: KPIs, tabla de registro (m) con la tabla **Meta diaria** al lado, tabla de % por día con semáforo y gráficos.
2. **📅 Control mensual**: se calcula sola con SQL (`GROUP BY` mes, proyecto, sondaje). Usa la fecha real de cada día, así una semana que cruza de mes se reparte bien.
3. **➕ Ingresar / editar**: formulario para un sondaje nuevo y tabla editable para corregir o borrar.
4. **🎯 Meta diaria**: 35 / 70 / 70 / 70 / 70 / 70 / 35 m (420 m semana). Se puede cambiar.
5. **💾 Exportar y respaldo**: Excel con todas las tablas y respaldo/restauración de la base `.db`.

**Cómo se calculan los %**
- % del día = avance real ÷ meta de ese día (ej.: 60 m el día 2 → 86 %).
- % semana = total de los 7 días ÷ 420 m.
- Los días que todavía no llegan (fecha futura y sin avance) no cuentan contra la meta; aparecen como `·`.
- Semáforo: ✅ ≥ 100 % · ⚠️ 80–99 % · 🔴 < 80 %.
- *Inicio pozo* = fecha del Día 1. *Fin pozo* vacío = pozo en curso.

---

## 1. Probarlo en tu computador (5 minutos)

```bash
# en la carpeta del proyecto
python -m pip install -r requirements.txt
streamlit run app.py
```
Se abre en el navegador en `http://localhost:8501`. Si la base está vacía, pulsa **"Cargar datos de ejemplo"** en la barra lateral.

> Para ver o consultar la base con SQL: abre `sondajes.db` con **DB Browser for SQLite** o en sqliteonline.com
> y prueba `SELECT * FROM v_avance_mensual;`

## 2. Publicarlo online gratis (Streamlit Community Cloud)

1. Crea una cuenta en **github.com** (si no tienes).
2. Crea un repositorio nuevo (ej. `dashboard-sondajes`), puede ser **privado**.
3. Sube los archivos: botón **Add file → Upload files** y arrastra `app.py`, `schema.sql`, `datos_ejemplo.sql`,
   `requirements.txt`, `README.md` y la carpeta `.streamlit` (con `config.toml`). Pulsa **Commit changes**.
   *No subas `sondajes.db` si tiene datos reales y el repo es público.*
4. Entra a **share.streamlit.io**, inicia sesión con GitHub y pulsa **Create app → Deploy a public app from GitHub**.
5. Elige tu repositorio, rama `main` y archivo `app.py`. Pulsa **Deploy**.
6. En 1–2 minutos tendrás un link tipo `https://tu-app.streamlit.app` que funciona en el PC y el celular.
   En **Settings → Sharing** puedes dejarla visible sólo para los correos que tú elijas.

## ⚠️ Importante: dónde quedan guardados los datos

En Streamlit Cloud el archivo `sondajes.db` **se borra cuando la app se reinicia** (al actualizar el código o
tras varios días sin uso). Solución simple que ya trae la app:

- Al terminar la jornada: pestaña **💾 Exportar y respaldo → Descargar respaldo (.db)**.
- Si un día ves la app vacía: **Restaurar desde un respaldo** y subes el último `.db`.

Si más adelante quieres que se guarde sola, el siguiente paso es cambiar SQLite local por una base SQLite en la nube
(**Turso**, gratis) o **Supabase** (PostgreSQL). Las consultas SQL son prácticamente las mismas; sólo cambia la conexión en `conectar()`.
