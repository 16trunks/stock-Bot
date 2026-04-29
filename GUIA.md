# 🤖 Guía de instalación — Discord Stock Bot

## ¿Qué necesitas?
- Python 3.10 o superior → https://python.org/downloads
- Una cuenta de Discord

---

## Paso 1 — Crear el bot en Discord

1. Ve a **https://discord.com/developers/applications**
2. Clic en **"New Application"** → ponle nombre (ej: *StockBot*)
3. En el menú izquierdo, ve a **Bot**
4. Clic en **"Reset Token"** → copia ese token (lo necesitas en el `.env`)
5. Activa los siguientes **Privileged Gateway Intents**:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
6. En el menú izquierdo, ve a **OAuth2 → URL Generator**:
   - Scopes: `bot` + `applications.commands`
   - Bot Permissions: `Send Messages`, `Embed Links`, `Read Message History`
7. Copia la URL generada y ábrela en el navegador → agrega el bot a tu servidor

---

## Paso 2 — Obtener los IDs de canales

1. En Discord, ve a **Configuración → Avanzado → Activa Modo Desarrollador**
2. Clic derecho en cada canal → **Copiar ID**
3. Necesitas 4 canales (o usa el mismo para todo si prefieres):
   - `#📰-noticias`
   - `#📊-earnings`
   - `#🔔-alertas-precio`
   - `#📑-insiders`

---

## Paso 3 — Instalar y configurar

```bash
# 1. Crea una carpeta para el bot
mkdir stock_bot && cd stock_bot

# 2. Copia los 3 archivos: bot.py, requirements.txt, .env

# 3. Crea un entorno virtual (recomendado)
python -m venv venv

# En Windows:
venv\Scripts\activate

# En Mac/Linux:
source venv/bin/activate

# 4. Instala las dependencias
pip install -r requirements.txt
```

---

## Paso 4 — Configurar el .env

Abre el archivo `.env` y rellena tus datos:

```
DISCORD_TOKEN=tu_token_del_bot_aqui
CANAL_NOTICIAS=123456789012345678
CANAL_EARNINGS=123456789012345679
CANAL_ALERTAS=123456789012345680
CANAL_INSIDERS=123456789012345681
```

---

## Paso 5 — Editar tu watchlist

Abre `bot.py` y edita esta línea con las acciones que quieres monitorear:

```python
WATCHLIST = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA"]
```

También puedes ajustar el umbral de alertas de precio:

```python
ALERTA_PORCENTAJE = 3.0  # Alerta si sube/baja más de 3% en el día
```

---

## Paso 6 — Correr el bot

```bash
python bot.py
```

Deberías ver en la consola:
```
✅ Bot conectado como StockBot#1234
```

---

## Comandos slash disponibles

Una vez corriendo, escribe en cualquier canal de Discord:

| Comando | Descripción |
|---|---|
| `/precio AAPL` | Precio actual + métricas de una acción |
| `/watchlist` | Ver todas las acciones monitoreadas |
| `/resumen` | Resumen rápido de toda tu watchlist |

---

## ¿Qué hace el bot automáticamente?

| Tarea | Frecuencia | Canal |
|---|---|---|
| Earnings próximos 7 días | Diario a las 8:30 AM NY | `#earnings` |
| Noticias de Google News | Cada 30 minutos | `#noticias` |
| Alertas de precio (±3%) | Cada 5 min (market hours) | `#alertas-precio` |
| Compras de insiders (SEC) | Cada 6 horas | `#insiders` |

---

## Correrlo 24/7 (opcional)

Para que el bot funcione aunque apagues tu PC:

**Opción A — Railway.app (gratis)**
1. Sube tu código a GitHub (sin el `.env`)
2. Crea cuenta en https://railway.app
3. Conecta el repo y agrega las variables de entorno en el panel

**Opción B — VPS barato**
- DigitalOcean, Hetzner o Linode (~$4–6 USD/mes)
- Corre el bot con `screen` o `systemd`

---

## ⚠️ Notas importantes

- El archivo `.env` **nunca** debe subirse a GitHub — agrega `.env` a tu `.gitignore`
- Yahoo Finance puede tener límites de requests; si ves errores, aumenta los intervalos
- Las noticias de Google News están en inglés por defecto

---

*¿Dudas? Pregúntale a Claude con el código en mano 🤖*
