"""
=================================================
  Discord Stock Bot — bot.py
  Monitorea earnings, noticias, precios e insiders
=================================================
"""

import discord
from discord.ext import commands, tasks
import yfinance as yf
import feedparser
import aiohttp
import asyncio
from datetime import datetime, date
import pytz
import os
from dotenv import load_dotenv

load_dotenv()

# ── Configuración ────────────────────────────────────────
DISCORD_TOKEN   = os.getenv("DISCORD_TOKEN")
CANAL_NOTICIAS  = int(os.getenv("CANAL_NOTICIAS", 0))
CANAL_EARNINGS  = int(os.getenv("CANAL_EARNINGS", 0))
CANAL_ALERTAS   = int(os.getenv("CANAL_ALERTAS", 0))
CANAL_INSIDERS  = int(os.getenv("CANAL_INSIDERS", 0))

# Acciones que quieres monitorear
WATCHLIST = ["HIMS", "CRCL", "MSTR"]

# Alertas de precio: % de cambio que dispara notificación
ALERTA_PORCENTAJE = 5.0

# Zona horaria (mercado NY)
NY = pytz.timezone("America/New_York")

# ── Bot setup ────────────────────────────────────────────
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="/", intents=intents)

# Cache para no repetir noticias ni alertas
noticias_enviadas = set()
precios_anteriores = {}


# ══════════════════════════════════════════════════════════
#  EVENTOS
# ══════════════════════════════════════════════════════════

@bot.event
async def on_ready():
    print(f"✅ Bot conectado como {bot.user}")
    await bot.tree.sync()         # Sincroniza comandos slash
    check_earnings.start()
    check_noticias.start()
    check_precios.start()
    check_insiders.start()


# ══════════════════════════════════════════════════════════
#  TAREAS AUTOMÁTICAS
# ══════════════════════════════════════════════════════════

@tasks.loop(hours=24)
async def check_earnings():
    """Revisa earnings del día y los próximos 7 días (corre a las 8:30 AM NY)"""
    canal = bot.get_channel(CANAL_EARNINGS)
    if not canal:
        return

    hoy = date.today()
    resultados = []

    for ticker in WATCHLIST:
        try:
            stock = yf.Ticker(ticker)
            cal = stock.calendar
            if cal is not None and "Earnings Date" in cal:
                earn_date = cal["Earnings Date"]
                # yfinance devuelve lista o Timestamp
                if hasattr(earn_date, '__iter__') and not isinstance(earn_date, str):
                    earn_date = list(earn_date)[0]
                earn_date = earn_date.date() if hasattr(earn_date, 'date') else earn_date
                delta = (earn_date - hoy).days
                if 0 <= delta <= 7:
                    info = stock.info
                    resultados.append({
                        "ticker": ticker,
                        "nombre": info.get("shortName", ticker),
                        "fecha": earn_date,
                        "eps_estimado": info.get("forwardEps", "N/A"),
                        "delta": delta,
                    })
        except Exception as e:
            print(f"[earnings] Error con {ticker}: {e}")

    if not resultados:
        return

    embed = discord.Embed(
        title="📊 Earnings próximos 7 días",
        description="Resultados trimestrales de tu watchlist",
        color=0x5865F2,
        timestamp=datetime.now(NY),
    )

    for r in sorted(resultados, key=lambda x: x["delta"]):
        label = "🔴 HOY" if r["delta"] == 0 else f"en {r['delta']} días"
        embed.add_field(
            name=f"{r['ticker']} — {r['nombre']}",
            value=(
                f"📅 **Fecha:** {r['fecha'].strftime('%d %b %Y')} ({label})\n"
                f"💰 **EPS estimado:** {r['eps_estimado']}"
            ),
            inline=False,
        )

    embed.set_footer(text="Fuente: Yahoo Finance")
    await canal.send(embed=embed)


