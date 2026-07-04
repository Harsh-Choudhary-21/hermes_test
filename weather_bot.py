import logging
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Telegram Bot Token
TOKEN = "8999913737:AAEiz-z_xQzfzIAtLB8Tt3kA9BGF20ux5B8"

# Apify dataset URL (contains forecast data for various cities)
APIFY_DATASET_URL = "https://api.apify.com/v2/datasets/4yh0SD3qsERaJ9ZFf/items?token=apify_api_kjkzgcxtPphk2qpRyoXhgBnuIbroGq3m11Ow"

def fetch_weather_data(city=None):
    try:
        response = requests.get(APIFY_DATASET_URL, timeout=10)
        response.raise_for_status()
        data = response.json()
        if city:
            # case-insensitive match on location field
            city_lower = city.lower()
            for entry in data:
                if city_lower in entry.get("location", "").lower():
                    return entry
            # if not found, return None
            return None
        else:
            # default to first entry (San Francisco)
            return data[0] if data else None
    except Exception as e:
        logger.error(f"Failed to fetch weather data: {e}")
        return None

def make_recommendation(entry, city):
    if not entry:
        return f"Sorry, could not fetch weather data for {city}."
    high_temp_c = entry.get("highTemp")
    precip_chance = entry.get("precipChance")
    conditions = entry.get("conditions", "")
    # Simple rule: recommend YES if high temp > 20°C and low precipitation chance
    if high_temp_c is not None and high_temp_c > 20 and precip_chance < 20:
        rec = "YES"
        confidence = min(90, 50 + (high_temp_c - 20) * 5)
    else:
        rec = "NO"
        confidence = min(90, 50 + (20 - high_temp_c) * 5) if high_temp_c is not None else 50
    # Convert to Fahrenheit for user familiarity maybe
    high_temp_f = round(high_temp_c * 9/5 + 32) if high_temp_c is not None else None
    low_temp_c = entry.get("lowTemp")
    low_temp_f = round(low_temp_c * 9/5 + 32) if low_temp_c is not None else None
    return (f"🌤️ Weather Prediction for {entry.get('location', city)} ({entry.get('date')}):\n"
            f"High: {high_temp_c}°C ({high_temp_f}°F), Low: {low_temp_c}°C ({low_temp_f}°F)\n"
            f"Conditions: {conditions}\n"
            f"Precip Chance: {precip_chance}%\n"
            f"📈 Recommendation: Will temperature exceed 20°C today? {rec}\n"
            f"Confidence: {confidence}%\n"
            f"Reasoning: Based on forecast temperature and precipitation chance.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "👋 Welcome to Polyweather212 Bot!\n"
        "I provide weather-based Polymarket style predictions.\n"
        "Usage:\n"
        "/forecast - get forecast for default location (San Francisco)\n"
        "/forecast <city> - get forecast for a specified city (if data available)"
    )

async def forecast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Get arguments
    args = context.args
    city = " ".join(args) if args else None
    entry = fetch_weather_data(city)
    # Determine display city name
    display_city = city if city else "San Francisco"
    if entry:
        msg = make_recommendation(entry, display_city)
    else:
        msg = f"❌ No weather data found for '{display_city}'. Try another city or use /forecast for default (San Francisco)."
    await update.message.reply_text(msg)

def main() -> None:
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("forecast", forecast))
    # Run the bot until the user presses Ctrl-C
    application.run_polling()

if __name__ == '__main__':
    main()
