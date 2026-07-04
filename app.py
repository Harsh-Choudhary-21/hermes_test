import os
import sys
import json
import threading
from datetime import datetime, timedelta
import numpy as np
from flask import Flask, render_template, jsonify, request
from portfolio_manager import PortfolioManager
from weather_bot import fetch_weather_data as bot_fetch_weather_data, run_telegram_bot_async

# Hermes AI Agent framework - powers all weather-market analysis and recommendations
from hermes_weather_agent import HermesWeatherAgent

app = Flask(__name__)


# Initialize Portfolio and Hermes AI Agent
portfolio = PortfolioManager("portfolio.json")
agent = HermesWeatherAgent(confidence_threshold=0.60)

# Configuration for 6 cities (including San Francisco for Apify scraping demo)
CITIES = [
    {"name": "New York, US", "lat": 40.7128, "lon": -74.0060, "question": "Will temperature exceed 85°F in New York today?", "event_type": "temperature_exceeds", "threshold": 85.0},
    {"name": "London, UK", "lat": 51.5074, "lon": -0.1278, "question": "Will there be precipitation in London tomorrow?", "event_type": "precipitation", "threshold": None},
    {"name": "Tokyo, JP", "lat": 35.6762, "lon": 139.6503, "question": "Will temperature exceed 90°F in Tokyo today?", "event_type": "temperature_exceeds", "threshold": 90.0},
    {"name": "Sydney, AU", "lat": -33.8688, "lon": 151.2093, "question": "Will temperature be below 45°F in Sydney today?", "event_type": "temperature_below_freezing", "threshold": 45.0},
    {"name": "Paris, FR", "lat": 48.8566, "lon": 2.3522, "question": "Will there be precipitation in Paris tomorrow?", "event_type": "precipitation", "threshold": None},
    {"name": "San Francisco, CA", "lat": 37.7749, "lon": -122.4194, "question": "Will temperature exceed 20°C in San Francisco today?", "event_type": "temperature_exceeds", "threshold": 68.0}
]

# State variables
sim_state = {
    "current_date": datetime.now().strftime("%Y-%m-%d"),
    "auto_trade": False,
    "cities_cache": {}
}

def generate_city_data(city_cfg, date_str):
    """Fetch live weather data and run the Hermes AI agent to generate Polymarket trade recommendations."""
    # Fetch live weather data via weather_bot integration
    weather = bot_fetch_weather_data(city_cfg["name"])
    if not weather:
        # Fallback defaults if APIs are offline
        weather = {
            "location": city_cfg["name"],
            "date": date_str,
            "highTemp": 22.0,
            "lowTemp": 12.0,
            "temp": 18.0,
            "conditions": "Clear",
            "precipChance": 10,
            "humidity": 65,
            "windSpeed": 12,
            "source": "fallback"
        }

    # Convert temperatures to Fahrenheit since thresholds are in degF
    temp_f = weather.get("temp", weather["highTemp"]) * 9/5 + 32
    high_f = weather["highTemp"] * 9/5 + 32
    low_f = weather["lowTemp"] * 9/5 + 32

    # Determine event comparison direction
    event_type = city_cfg["event_type"]
    threshold = city_cfg["threshold"]
    comparison = "below" if "below" in city_cfg["question"].lower() else "above"

    location = {
        "name": city_cfg["name"],
        "lat": city_cfg["lat"],
        "lon": city_cfg["lon"],
    }

    # --- Run full Hermes AI analysis ---
    hermes_result = agent.analyze_weather_market(
        location=location,
        weather_data=weather,
        market_question=city_cfg["question"],
        event_type=event_type,
        threshold=threshold,
        comparison=comparison,
    )

    our_prob = hermes_result.get("our_probability", 0.5)
    rec_decision = hermes_result.get("recommendation", "NO BET")
    reasoning = hermes_result.get("reasoning", "")
    ev = hermes_result.get("expected_value", 0.0)
    confidence = hermes_result.get("confidence", 0.0)

    # Determine live price YES/NO contract based on precipitation or temperature
    precip = weather["precipChance"]
    price_yes = max(0.08, min(0.92, precip / 100.0))
    if event_type == "temperature_exceeds" or event_type == "temperature_below_freezing":
        price_yes = max(0.08, min(0.92, 0.5 + (weather["highTemp"] - 20) * 0.05))

    price_yes = round(price_yes, 2)
    price_no = round(1.0 - price_yes, 2)

    # Compute Kelly Bet suggestions
    suggested_outcome = None
    kelly_fraction = 0.0
    suggested_stake = 0.0

    if rec_decision == "YES":
        suggested_outcome = "YES"
        kelly_fraction, suggested_stake = portfolio.calculate_kelly(price_yes, our_prob)
    elif rec_decision == "NO":
        suggested_outcome = "NO"
        kelly_fraction, suggested_stake = portfolio.calculate_kelly(price_no, 1.0 - our_prob)

    return {
        "name": city_cfg["name"],
        "weather": {
            "temp": round(weather.get("temp", weather["highTemp"]), 1),
            "max_temp": round(weather["highTemp"], 1),
            "min_temp": round(weather["lowTemp"], 1),
            "rain_chance": round(weather["precipChance"], 1),
            "humidity": round(weather["humidity"], 1),
            "wind": round(weather["windSpeed"], 1),
            "conditions": weather["conditions"],
            "source": weather["source"]
        },
        "market": {
            "question": city_cfg["question"],
            "price_yes": price_yes,
            "price_no": price_no,
            "volume": 20000.0,
            "liquidity": 15000.0
        },
        "agent": {
            "prob": round(our_prob, 2),
            "recommendation": rec_decision,
            "suggested_outcome": suggested_outcome,
            "kelly_fraction": round(kelly_fraction, 3),
            "suggested_stake": round(suggested_stake, 2),
            "expected_value": round(ev, 3),
            "confidence": round(confidence, 3),
            "reasoning": reasoning
        }
    }