@check_earnings.before_loop
async def before_earnings():
    """Espera hasta las 8:30 AM New York para correr"""
    await bot.wait_until_ready()
    now = datetime.now(NY)
    target = now.replace(hour=8, minute=30, second=0, microsecond=0)
    if now >= target:
        target = target.replace(day=target.day + 1)
    await asyncio.sleep((target - now).total_seconds())


# ─────────────────────────────────────────────────────────

@tasks.loop(minutes=30)
async def check_noticias():
    """Revisa Google News RSS por cada ticker y publica novedades"""
    canal = bot.get_channel(CANAL_NOTICIAS)
    if not canal:
        return

    for ticker in WATCHLIST:
        url = f"https://news.google.com/rss/search?q={ticker}+stock&hl=en-US&gl=US&ceid=US:en"
        feed = feedparser.parse(url)

        for entry in feed.entries[:3]:  # Últimas 3 noticias por ticker
            if entry.link in noticias_enviadas:
                continue
            noticias_enviadas.add(entry.link)

            # Evitar que el set crezca infinito
            if len(noticias_enviadas) > 500:
                noticias_enviadas.clear()

            pub = entry.get("published", "")
            embed = discord.Embed(
                title=entry.title[:200],
                url=entry.link,
                color=0x00B4D8,
                timestamp=datetime.now(NY),
            )
            embed.add_field(name="Ticker", value=f"`{ticker}`", inline=True)
            embed.add_field(name="Publicado", value=pub[:30] if pub else "—", inline=True)
            embed.set_footer(text="Google News")
            await canal.send(embed=embed)
            await asyncio.sleep(1)  # Rate limit básico


# ─────────────────────────────────────────────────────────

@tasks.loop(minutes=5)
async def check_precios():
    """Alerta si un ticker sube/baja más de ALERTA_PORCENTAJE% en el día"""
    canal = bot.get_channel(CANAL_ALERTAS)
    if not canal:
        return

    # Solo durante horas de mercado (9:30–16:00 NY, lunes–viernes)
    now = datetime.now(NY)
    if now.weekday() >= 5:
        return
    if not (9 * 60 + 30 <= now.hour * 60 + now.minute <= 16 * 60):
        return

    for ticker in WATCHLIST:
        try:
            stock = yf.Ticker(ticker)
            hist = stock.history(period="1d", interval="5m")
            if hist.empty:
                continue

            precio_actual = hist["Close"].iloc[-1]
            precio_open = hist["Open"].iloc[0]
            cambio_pct = ((precio_actual - precio_open) / precio_open) * 100

            # Alerta solo si supera el umbral y no fue alertado recientemente
            key = f"{ticker}_{round(cambio_pct)}"
            if abs(cambio_pct) >= ALERTA_PORCENTAJE and key not in precios_anteriores:
                precios_anteriores[key] = True
                emoji = "🚀" if cambio_pct > 0 else "🔻"
                color = 0x2ECC71 if cambio_pct > 0 else 0xE74C3C

                embed = discord.Embed(
                    title=f"{emoji} Alerta de precio: {ticker}",
                    color=color,
                    timestamp=datetime.now(NY),
                )
                embed.add_field(name="Precio actual", value=f"**${precio_actual:.2f}**", inline=True)
                embed.add_field(name="Cambio del día", value=f"**{cambio_pct:+.2f}%**", inline=True)
                embed.add_field(name="Apertura", value=f"${precio_open:.2f}", inline=True)
                embed.set_footer(text="Yahoo Finance • actualizado cada 5 min")
                await canal.send(embed=embed)

        except Exception as e:
            print(f"[precios] Error con {ticker}: {e}")


# ─────────────────────────────────────────────────────────

