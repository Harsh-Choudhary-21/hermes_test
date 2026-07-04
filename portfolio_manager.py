import os
import json
import uuid
from datetime import datetime
import numpy as np

class PortfolioManager:
    def __init__(self, filepath="portfolio.json"):
        self.filepath = filepath
        self.load_portfolio()

    def load_portfolio(self):
        """Load portfolio state from JSON file or initialize a new one."""
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r") as f:
                    self.state = json.load(f)
                # Ensure all required keys exist
                if "cash" not in self.state:
                    self.state["cash"] = 10000.0
                if "positions" not in self.state:
                    self.state["positions"] = []
                if "history" not in self.state:
                    self.state["history"] = []
                if "equity_history" not in self.state:
                    self.state["equity_history"] = [{
                        "timestamp": datetime.now().isoformat(),
                        "equity": self.state["cash"],
                        "pnl": 0.0
                    }]
                return
            except Exception as e:
                print(f"Error loading portfolio, resetting. Error: {e}")

        # Default initial state
        self.state = {
            "cash": 10000.0,
            "positions": [],
            "history": [],
            "equity_history": [{
                "timestamp": datetime.now().isoformat(),
                "equity": 10000.0,
                "pnl": 0.0
            }]
        }
        self.save_portfolio()

    def save_portfolio(self):
        """Save current portfolio state to JSON file."""
        try:
            with open(self.filepath, "w") as f:
                json.dump(self.state, f, indent=2)
        except Exception as e:
            print(f"Error saving portfolio: {e}")

    def reset_portfolio(self):
        """Reset portfolio to default state."""
        self.state = {
            "cash": 10000.0,
            "positions": [],
            "history": [],
            "equity_history": [{
                "timestamp": datetime.now().isoformat(),
                "equity": 10000.0,
                "pnl": 0.0
            }]
        }
        self.save_portfolio()

    def get_equity(self, current_market_prices):
        """
        Calculate total equity = cash + current value of all active positions.
        current_market_prices: dict mapping question to current YES contract price.
        """
        self.load_portfolio()
        positions_value = 0.0
        for pos in self.state["positions"]:
            q = pos["question"]
            price_yes = current_market_prices.get(q, pos["purchase_price"] if pos["outcome"] == "YES" else (1.0 - pos["purchase_price"]))
            
            # If we bought YES, our contract value is price_yes
            # If we bought NO, our contract value is (1.0 - price_yes)
            current_price = price_yes if pos["outcome"] == "YES" else (1.0 - price_yes)
            positions_value += pos["quantity"] * current_price

        return self.state["cash"] + positions_value

    def calculate_kelly(self, entry_price, agent_prob, risk_multiplier=0.5):
        """
        Calculate Kelly Criteria bet size.
        entry_price: price of contract ($0.01 to $0.99)
        agent_prob: agent's estimated probability (0.0 to 1.0)
        risk_multiplier: fractional Kelly factor (e.g. 0.5 for Half-Kelly)
        """
        if entry_price <= 0 or entry_price >= 1:
            return 0.0, 0.0
        
        # Net odds: we pay entry_price to win $1.00 (net profit is 1.0 - entry_price)
        # Net odds b = profit / stake = (1 - P) / P
        b = (1.0 - entry_price) / entry_price
        p = agent_prob
        q = 1.0 - p

        # Kelly fraction: f* = (p*b - q) / b = p - q/b
        # which simplifies to: (p - entry_price) / (1 - entry_price)
        f_star = (p * b - q) / b

        if f_star <= 0:
            return 0.0, 0.0

        # Apply fractional Kelly
        f_adj = f_star * risk_multiplier
        
        # Max 10% of portfolio size per trade for risk management
        f_adj = min(f_adj, 0.10)

        suggested_stake = self.state["cash"] * f_adj
        return float(f_star), float(suggested_stake)

    def buy_position(self, city, question, outcome, price, amount_usd, agent_prob):
        """Execute a paper trade buy order."""
        self.load_portfolio()
        if amount_usd > self.state["cash"]:
            amount_usd = self.state["cash"] # Clip to available cash

        if amount_usd < 5.0: # Minimum bet size $5
            return {"error": "Insufficient funds or bet size too small (min $5)"}

        quantity = amount_usd / price
        pos_id = str(uuid.uuid4())[:8]

        position = {
            "id": pos_id,
            "city": city,
            "question": question,
            "outcome": outcome,
            "purchase_price": price,
            "quantity": quantity,
            "invested": amount_usd,
            "agent_prob_at_entry": agent_prob,
            "timestamp": datetime.now().isoformat(),
            "hedged": False,
            "hedge_sibling_id": None
        }

        self.state["cash"] -= amount_usd
        self.state["positions"].append(position)

        # Log to transaction history
        self.state["history"].append({
            "id": str(uuid.uuid4())[:8],
            "position_id": pos_id,
            "city": city,
            "question": question,
            "action": f"BUY_{outcome}",
            "price": price,
            "quantity": quantity,
            "amount": amount_usd,
            "pnl": 0.0,
            "timestamp": datetime.now().isoformat(),
            "details": f"Bought {quantity:.2f} {outcome} contracts at ${price:.2f}"
        })

        self.save_portfolio()
        return {"success": True, "position": position}

    def close_position(self, position_id, current_price):
        """Sell/close an active position at the current market price."""
        self.load_portfolio()
        position = None
        for pos in self.state["positions"]:
            if pos["id"] == position_id:
                position = pos
                break
        
        if not position:
            return {"error": "Position not found"}

        # Value of position = quantity * current_price
        # If we bought YES, current_price is the YES price
        # If we bought NO, current_price is the NO price
        sell_value = position["quantity"] * current_price
        pnl = sell_value - position["invested"]

        self.state["cash"] += sell_value
        self.state["positions"].remove(position)

        # Log transaction
        self.state["history"].append({
            "id": str(uuid.uuid4())[:8],
            "position_id": position_id,
            "city": position["city"],
            "question": position["question"],
            "action": f"SELL_{position['outcome']}",
            "price": current_price,
            "quantity": position["quantity"],
            "amount": sell_value,
            "pnl": pnl,
            "timestamp": datetime.now().isoformat(),
            "details": f"Sold {position['quantity']:.2f} {position['outcome']} contracts at ${current_price:.2f}. PnL: ${pnl:+.2f}"
        })

        self.save_portfolio()
        return {"success": True, "pnl": pnl}

    def hedge_position(self, position_id, opposite_price):
        """
        Hedge an active position by buying an equal number of opposite contracts.
        Locks in a guaranteed payout/PnL.
        """
        self.load_portfolio()
        position = None
        for pos in self.state["positions"]:
            if pos["id"] == position_id:
                position = pos
                break

        if not position:
            return {"error": "Position not found"}
        
        if position["hedged"]:
            return {"error": "Position is already hedged"}

        opposite_outcome = "NO" if position["outcome"] == "YES" else "YES"
        hedge_cost = position["quantity"] * opposite_price

        if hedge_cost > self.state["cash"]:
            return {"error": f"Insufficient cash to place hedge. Required: ${hedge_cost:.2f}, Available: ${self.state['cash']:.2f}"}

        # Deduct cash
        self.state["cash"] -= hedge_cost
        
        # Mark position as hedged
        position["hedged"] = True
        position["invested"] += hedge_cost # Total investment is now higher
        
        # We now hold BOTH YES and NO of same quantity.
        # This pays out EXACTLY 1.00 * quantity regardless of outcome!
        # Guaranteed payout = quantity
        # Guaranteed net PnL = quantity - (invested_original + hedge_cost)
        #                    = quantity - quantity * P_purchase - quantity * P_hedge
        #                    = quantity * (1.0 - P_purchase - P_hedge)
        guaranteed_payout = position["quantity"]
        pnl = guaranteed_payout - position["invested"]

        # Log transaction
        self.state["history"].append({
            "id": str(uuid.uuid4())[:8],
            "position_id": position_id,
            "city": position["city"],
            "question": position["question"],
            "action": f"HEDGE_{opposite_outcome}",
            "price": opposite_price,
            "quantity": position["quantity"],
            "amount": hedge_cost,
            "pnl": 0.0,
            "timestamp": datetime.now().isoformat(),
            "details": f"Hedged position by buying {position['quantity']:.2f} {opposite_outcome} contracts at ${opposite_price:.2f}. Locked in PnL: ${pnl:+.2f}"
        })

        self.save_portfolio()
        return {"success": True, "locked_pnl": pnl}

    def resolve_markets(self, actual_weather_conditions):
        """
        Resolve active positions based on actual weather conditions.
        actual_weather_conditions: dict mapping city name to a dict of values:
          e.g., {'New York, US': {'temp': 88.5, 'rain_prob': 10}, ...}
        """
        self.load_portfolio()
        resolved_count = 0
        pnl_generated = 0.0
        active_positions = list(self.state["positions"])

        for pos in active_positions:
            city = pos["city"]
            question = pos["question"]
            outcome = pos["outcome"]
            
            # Find matching actual weather data
            weather = actual_weather_conditions.get(city)
            if not weather:
                continue # Can't resolve without data
            
            # Determine if event happened
            event_happened = False
            actual_value_str = ""
            
            # Parse threshold and comparison from question (e.g. "Will temperature exceed 85°F...")
            q_lower = question.lower()
            if "exceed" in q_lower or "above" in q_lower:
                import re
                temp_match = re.search(r'(\d+)\s*°?f?', q_lower)
                threshold = float(temp_match.group(1)) if temp_match else 85.0
                actual_temp = weather.get("temp", 70.0)
                event_happened = (actual_temp > threshold)
                actual_value_str = f"{actual_temp:.1f}°F"
            elif "precipitation" in q_lower or "rain" in q_lower:
                actual_rain = weather.get("rain_chance", 0.0) # percentage 0-100
                event_happened = (actual_rain > 30.0) # Assume yes if rain chance/amount exceeded threshold
                actual_value_str = f"{actual_rain:.1f}% rain chance"
            elif "below freezing" in q_lower or "freezing" in q_lower:
                actual_temp = weather.get("temp", 70.0)
                event_happened = (actual_temp <= 32.0)
                actual_value_str = f"{actual_temp:.1f}°F"
            else:
                # Default fallback
                event_happened = True
                actual_value_str = "N/A"

            # Determine payout: contract resolves to 1.00 on win, 0.00 on loss
            # If position was hedged, it gets payout of 1.00 * quantity regardless of outcome!
            win = (outcome == "YES" and event_happened) or (outcome == "NO" and not event_happened)
            
            if pos["hedged"]:
                payout = pos["quantity"] # We hold both YES and NO
                win_str = "HEDGED (Win-Win)"
            else:
                payout = pos["quantity"] if win else 0.0
                win_str = "WIN" if win else "LOSS"

            pnl = payout - pos["invested"]
            self.state["cash"] += payout
            pnl_generated += pnl
            resolved_count += 1
            
            # Remove from active positions
            self.state["positions"].remove(pos)

            # Move to history
            self.state["history"].append({
                "id": str(uuid.uuid4())[:8],
                "position_id": pos["id"],
                "city": city,
                "question": question,
                "action": "RESOLVE",
                "price": 1.00 if win else 0.00,
                "quantity": pos["quantity"],
                "amount": payout,
                "pnl": pnl,
                "timestamp": datetime.now().isoformat(),
                "details": f"Market Resolved: {win_str}. Condition: {actual_value_str}. Payout: ${payout:.2f}. PnL: ${pnl:+.2f}"
            })

        if resolved_count > 0:
            # Append to equity history
            current_prices = {} # Resolved, so active positions value will be recalculated
            equity = self.get_equity(current_prices)
            self.state["equity_history"].append({
                "timestamp": datetime.now().isoformat(),
                "equity": equity,
                "pnl": float(equity - 10000.0)
            })
            self.save_portfolio()
            
        return {"resolved": resolved_count, "pnl": pnl_generated}