def run_agent_scan():
    """Scan all cities and update the cache."""
    date_str = sim_state["current_date"]
    cache = {}
    for city_cfg in CITIES:
        cache[city_cfg["name"]] = generate_city_data(city_cfg, date_str)
    sim_state["cities_cache"] = cache
    return cache

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/dashboard", methods=["GET"])
def get_dashboard_data():
    """Retrieve full status for the dashboard UI."""
    if not sim_state["cities_cache"]:
        run_agent_scan()
        
    # Recalculate equity using current simulated prices
    current_prices = {}
    for city, data in sim_state["cities_cache"].items():
        q = data["market"]["question"]
        current_prices[q] = data["market"]["price_yes"]
        
    equity = portfolio.get_equity(current_prices)
    
    # Calculate stats
    history = portfolio.state["history"]
    resolved_trades = [h for h in history if h["action"] == "RESOLVE"]
    win_count = sum(1 for t in resolved_trades if t["pnl"] > 0)
    loss_count = sum(1 for t in resolved_trades if t["pnl"] < 0)
    total_resolved = len(resolved_trades)
    win_rate = (win_count / total_resolved * 100) if total_resolved > 0 else 0
    total_pnl = sum(t["pnl"] for t in resolved_trades)
    
    # Calculate current open risk exposure
    open_exposure = sum(pos["invested"] for pos in portfolio.state["positions"])

    # Prepare historical chart data
    chart_data = []
    # If no history, add starting point
    if not portfolio.state["equity_history"]:
        portfolio.state["equity_history"].append({
            "timestamp": datetime.now().isoformat(),
            "equity": 10000.0,
            "pnl": 0.0
        })
    chart_data = portfolio.state["equity_history"]

    return jsonify({
        "cash": round(portfolio.state["cash"], 2),
        "equity": round(equity, 2),
        "open_exposure": round(open_exposure, 2),
        "total_pnl": round(total_pnl, 2),
        "win_rate": round(win_rate, 1),
        "total_trades": total_resolved,
        "current_date": sim_state["current_date"],
        "auto_trade": sim_state["auto_trade"],
        "positions": portfolio.state["positions"],
        "history": portfolio.state["history"][-50:], # Send last 50 transactions
        "cities": list(sim_state["cities_cache"].values()),
        "equity_history": chart_data
    })

@app.route("/api/scan", methods=["POST"])
def scan_markets():
    """Trigger the AI Agent to run scanning on weather and markets."""
    run_agent_scan()
    return jsonify({"success": True, "cities": list(sim_state["cities_cache"].values())})