@tasks.loop(hours=6)
async def check_insiders():
    """Revisa compras/ventas de insiders vía SEC Edgar RSS"""
    canal = bot.get_channel(CANAL_INSIDERS)
    if not canal:
        return

    # SEC EDGAR RSS para Form 4 (transacciones de insiders)
    url = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=4&dateb=&owner=include&count=20&search_text=&output=atom"
    
    try:
        feed = feedparser.parse(url)
        for entry in feed.entries[:5]:
            if entry.id in noticias_enviadas:
                continue
            noticias_enviadas.add(entry.id)

            embed = discord.Embed(
                title="📑 " + entry.title[:200],
                url=entry.link,
                color=0xF39C12,
                timestamp=datetime.now(NY),
            )
            embed.set_footer(text="SEC EDGAR • Form 4")
            await canal.send(embed=embed)
            await asyncio.sleep(1)
    except Exception as e:
        print(f"[insiders] Error: {e}")


# ══════════════════════════════════════════════════════════
#  COMANDOS SLASH
# ══════════════════════════════════════════════════════════

@bot.tree.command(name="precio", description="Ver precio actual de una acción")
async def precio(interaction: discord.Interaction, ticker: str):
    ticker = ticker.upper()
    await interaction.response.defer()
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        hist = stock.history(period="1d")

        precio = info.get("currentPrice") or info.get("regularMarketPrice", 0)
        cambio_pct = info.get("regularMarketChangePercent", 0)
        nombre = info.get("shortName", ticker)
        mkt_cap = info.get("marketCap", 0)
        volumen = info.get("regularMarketVolume", 0)
        pe = info.get("trailingPE", "N/A")
        semana52_hi = info.get("fiftyTwoWeekHigh", "N/A")
        semana52_lo = info.get("fiftyTwoWeekLow", "N/A")

        color = 0x2ECC71 if cambio_pct >= 0 else 0xE74C3C
        emoji = "🟢" if cambio_pct >= 0 else "🔴"

        embed = discord.Embed(
            title=f"{emoji} {nombre} ({ticker})",
            color=color,
            timestamp=datetime.now(NY),
        )
        embed.add_field(name="💵 Precio", value=f"**${precio:.2f}**", inline=True)
        embed.add_field(name="📈 Cambio hoy", value=f"**{cambio_pct:+.2f}%**", inline=True)
        embed.add_field(name="📊 P/E Ratio", value=str(pe), inline=True)
        embed.add_field(name="💼 Market Cap", value=f"${mkt_cap/1e9:.1f}B" if mkt_cap else "N/A", inline=True)
        embed.add_field(name="📦 Volumen", value=f"{volumen:,}" if volumen else "N/A", inline=True)
        embed.add_field(name="52W 🔼/🔽", value=f"${semana52_hi} / ${semana52_lo}", inline=True)
        embed.set_footer(text="Fuente: Yahoo Finance")

        await interaction.followup.send(embed=embed)
    except Exception as e:
        await interaction.followup.send(f"❌ Error buscando `{ticker}`: {e}")


@bot.tree.command(name="watchlist", description="Ver todas las acciones monitoreadas")
async def ver_watchlist(interaction: discord.Interaction):
    embed = discord.Embed(
        title="👁️ Watchlist actual",
        description=" ".join([f"`{t}`" for t in WATCHLIST]),
        color=0x9B59B6,
    )
    embed.set_footer(text=f"{len(WATCHLIST)} acciones monitoreadas")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="resumen", description="Resumen de mercado de tu watchlist")
async def resumen(interaction: discord.Interaction):
    await interaction.response.defer()
    embed = discord.Embed(
        title="📋 Resumen de mercado",
        color=0x3498DB,
        timestamp=datetime.now(NY),
    )
    for ticker in WATCHLIST:
        try:
            info = yf.Ticker(ticker).info
            precio = info.get("currentPrice") or info.get("regularMarketPrice", 0)
            cambio = info.get("regularMarketChangePercent", 0)
            emoji = "🟢" if cambio >= 0 else "🔴"
            embed.add_field(
                name=f"{emoji} {ticker}",
                value=f"${precio:.2f} ({cambio:+.2f}%)",
                inline=True,
            )
        except:
            embed.add_field(name=ticker, value="N/A", inline=True)
    await interaction.followup.send(embed=embed)


# ══════════════════════════════════════════════════════════
#  ARRANQUE
# ══════════════════════════════════════════════════════════

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
