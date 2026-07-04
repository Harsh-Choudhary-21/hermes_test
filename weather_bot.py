import logging
import requests
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from portfolio_manager import PortfolioManager
from hermes_weather_agent import HermesWeatherAgent

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Telegram Bot Token
TOKEN = "8999913737:AAEiz-z_xQzfzIAtLB8Tt3kA9BGF20ux5B8"

# Apify dataset URL (contains forecast data for San Francisco)
APIFY_DATASET_URL = "https://api.apify.com/v2/datasets/4yh0SD3qsERaJ9ZFf/items?token=apify_api_kjkzgcxtPphk2qpRyoXhgBnuIbroGq3m11Ow"

# Coordinates database for live weather lookup via Open-Meteo API
COORDINATES = {
    "new york": {"name": "New York, US", "lat": 40.7128, "lon": -74.0060, "question": "Will temperature exceed 85°F in New York today?"},
    "london": {"name": "London, UK", "lat": 51.5074, "lon": -0.1278, "question": "Will there be precipitation in London tomorrow?"},
    "tokyo": {"name": "Tokyo, JP", "lat": 35.6762, "lon": 139.6503, "question": "Will temperature exceed 90°F in Tokyo today?"},
    "sydney": {"name": "Sydney, AU", "lat": -33.8688, "lon": 151.2093, "question": "Will temperature be below 45°F in Sydney today?"},
    "paris": {"name": "Paris, FR", "lat": 48.8566, "lon": 2.3522, "question": "Will there be precipitation in Paris tomorrow?"},
    "san francisco": {"name": "San Francisco, CA", "lat": 37.7749, "lon": -122.4194, "question": "Will temperature exceed 20°C in San Francisco today?"}
}

# Shared portfolio state
portfolio = PortfolioManager("portfolio.json")

def fetch_weather_data(city=None):
    """
    Fetch live weather data.
    If city is San Francisco or empty, fetch from Apify dataset.
    Otherwise, fetch from Open-Meteo API for real results.
    """
    if not city:
        city = "san francisco"
        
    city_lower = city.lower().strip()
    
    # Check if city is San Francisco -> fetch from Apify
    if "san francisco" in city_lower or "sfo" in city_lower:
        try:
            logger.info("Fetching SF weather from Apify Dataset")
            response = requests.get(APIFY_DATASET_URL, timeout=10)
            response.raise_for_status()
            data = response.json()
            # return first entry
            if data:
                entry = data[0]
                return {
                    "location": "San Francisco, CA",
                    "date": entry.get("date"),
                    "highTemp": entry.get("highTemp"),
                    "lowTemp": entry.get("lowTemp"),
                    "conditions": entry.get("conditions", "Clear"),
                    "precipChance": entry.get("precipChance", 0),
                    "humidity": entry.get("humidity", 60),
                    "windSpeed": entry.get("windSpeed", 10),
                    "source": "apify"
                }
            return None
        except Exception as e:
            logger.error(f"Failed to fetch SF data from Apify: {e}")
            # Fall back to Open-Meteo
            city_lower = "san francisco"
            
    # Search COORDINATES dictionary for other cities -> Open-Meteo API
    matched_city = None
    for key, val in COORDINATES.items():
        if key in city_lower:
            matched_city = val
            break
            
    if not matched_city:
        # If city unknown, default to NYC
        matched_city = COORDINATES["new york"]
        matched_city["name"] = f"{city} (approx NYC coordinates)"
        
    try:
        logger.info(f"Fetching {matched_city['name']} weather from Open-Meteo API")
        lat, lon = matched_city["lat"], matched_city["lon"]
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,relative_humidity_2m_max,wind_speed_10m_max&timezone=auto"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        daily = data.get("daily", {})
        
        if daily and "time" in daily:
            high_temp_c = daily["temperature_2m_max"][0]
            precip_chance = daily["precipitation_probability_max"][0]
            
            # Simple condition text logic
            if precip_chance < 20:
                conditions = "Clear skies and sunny."
            elif precip_chance > 60:
                conditions = "Heavy showers or rain."
            else:
                conditions = "Partly cloudy with mild conditions."
                
            return {
                "location": matched_city["name"],
                "date": daily["time"][0],
                "highTemp": high_temp_c,
                "lowTemp": daily["temperature_2m_min"][0],
                "conditions": conditions,
                "precipChance": precip_chance,
                "humidity": daily.get("relative_humidity_2m_max", [65])[0],
                "windSpeed": daily.get("wind_speed_10m_max", [12])[0],
                "source": "open-meteo"
            }
    except Exception as e:
        logger.error(f"Failed to fetch weather data from Open-Meteo: {e}")
        
    return None

# Hermes-powered agent for AI-driven forecast-based trading suggestions
agent = HermesWeatherAgent(confidence_threshold=0.60)





