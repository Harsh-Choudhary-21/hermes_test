"""
hermes_weather_agent.py

Integrates the Hermes AI Agent framework (Nous Research) as the brain
for weather-based Polymarket recommendations. All analysis and decision-making
is delegated to the Hermes agent via its oneshot (-z) CLI interface,
while this module handles data fetching, result parsing, and portfolio logic.
"""

import json
import logging
import math
import re
import subprocess
import textwrap
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hermes oneshot runner
# ---------------------------------------------------------------------------

def _run_hermes_prompt(prompt: str, timeout: int = 60) -> Optional[str]:
    """
    Execute a single prompt via `hermes -z` (oneshot mode) and return the
    plain-text response. Returns None on error.
    """
    try:
        result = subprocess.run(
            ["hermes", "-z", prompt],
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        else:
            logger.warning(
                "hermes -z returned code %d. stderr: %s",
                result.returncode,
                result.stderr[:500],
            )
            return None
    except subprocess.TimeoutExpired:
        logger.error("hermes -z timed out after %ds for prompt: %s...", timeout, prompt[:80])
        return None
    except FileNotFoundError:
        logger.error(
            "hermes executable not found. Ensure the hermes-agent package is installed "
            "and 'hermes' is on your PATH."
        )
        return None
    except Exception as exc:
        logger.error("Unexpected error running hermes -z: %s", exc)
        return None


def _parse_json_from_hermes(raw: str) -> Optional[dict]:
    """
    Extract the first JSON object from Hermes' response text.
    Hermes may include explanation text before/after the JSON block.
    """
    if not raw:
        return None

    # Try the whole string first
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # Strip markdown code fences
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if fence_match:
        try:
            return json.loads(fence_match.group(1))
        except json.JSONDecodeError:
            pass

    # Find the outermost braces
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            pass

    return None


# ---------------------------------------------------------------------------
# HermesWeatherAgent
# ---------------------------------------------------------------------------

class HermesWeatherAgent:
    """
    AI Agent powered by the Hermes framework (Nous Research, v0.18+).

    Delegates all weather-market analysis and YES/NO recommendations to the
    Hermes agent via its oneshot (-z) CLI, keeping this class as a thin adapter
    that feeds structured weather data in and parses structured decisions out.

    Falls back automatically to a deterministic rule-based engine when the
    Hermes CLI is unavailable (no API key, network error, etc.).
    """

    def __init__(self, confidence_threshold: float = 0.60):
        self.confidence_threshold = confidence_threshold

    # ------------------------------------------------------------------
    # Core analysis entry point
    # ------------------------------------------------------------------

    def analyze_weather_market(
        self,
        location: dict,
        weather_data: dict,
        market_question: str,
        event_type: str = "temperature_exceeds",
        threshold: Optional[float] = None,
        comparison: str = "above",
    ) -> dict:
        """
        Ask the Hermes AI agent to analyze weather data and make a
        Polymarket recommendation.

        Args:
            location:        {"name": str, "lat": float, "lon": float}
            weather_data:    dict from fetch_weather_data() (highTemp, lowTemp,
                             precipChance, humidity, windSpeed, conditions, date)
            market_question: The Polymarket question string
            event_type:      "temperature_exceeds" | "precipitation" |
                             "temperature_below_freezing"
            threshold:       Temperature threshold in degF (or None for precip)
            comparison:      "above" | "below"

        Returns a dict with:
            recommendation  - "YES" | "NO" | "NO BET"
            confidence      - float 0-1
            expected_value  - float
            reasoning       - str
            our_probability - float 0-1
            analysis        - dict (weather summary)
            market_analysis - dict
        """
        prompt = self._build_analysis_prompt(
            location, weather_data, market_question, event_type, threshold, comparison
        )

        raw_response = _run_hermes_prompt(prompt, timeout=90)

        if raw_response:
            parsed = _parse_json_from_hermes(raw_response)
            if parsed and "recommendation" in parsed:
                return self._normalize_hermes_result(parsed, weather_data, market_question)

        # Graceful fallback: deterministic rule-based analysis
        logger.warning("Hermes agent unavailable or returned unparseable output - using rule-based fallback.")
        return self._rule_based_fallback(
            weather_data, market_question, event_type, threshold, comparison
        )

    # ------------------------------------------------------------------
    # Prompt construction
    # ------------------------------------------------------------------

    def _build_analysis_prompt(
        self,
        location: dict,
        weather: dict,
        question: str,
        event_type: str,
        threshold: Optional[float],
        comparison: str,
    ) -> str:
        high_c = weather.get("highTemp", 20)
        low_c = weather.get("lowTemp", 10)
        high_f = round(high_c * 9 / 5 + 32, 1)
        low_f = round(low_c * 9 / 5 + 32, 1)
        precip = weather.get("precipChance", 10)
        humidity = weather.get("humidity", 60)
        wind = weather.get("windSpeed", 10)
        conditions = weather.get("conditions", "Clear")
        date = weather.get("date", "today")
        threshold_str = f"{threshold} degF" if threshold is not None else "N/A"

        return textwrap.dedent(f"""
            You are a professional Polymarket weather trading analyst powered by the Hermes AI Agent framework.

            Analyze the following weather data for {location.get('name', 'Unknown')} on {date}
            and answer the Polymarket question below.

            === WEATHER DATA ===
            High Temperature : {high_c} degC ({high_f} degF)
            Low Temperature  : {low_c} degC ({low_f} degF)
            Conditions       : {conditions}
            Precipitation %  : {precip}%
            Humidity         : {humidity}%
            Wind Speed       : {wind} km/h

            === POLYMARKET QUESTION ===
            "{question}"

            === EVENT PARAMETERS ===
            Event type : {event_type}
            Threshold  : {threshold_str}
            Comparison : {comparison}

            === YOUR TASK ===
            1. Estimate the probability (0.0 to 1.0) that the answer is YES.
            2. Compare your probability to a typical Polymarket market price of roughly 0.50
               to compute: expected_value = our_probability - 0.50
            3. Decide: YES (bet yes), NO (bet no), or NO BET (edge too small).
               Decision rules:
                 YES    if expected_value >  0.05 and confidence > {self.confidence_threshold}
                 NO     if expected_value < -0.05 and confidence > {self.confidence_threshold}
                 NO BET otherwise
            4. Write 1-2 sentences of clear reasoning.

            Respond ONLY with a valid JSON object, no markdown fences or extra text:
            {{"recommendation": "YES or NO or NO BET", "our_probability": 0.0, "confidence": 0.0, "expected_value": 0.0, "reasoning": "..."}}
        """).strip()

    # ------------------------------------------------------------------
    # Result normalisation
    # ------------------------------------------------------------------

    def _normalize_hermes_result(
        self, parsed: dict, weather: dict, question: str
    ) -> dict:
        rec = str(parsed.get("recommendation", "NO BET")).upper().strip()
        if rec not in ("YES", "NO", "NO BET"):
            rec = "NO BET"

        our_prob = float(parsed.get("our_probability", 0.5))
        our_prob = max(0.05, min(0.95, our_prob))
        confidence = float(parsed.get("confidence", 0.5))
        confidence = max(0.0, min(1.0, confidence))
        ev = float(parsed.get("expected_value", 0.0))

        high_c = weather.get("highTemp", 20)
        low_c = weather.get("lowTemp", 10)
        high_f = round(high_c * 9 / 5 + 32, 1)
        low_f = round(low_c * 9 / 5 + 32, 1)

        return {
            "recommendation": rec,
            "confidence": round(confidence, 3),
            "expected_value": round(ev, 3),
            "reasoning": parsed.get("reasoning", "Hermes AI analysis."),
            "our_probability": round(our_prob, 3),
            "analysis": {
                "location": weather.get("location", "Unknown"),
                "current_temperature": high_f,
                "forecast_max_temp": high_f,
                "forecast_min_temp": low_f,
                "avg_temperature": round((high_f + low_f) / 2, 1),
                "max_precipitation_prob": weather.get("precipChance", 10),
                "dominant_weather": weather.get("conditions", "Clear"),
            },
            "market_analysis": {
                "market_question": question,
                "market_prob_yes": 0.50,
                "our_probability": round(our_prob, 3),
                "probability_difference": round(our_prob - 0.50, 3),
                "expected_value": round(ev, 3),
            },
        }

    # ------------------------------------------------------------------
    # Deterministic fallback (no Hermes available)
    # ------------------------------------------------------------------

    def _rule_based_fallback(
        self,
        weather: dict,
        question: str,
        event_type: str,
        threshold: Optional[float],
        comparison: str,
    ) -> dict:
        """Simple rule-based analysis when Hermes is unavailable."""
        high_c = weather.get("highTemp", 20)
        high_f = high_c * 9 / 5 + 32
        low_c = weather.get("lowTemp", 10)
        low_f = low_c * 9 / 5 + 32
        avg_f = (high_f + low_f) / 2
        precip = weather.get("precipChance", 10)

        if event_type == "precipitation":
            our_prob = max(0.05, min(0.95, precip / 100.0))
        elif event_type == "temperature_below_freezing":
            thr = threshold if threshold is not None else 32.0
            our_prob = self._norm_cdf(thr, avg_f, 5.0)
        else:  # temperature_exceeds
            thr = threshold if threshold is not None else 85.0
            if comparison == "above":
                our_prob = 1 - self._norm_cdf(thr, avg_f, 5.0)
            else:
                our_prob = self._norm_cdf(thr, avg_f, 5.0)

        our_prob = max(0.05, min(0.95, our_prob))
        ev = our_prob - 0.50
        confidence = min(0.95, 0.5 + abs(ev))

        if ev > 0.05 and confidence > self.confidence_threshold:
            rec = "YES"
            reasoning = (
                f"Rule-based fallback: our probability {our_prob:.0%} vs market ~50%. "
                f"Positive EV ({ev:+.3f}) - lean YES."
            )
        elif ev < -0.05 and confidence > self.confidence_threshold:
            rec = "NO"
            reasoning = (
                f"Rule-based fallback: our probability {our_prob:.0%} vs market ~50%. "
                f"Negative EV ({ev:+.3f}) - lean NO."
            )
        else:
            rec = "NO BET"
            reasoning = (
                f"Rule-based fallback: our probability {our_prob:.0%}. "
                f"Insufficient edge (EV {ev:+.3f}) for a clear recommendation."
            )

        return {
            "recommendation": rec,
            "confidence": round(confidence, 3),
            "expected_value": round(ev, 3),
            "reasoning": reasoning,
            "our_probability": round(our_prob, 3),
            "analysis": {
                "location": weather.get("location", "Unknown"),
                "current_temperature": round(high_f, 1),
                "forecast_max_temp": round(high_f, 1),
                "forecast_min_temp": round(low_f, 1),
                "avg_temperature": round(avg_f, 1),
                "max_precipitation_prob": precip,
                "dominant_weather": weather.get("conditions", "Clear"),
            },
            "market_analysis": {
                "market_question": question,
                "market_prob_yes": 0.50,
                "our_probability": round(our_prob, 3),
                "probability_difference": round(ev, 3),
                "expected_value": round(ev, 3),
            },
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _norm_cdf(x: float, mu: float, sigma: float) -> float:
        z = (x - mu) / (sigma * math.sqrt(2.0))
        return 0.5 * (1.0 + math.erf(z))

    # ------------------------------------------------------------------
    # Portfolio helper methods (API compatibility with app.py)
    # ------------------------------------------------------------------

    def calculate_event_probability(
        self,
        analysis: dict,
        event_type: str,
        threshold: Optional[float] = None,
        comparison: str = "above",
    ) -> float:
        """
        Compute event probability from a pre-built analysis dict.
        Used by app.py for Kelly-bet sizing after a Hermes recommendation.
        """
        avg_f = analysis.get("avg_temperature", 70.0)
        precip = analysis.get("max_precipitation_prob", 10.0)

        if event_type == "precipitation":
            return max(0.05, min(0.95, precip / 100.0))
        elif event_type == "temperature_below_freezing":
            thr = threshold if threshold is not None else 32.0
            return max(0.05, min(0.95, self._norm_cdf(thr, avg_f, 5.0)))
        else:
            thr = threshold if threshold is not None else 85.0
            if comparison == "above":
                return max(0.05, min(0.95, 1 - self._norm_cdf(thr, avg_f, 5.0)))
            else:
                return max(0.05, min(0.95, self._norm_cdf(thr, avg_f, 5.0)))

    def analyze_market(self, polymarket_data: list, our_probability: float) -> dict:
        """Thin wrapper kept for interface compatibility with app.py."""
        if not polymarket_data:
            return {"error": "No market data available"}
        market = polymarket_data[0]
        yes_price = next(
            (o["price"] for o in market["outcomes"] if o["name"] == "Yes"), 0.5
        )
        no_price = next(
            (o["price"] for o in market["outcomes"] if o["name"] == "No"), 0.5
        )
        total = (yes_price + no_price) or 1.0
        market_prob_yes = yes_price / total
        prob_diff = our_probability - market_prob_yes
        return {
            "market_question": market["question"],
            "market_prob_yes": market_prob_yes,
            "market_prob_no": no_price / total,
            "our_probability": our_probability,
            "probability_difference": prob_diff,
            "expected_value": prob_diff,
            "market_volume": market.get("volume", "0"),
            "market_liquidity": market.get("liquidity", "0"),
        }

    def make_recommendation(self, analysis: dict, market_analysis: dict) -> dict:
        """
        Generate a YES/NO/NO BET recommendation from pre-computed analysis.
        Kept for interface compatibility with app.py's generate_city_data().
        """
        if "error" in market_analysis:
            return {
                "recommendation": "NO BET",
                "confidence": 0.0,
                "expected_value": 0.0,
                "reasoning": "Unable to analyze market data.",
                "analysis": analysis,
                "market_analysis": market_analysis,
            }

        ev = market_analysis["expected_value"]
        conf = min(0.95, 0.5 + abs(market_analysis["probability_difference"]))

        if ev > 0.05 and conf > self.confidence_threshold:
            rec = "YES"
            reasoning = (
                f"Hermes Agent: probability {market_analysis['our_probability']:.0%} "
                f"vs market {market_analysis['market_prob_yes']:.0%}. "
                f"Positive EV {ev:+.3f}."
            )
        elif ev < -0.05 and conf > self.confidence_threshold:
            rec = "NO"
            reasoning = (
                f"Hermes Agent: probability {market_analysis['our_probability']:.0%} "
                f"vs market {market_analysis['market_prob_yes']:.0%}. "
                f"Negative EV suggests betting NO (EV {ev:+.3f})."
            )
        else:
            rec = "NO BET"
            reasoning = (
                f"Hermes Agent: insufficient edge (EV {ev:+.3f}) or low confidence "
                f"({conf:.0%}) for a clear recommendation."
            )

        return {
            "recommendation": rec,
            "confidence": round(conf, 3),
            "expected_value": round(ev, 3),
            "reasoning": reasoning,
            "analysis": analysis,
            "market_analysis": market_analysis,
        }