@app.route("/api/tick", methods=["POST"])
def next_day_tick():
    """
    Advance simulation by 1 day:
    1. Resolve active positions based on actual weather
    2. Advance date
    3. Perform new scan
    4. Auto-trade if enabled
    """
    if not sim_state["cities_cache"]:
        run_agent_scan()

    # Step 1: Build actual weather values for resolution from current cache
    actual_weather = {}
    for city_name, city_data in sim_state["cities_cache"].items():
        actual_weather[city_name] = {
            "temp": city_data["weather"]["temp"] + np.random.normal(0, 1.0), # actual vs forecast noise
            "rain_chance": city_data["weather"]["rain_chance"]
        }

    # Resolve positions
    resolve_results = portfolio.resolve_markets(actual_weather)

    # Step 2: Advance simulated date
    curr_dt = datetime.strptime(sim_state["current_date"], "%Y-%m-%d")
    next_dt = curr_dt + timedelta(days=1)
    sim_state["current_date"] = next_dt.strftime("%Y-%m-%d")

    # Step 3: Scan for the new day
    run_agent_scan()

    # Step 4: If auto-trade is enabled, execute recommend trades
    auto_trades_count = 0
    if sim_state["auto_trade"]:
        for city_name, city_data in sim_state["cities_cache"].items():
            agent_info = city_data["agent"]
            market_info = city_data["market"]
            rec = agent_info["recommendation"]
            
            # check if already in position for this question
            already_holding = any(pos["question"] == market_info["question"] for pos in portfolio.state["positions"])
            
            if not already_holding and rec in ["YES", "NO"] and agent_info["suggested_stake"] >= 5.0:
                price = market_info["price_yes"] if rec == "YES" else market_info["price_no"]
                portfolio.buy_position(
                    city=city_name,
                    question=market_info["question"],
                    outcome=rec,
                    price=price,
                    amount_usd=agent_info["suggested_stake"],
                    agent_prob=agent_info["prob"]
                )
                auto_trades_count += 1

        # Save portfolio changes if auto-trades occurred
        if auto_trades_count > 0:
            # Re-update cache to reflect position changes
            pass

    return jsonify({
        "success": True,
        "resolved_trades": resolve_results["resolved"],
        "resolved_pnl": round(resolve_results["pnl"], 2),
        "auto_trades_placed": auto_trades_count,
        "new_date": sim_state["current_date"]
    })

@app.route("/api/trade", methods=["POST"])
def execute_manual_trade():
    """Execute a paper trade manually."""
    data = request.json
    city = data.get("city")
    question = data.get("question")
    outcome = data.get("outcome") # "YES" or "NO"
    price = float(data.get("price"))
    amount = float(data.get("amount"))
    agent_prob = float(data.get("agent_prob", 0.5))

    # Check for duplicate positions on same market
    for pos in portfolio.state["positions"]:
        if pos["question"] == question:
            return jsonify({"error": "Already holding a position on this market. Resolve or hedge first."}), 400

    result = portfolio.buy_position(city, question, outcome, price, amount, agent_prob)
    if "error" in result:
        return jsonify(result), 400

    return jsonify({"success": True, "position": result["position"]})

@app.route("/api/hedge", methods=["POST"])
def execute_hedge():
    """Hedge an active position by buying opposite outcome."""
    data = request.json
    position_id = data.get("position_id")
    opposite_price = float(data.get("opposite_price"))

    result = portfolio.hedge_position(position_id, opposite_price)
    if "error" in result:
        return jsonify(result), 400

    return jsonify({"success": True, "locked_pnl": round(result["locked_pnl"], 2)})

@app.route("/api/close", methods=["POST"])
def execute_close():
    """Close/sell an active position entirely at current market price."""
    data = request.json
    position_id = data.get("position_id")
    
    # Find current price in active scan cache
    pos = next((p for p in portfolio.state["positions"] if p["id"] == position_id), None)
    if not pos:
        return jsonify({"error": "Position not found"}), 400
        
    city_data = sim_state["cities_cache"].get(pos["city"])
    if not city_data:
        return jsonify({"error": "City data cache expired, please scan first"}), 400
        
    current_price = city_data["market"]["price_yes"] if pos["outcome"] == "YES" else city_data["market"]["price_no"]
    
    result = portfolio.close_position(position_id, current_price)
    if "error" in result:
        return jsonify(result), 400

    return jsonify({"success": True, "pnl": round(result["pnl"], 2)})

@app.route("/api/toggle_auto", methods=["POST"])
def toggle_auto_trade():
    """Toggle automated trading logic."""
    sim_state["auto_trade"] = not sim_state["auto_trade"]
    return jsonify({"success": True, "auto_trade": sim_state["auto_trade"]})

@app.route("/api/reset", methods=["POST"])
def reset_portfolio():
    """Reset the trading portfolio and simulation time."""
    portfolio.reset_portfolio()
    sim_state["current_date"] = datetime.now().strftime("%Y-%m-%d")
    run_agent_scan()
    return jsonify({"success": True})

# Start Telegram bot in background thread
def start_bot_thread():
    try:
        run_telegram_bot_async()
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error running Telegram bot: {e}")

if __name__ == "__main__":
    # Start bot
    threading.Thread(target=start_bot_thread, daemon=True).start()
    # Start Flask without double reload
    app.run(debug=True, host="0.0.0.0", port=5000, use_reloader=False)