async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Welcome to the Hermes AI Weather Bot!\n\n"
        "Powered by the Hermes Agent Framework (Nous Research) — I analyze live weather data "
        "and make AI-driven YES/NO recommendations for Polymarket weather markets.\n\n"
        "Commands:\n"
        "/forecast <city> - Get live forecast + Hermes AI trade suggestion\n"
        "/status - View dashboard portfolio equity, cash, and P/L\n"
        "/positions - View active trading positions\n"
        "/history - View recent transaction history\n"
        "/trade <city> <YES/NO> <amount> - Execute a paper trade\n"
        "/tick - Advance simulation by 1 day (resolves trades)\n"
        "/auto - Toggle automated Hermes AI trading agent"
    )

async def forecast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args
    city = " ".join(args) if args else "San Francisco"
    entry = fetch_weather_data(city)
    if entry:
        msg = make_recommendation(entry, city)
    else:
        msg = f"❌ No weather data found for '{city}'."
    await update.message.reply_text(msg)

def make_recommendation(entry, city):
    """Generate a Hermes AI-powered weather forecast + trade recommendation message."""
    if not entry:
        return f"Sorry, could not fetch weather data for {city}."

    high_temp_c = entry.get("highTemp")
    low_temp_c = entry.get("lowTemp")
    precip_chance = entry.get("precipChance", 0)
    conditions = entry.get("conditions", "")
    high_temp_f = round(high_temp_c * 9/5 + 32) if high_temp_c is not None else None
    low_temp_f = round(low_temp_c * 9/5 + 32) if low_temp_c is not None else None

    # Look up city config for Polymarket question
    city_lower = city.lower().strip()
    city_cfg = None
    for key, val in COORDINATES.items():
        if key in city_lower:
            city_cfg = val
            break
    if not city_cfg:
        city_cfg = COORDINATES.get("san francisco", {})

    question = city_cfg.get("question", "Will temperature exceed 20°C today?")
    location = {"name": entry.get("location", city), "lat": city_cfg.get("lat", 0), "lon": city_cfg.get("lon", 0)}

    # Ask the Hermes AI agent for a recommendation
    result = agent.analyze_weather_market(
        location=location,
        weather_data=entry,
        market_question=question,
        event_type="temperature_exceeds",
        threshold=68.0,
        comparison="above",
    )

    rec = result.get("recommendation", "NO BET")
    confidence = result.get("confidence", 0)
    reasoning = result.get("reasoning", "")
    our_prob = result.get("our_probability", 0)
    ev = result.get("expected_value", 0)

    rec_emoji = {"YES": "✅", "NO": "❌", "NO BET": "⚠️"}.get(rec, "🤔")

    return (
        f"🌤️ Hermes AI Forecast for {entry.get('location', city)} ({entry.get('date')}):\n"
        f"High: {high_temp_c}°C ({high_temp_f}°F), Low: {low_temp_c}°C ({low_temp_f}°F)\n"
        f"Conditions: {conditions}\n"
        f"Precip Chance: {precip_chance}%\n\n"
        f"📈 Market: {question}\n"
        f"{rec_emoji} Hermes Recommendation: {rec}\n"
        f"Probability: {our_prob:.0%} | Confidence: {confidence:.0%} | EV: {ev:+.3f}\n"
        f"💬 Reasoning: {reasoning}"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    portfolio.load_portfolio()
    # We can mock a simple price map to evaluate current equity
    equity = portfolio.get_equity({})
    
    # Calculate stats
    resolved = [h for h in portfolio.state["history"] if h["action"] == "RESOLVE"]
    total_pnl = sum(h["pnl"] for h in resolved)
    win_count = sum(1 for h in resolved if h["pnl"] > 0)
    win_rate = (win_count / len(resolved) * 100) if resolved else 0.0

    msg = (f"📊 Portfolio Status:\n"
           f"• Equity: ${equity:,.2f}\n"
           f"• Available Cash: ${portfolio.state['cash']:,.2f}\n"
           f"• Open Exposure: ${sum(p['invested'] for p in portfolio.state['positions']):,.2f}\n"
           f"• Total PnL: ${total_pnl:+,.2f} ({total_pnl/10000*100:+.1f}% ROI)\n"
           f"• Win Rate: {win_rate:.1f}% ({win_count}/{len(resolved)} resolved)")
    await update.message.reply_text(msg)

async def positions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    portfolio.load_portfolio()
    pos_list = portfolio.state["positions"]
    
    if not pos_list:
        await update.message.reply_text("💼 No active trading positions.")
        return
        
    msg = "💼 Active Positions:\n\n"
    for pos in pos_list:
        hedge_str = " (Hedged 🛡️)" if pos.get("hedged") else ""
        msg += (f"• {pos['city']} - {pos['outcome']}{hedge_str}\n"
                f"  Invested: ${pos['invested']:.2f} | Purchased at: ${pos['purchase_price']:.2f}\n"
                f"  Contracts: {pos['quantity']:.1f} | ID: {pos['id']}\n\n")
    await update.message.reply_text(msg)

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    portfolio.load_portfolio()
    tx_list = portfolio.state["history"][-5:] # Show last 5
    
    if not tx_list:
        await update.message.reply_text("📜 No transaction history yet.")
        return
        
    msg = "📜 Last 5 Transactions:\n\n"
    for tx in tx_list:
        pnl_str = f" | PnL: ${tx['pnl']:+.2f}" if tx["pnl"] != 0 or tx["action"] == "RESOLVE" else ""
        msg += (f"• {tx['action']} - {tx['city']}\n"
                f"  Amount: ${tx['amount']:.2f} | Price: ${tx['price']:.2f}{pnl_str}\n"
                f"  Details: {tx.get('details', '')}\n\n")
    await update.message.reply_text(msg)

async def trade(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args
    if len(args) < 3:
        await update.message.reply_text("❌ Usage: /trade <city_name> <YES/NO> <amount_usd>")
        return
        
    # parse arguments
    amount_str = args[-1]
    outcome = args[-2].upper()
    city = " ".join(args[:-2]).lower()
    
    if outcome not in ["YES", "NO"]:
        await update.message.reply_text("❌ Outcome must be YES or NO.")
        return
        
    try:
        amount = float(amount_str)
        if amount < 5:
            await update.message.reply_text("❌ Minimum trade amount is $5.")
            return
    except ValueError:
        await update.message.reply_text("❌ Invalid trade amount.")
        return
        
    # Get coordinates/market for city
    matched_city = None
    for key, val in COORDINATES.items():
        if key in city:
            matched_city = val
            break
            
    if not matched_city:
        await update.message.reply_text(f"❌ City '{city}' is not supported for Polymarket trading.")
        return
        
    # Fetch live weather and set contract price
    weather = fetch_weather_data(matched_city["name"])
    if not weather:
        await update.message.reply_text("❌ Failed to fetch live weather to determine market price.")
        return
        
    # Calculate price based on precipitation probability or temp
    precip = weather["precipChance"]
    price_yes = max(0.08, min(0.92, precip / 100.0))
    
    # Adjust price based on temperature if temperature market
    if "temperature" in matched_city["question"].lower():
        high = weather["highTemp"]
        price_yes = max(0.08, min(0.92, 0.5 + (high - 20) * 0.05))
        
    price = price_yes if outcome == "YES" else (1.0 - price_yes)
    
    # Place order
    agent_prob = price_yes # Simplify model prob for Telegram execution
    result = portfolio.buy_position(
        city=weather["location"],
        question=matched_city["question"],
        outcome=outcome,
        price=price,
        amount_usd=amount,
        agent_prob=agent_prob
    )
    
    if "error" in result:
        await update.message.reply_text(f"❌ Trade failed: {result['error']}")
    else:
        pos = result["position"]
        await update.message.reply_text(
            f"✅ Paper Trade Placed!\n"
            f"• Market: {matched_city['question']}\n"
            f"• Action: Bought {pos['quantity']:.2f} contracts of {outcome} at ${price:.2f} each\n"
            f"• Total Cost: ${amount:.2f}\n"
            f"• Remaining Cash: ${portfolio.state['cash']:.2f}"
        )

async def tick(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # We resolve markets based on live conditions
    portfolio.load_portfolio()
    actual_weather = {}
    
    for key, city_cfg in COORDINATES.items():
        weather = fetch_weather_data(city_cfg["name"])
        if weather:
            actual_weather[weather["location"]] = {
                "temp": weather["highTemp"],
                "rain_chance": weather["precipChance"]
            }
            
    res = portfolio.resolve_markets(actual_weather)
    
    msg = (f"⏭ Sim Day Resolving Tick:\n"
           f"• Resolved {res['resolved']} positions.\n"
           f"• Realized Net PnL: ${res['pnl']:+.2f}\n"
           f"• Total Portfolio Cash: ${portfolio.state['cash']:.2f}")
    await update.message.reply_text(msg)

async def auto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Trigger auto-trading setting toggle via request to flask server or direct edit
    # For simplicity, edit a settings variable. But in app.py we have a state.
    # To keep app.py and bot in sync, the bot can send a POST request to the local Flask server!
    try:
        resp = requests.post("http://127.0.0.1:5000/api/toggle_auto", timeout=5)
        if resp.ok:
            data = resp.json()
            status_str = "ENABLED 🤖" if data["auto_trade"] else "DISABLED 👤"
            await update.message.reply_text(f"🤖 Automated Trading Agent is now: {status_str}")
        else:
            await update.message.reply_text("❌ Failed to communicate with Flask dashboard.")
    except Exception as e:
        await update.message.reply_text("❌ Flask dashboard server is offline. Toggle auto-trading directly on the UI.")

def run_telegram_bot_async():
    """Run the Telegram bot application."""
    logger.info("Initializing Telegram bot application...")
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("forecast", forecast))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("positions", positions))
    application.add_handler(CommandHandler("history", history))
    application.add_handler(CommandHandler("trade", trade))
    application.add_handler(CommandHandler("tick", tick))
    application.add_handler(CommandHandler("auto", auto))
    
    logger.info("Starting Telegram polling...")
    application.run_polling(close_loop=False)

if __name__ == '__main__':
    run_telegram_bot_async()
