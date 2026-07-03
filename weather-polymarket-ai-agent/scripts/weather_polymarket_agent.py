#!/usr/bin/env python3
"""
Weather Prediction AI Agent for Polymarket
Analyzes weather and climate data to provide yes/no investment recommendations
"""

import os
import json
import yaml
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import argparse
import logging
from typing import Dict, List, Tuple, Optional
import time

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class WeatherPolymarketAgent:
    def __init__(self, config_path: str = "config.yaml"):
        """Initialize the agent with configuration."""
        self.config = self.load_config(config_path)
        self.setup_api_keys()
        
    def load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file."""
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            return config
        except FileNotFoundError:
            logger.warning(f"Config file {config_path} not found. Using defaults.")
            return self.get_default_config()
    
    def get_default_config(self) -> dict:
        """Return default configuration."""
        return {
            'default_locations': [
                {'name': 'New York, US', 'lat': 40.7128, 'lon': -74.0060},
                {'name': 'London, UK', 'lat': 51.5074, 'lon': -0.1278}
            ],
            'analysis': {
                'forecast_hours': 24,
                'climate_normal_years': 30,
                'confidence_threshold': 0.6
            },
            'polymarket_markets': [
                "Will temperature exceed X°F in [city] on [date]?",
                "Will there be precipitation in [city] on [date]?",
                "Will temperature be below freezing in [city] on [date]?"
            ],
            'thresholds': {
                'temperature_variance_threshold': 5.0,
                'precipitation_probability_threshold': 0.3,
                'extreme_wind_threshold': 25
            }
        }
    
    def setup_api_keys(self):
        """Setup API keys from environment variables."""
        self.api_keys = {
            'apify': os.getenv('APIFY_TOKEN'),
            'openweather': os.getenv('OPENWEATHER_API_KEY'),
            'weatherapi': os.getenv('WEATHERAPI_KEY'),
            'noaa': os.getenv('NOAA_TOKEN')
        }
        
    def get_weather_data(self, location: dict, forecast_hours: int = 24) -> dict:
        """
        Get weather data from various sources.
        In a real implementation, this would use Apify actors or direct API calls.
        For this example, we'll generate realistic mock data.
        """
        logger.info(f"Fetching weather data for {location['name']}")
        
        # Generate realistic mock data based on location
        base_temp = location['lat'] * 2 - 10  # Rough temperature estimate based on latitude
        if location['lat'] > 0:  # Northern hemisphere
            base_temp += 15
        else:  # Southern hemisphere
            base_temp += 25
            
        # Generate forecast data
        forecast_data = []
        base_time = datetime.now()
        
        for i in range(forecast_hours):
            hour_offset = timedelta(hours=i)
            forecast_time = base_time + hour_offset
            
            # Add daily temperature variation
            hour_of_day = forecast_time.hour
            temp_variation = 5 * np.sin((hour_of_day - 6) * np.pi / 12)  # Peak at 2 PM
            temp = base_temp + temp_variation + np.random.normal(0, 2)
            
            # Precipitation probability (higher in afternoon)
            precip_base = 0.3 if 12 <= hour_of_day <= 18 else 0.1
            precip_prob = min(0.9, max(0.0, precip_base + np.random.normal(0, 0.1)))
            
            forecast_data.append({
                'time': forecast_time.isoformat(),
                'temperature': round(temp, 1),
                'feels_like': round(temp + np.random.normal(0, 1), 1),
                'humidity': int(np.clip(50 + np.random.normal(0, 15), 20, 90)),
                'pressure': round(1013 + np.random.normal(0, 10), 1),
                'wind_speed': round(np.random.exponential(5), 1),
                'wind_deg': int(np.random.uniform(0, 360)),
                'clouds': int(np.random.uniform(0, 100)),
                'precipitation_probability': round(precip_prob, 2),
                'precipitation_amount': round(np.random.exponential(0.1) if precip_prob > 0.3 else 0, 2),
                'weather_condition': np.random.choice(['clear', 'clouds', 'rain', 'snow', 'mist'], 
                                                    p=[0.4, 0.3, 0.2, 0.05, 0.05])
            })
        
        # Current weather (first hour)
        current = forecast_data[0].copy()
        
        # Historical climate data (simplified - 30-year averages)
        # In reality, you'd fetch this from NOAA or similar
        historical_avg = base_temp + np.random.normal(0, 1)  # Slight variation from "normal"
        
        return {
            'location': location,
            'current': current,
            'forecast': forecast_data,
            'historical_average': historical_avg,
            'timestamp': datetime.now().isoformat()
        }
    
    def get_polymarket_data(self, query: str = "") -> list:
        """
        Get Polymarket market data.
        In production, this would use the Polymarket API or Apify actor.
        """
        logger.info(f"Fetching Polymarket data for query: {query}")
        
        # Mock Polymarket data
        markets = [
            {
                'question': f"Will temperature exceed 85°F in New York today?",
                'outcomes': [
                    {'name': 'Yes', 'price': 0.65},  # 65% implied probability
                    {'name': 'No', 'price': 0.35}
                ],
                'volume': '12000',
                'liquidity': '8000',
                'volume_24h': '5000',
                'last_updated': datetime.now().isoformat()
            },
            {
                'question': f"Will there be precipitation in London tomorrow?",
                'outcomes': [
                    {'name': 'Yes', 'price': 0.30},
                    {'name': 'No', 'price': 0.70}
                ],
                'volume': '8000',
                'liquidity': '5000',
                'volume_24h': '3000',
                'last_updated': datetime.now().isoformat()
            }
        ]
        
        # Filter by query if provided
        if query:
            markets = [m for m in markets if query.lower() in m['question'].lower()]
            
        return markets
    
    def analyze_weather_data(self, weather_data: dict) -> dict:
        """
        Analyze weather data to predict probabilities for various weather events.
        """
        location = weather_data['location']
        current = weather_data['current']
        forecast = weather_data['forecast']
        historical_avg = weather_data['historical_average']
        
        # Extract forecast data for analysis
        temps = [hour['temperature'] for hour in forecast]
        precip_probs = [hour['precipitation_probability'] for hour in forecast]
        humidities = [hour['humidity'] for hour in forecast]
        wind_speeds = [hour['wind_speed'] for hour in forecast]
        
        analysis = {
            'location': location['name'],
            'current_temperature': current['temperature'],
            'forecast_max_temp': max(temps),
            'forecast_min_temp': min(temps),
            'avg_temperature': np.mean(temps),
            'temperature_trend': temps[-1] - temps[0],  # Change from now to end of forecast
            'max_precipitation_prob': max(precip_probs),
            'avg_precipitation_prob': np.mean(precip_probs),
            'total_precipitation_expected': sum([h['precipitation_amount'] for h in forecast]),
            'avg_humidity': np.mean(humidities),
            'max_wind_speed': max(wind_speeds),
            'avg_wind_speed': np.mean(wind_speeds),
            'historical_average': historical_avg,
            'temperature_anomaly': np.mean(temps) - historical_avg,
            'dominant_weather': max(set([h['weather_condition'] for h in forecast]), 
                                  key=[h['weather_condition'] for h in forecast].count)
        }
        
        return analysis
    
    def calculate_event_probability(self, analysis: dict, event_type: str, 
                                  threshold: float = None, 
                                  comparison: str = None) -> float:
        """
        Calculate probability of a specific weather event based on analysis.
        """
        if event_type == "temperature_exceeds":
            if threshold is None or comparison is None:
                return 0.5
            # Simple model: assume normal distribution around forecast mean
            mean_temp = analysis['avg_temperature']
            std_temp = 3.0  # Assume 3°F standard deviation
            
            if comparison == "above":
                # P(T > threshold)
                from scipy import stats
                prob = 1 - stats.norm.cdf(threshold, loc=mean_temp, scale=std_temp)
            elif comparison == "below":
                # P(T < threshold)
                from scipy import stats
                prob = stats.norm.cdf(threshold, loc=mean_temp, scale=std_temp)
            else:
                prob = 0.5
                
        elif event_type == "precipitation":
            # Use max precipitation probability from forecast
            prob = analysis['max_precipitation_prob']
            
        elif event_type == "temperature_below_freezing":
            # Probability temperature goes below 32°F (0°C)
            mean_temp = analysis['avg_temperature']
            std_temp = 3.0
            from scipy import stats
            prob = stats.norm.cdf(32, loc=mean_temp, scale=std_temp)
            
        else:
            prob = 0.5  # Default
            
        # Adjust based on anomaly
        anomaly = analysis['temperature_anomaly']
        if event_type in ["temperature_exceeds", "temperature_below_freezing"] and comparison == "above":
            # Positive anomaly increases chance of exceeding threshold
            prob = min(0.95, prob + (anomaly * 0.05))
        elif event_type in ["temperature_exceeds", "temperature_below_freezing"] and comparison == "below":
            # Positive anomaly decreases chance of going below threshold
            prob = max(0.05, prob - (anomaly * 0.05))
            
        return max(0.05, min(0.95, prob))  # Clamp between 5% and 95%
    
    def analyze_market(self, polymarket_data: list, our_probability: float) -> dict:
        """
        Analyze Polymarket data and compare with our probability estimate.
        """
        if not polymarket_data:
            return {'error': 'No market data available'}
            
        market = polymarket_data[0]  # Analyze first market for simplicity
        
        # Extract market probability (average of yes/no prices)
        yes_price = next((o['price'] for o in market['outcomes'] if o['name'] == 'Yes'), 0.5)
        no_price = next((o['price'] for o in market['outcomes'] if o['name'] == 'No'), 0.5)
        
        # Normalize to get true probabilities (accounting for vig)
        total = yes_price + no_price
        if total > 0:
            market_prob_yes = yes_price / total
            market_prob_no = no_price / total
        else:
            market_prob_yes = 0.5
            market_prob_no = 0.5
            
        # Our probability vs market probability
        our_prob = our_probability
        market_prob = market_prob_yes  # Assuming we're betting on "Yes"
        
        probability_difference = our_prob - market_prob
        expected_value = probability_difference  # Simplified EV calculation
        
        return {
            'market_question': market['question'],
            'market_prob_yes': market_prob_yes,
            'market_prob_no': market_prob_no,
            'our_probability': our_prob,
            'probability_difference': probability_difference,
            'expected_value': expected_value,
            'market_volume': market.get('volume', '0'),
            'market_liquidity': market.get('liquidity', '0')
        }
    
    def make_recommendation(self, analysis: dict, market_analysis: dict) -> dict:
        """
        Make a final yes/no recommendation based on analysis.
        """
        if 'error' in market_analysis:
            return {
                'recommendation': 'NO BET',
                'confidence': 0.0,
                'expected_value': 0.0,
                'reasoning': "Unable to analyze market data",
                'analysis': analysis,
                'market_analysis': market_analysis
            }
        
        ev = market_analysis['expected_value']
        conf_threshold = self.config['analysis']['confidence_threshold']
        
        # Calculate confidence based on agreement between our model and market
        # Higher agreement = higher confidence in the direction of the edge
        prob_diff = abs(market_analysis['probability_difference'])
        confidence = min(0.95, 0.5 + prob_diff)  # Base 50% + difference
        
        # Make recommendation
        if ev > 0.05 and confidence > conf_threshold:  # Significant positive EV
            recommendation = "YES"
            reasoning = f"Our model predicts {market_analysis['our_probability']:.0%} chance vs market's {market_analysis['market_prob_yes']:.0%}. Positive expected value of {ev:.3f}."
        elif ev < -0.05 and confidence > conf_threshold:  # Significant negative EV
            recommendation = "NO"
            reasoning = f"Our model predicts {market_analysis['our_probability']:.0%} chance vs market's {market_analysis['market_prob_yes']:.0%}. Negative expected value suggests betting NO."
        else:
            recommendation = "NO BET"
            reasoning = f"Insufficient edge (EV: {ev:.3f}) or low confidence ({confidence:.0%}) to make a clear recommendation."
        
        return {
            'recommendation': recommendation,
            'confidence': confidence,
            'expected_value': ev,
            'reasoning': reasoning,
            'analysis': analysis,
            'market_analysis': market_analysis
        }
    
    def analyze_weather_market(self, location: dict, forecast_hours: int = 24, 
                              market_query: str = None) -> dict:
        """
        Main analysis pipeline: get weather data, analyze it, get market data, make recommendation.
        """
        # Step 1: Get weather data
        weather_data = self.get_weather_data(location, forecast_hours)
        
        # Step 2: Analyze weather data
        analysis = self.analyze_weather_data(weather_data)
        
        # Step 3: Determine what weather event to analyze based on market query
        event_type = "temperature_exceeds"  # default
        threshold = None
        comparison = "above"
        
        if market_query:
            query_lower = market_query.lower()
            if "precipitation" in query_lower or "rain" in query_lower:
                event_type = "precipitation"
            elif "below freezing" in query_lower or "freezing" in query_lower:
                event_type = "temperature_below_freezing"
                comparison = "below"
                threshold = 32  # Freezing point in Fahrenheit
            elif "exceed" in query_lower or "above" in query_lower or "over" in query_lower:
                event_type = "temperature_exceeds"
                comparison = "above"
                # Extract temperature if mentioned (simplified)
                import re
                temp_match = re.search(r'(\d+)\s*°?f?', query_lower)
                if temp_match:
                    threshold = float(temp_match.group(1))
                else:
                    threshold = 85  # Default threshold
            elif "below" in query_lower or "under" in query_lower:
                event_type = "temperature_exceeds"
                comparison = "below"
                # Extract temperature if mentioned
                import re
                temp_match = re.search(r'(\d+)\s*°?f?', query_lower)
                if temp_match:
                    threshold = float(temp_match.group(1))
                else:
                    threshold = 32  # Default to freezing
        
        # If no specific threshold from query, use a default based on analysis
        if threshold is None and event_type == "temperature_exceeds":
            # Use historical average + 1 standard deviation as threshold
            threshold = analysis['historical_average'] + 2.0
            comparison = "above"
        
        # Step 4: Calculate our probability for the event
        our_prob = self.calculate_event_probability(analysis, event_type, threshold, comparison)
        
        # Step 5: Get Polymarket data
        polymarket_data = self.get_polymarket_data(market_query or "")
        
        # Step 6: Analyze market
        market_analysis = self.analyze_market(polymarket_data, our_prob)
        
        # Step 7: Make recommendation
        recommendation = self.make_recommendation(analysis, market_analysis)
        
        # Add event details to recommendation
        recommendation['event_analyzed'] = {
            'type': event_type,
            'threshold': threshold,
            'comparison': comparison,
            'our_probability': our_prob
        }
        
        return recommendation
    
    def print_recommendation(self, result: dict):
        """Print a formatted recommendation to the console."""
        print("=" * 60)
        print("WEATHER PREDICTION AGENT FOR POLYMARKET")
        print("=" * 60)
        print(f"Location: {result['analysis']['location']}")
        print(f"Analysis Time: {result['analysis'].get('timestamp', 'N/A')}")
        if 'event_analyzed' in result:
            event = result['event_analyzed']
            print(f"Event: {event['type']} {event['comparison']} {event['threshold']}°F")
            print(f"Our Probability: {event['our_probability']:.0%}")
        print("-" * 60)
        print("WEATHER ANALYSIS:")
        print(f"  Current Temperature: {result['analysis']['current_temperature']}°F")
        print(f"  Forecast High: {result['analysis']['forecast_max_temp']}°F")
        print(f"  Forecast Low: {result['analysis']['forecast_min_temp']}°F")
        print(f"  Avg Temperature: {result['analysis']['avg_temperature']:.1f}°F")
        print(f"  Historical Average: {result['analysis']['historical_average']:.1f}°F")
        print(f"  Temperature Anomaly: {result['analysis']['temperature_anomaly']:+.1f}°F")
        print(f"  Max Precipitation Probability: {result['analysis']['max_precipitation_prob']:.0%}")
        print(f"  Dominant Weather: {result['analysis']['dominant_weather']}")
        print("-" * 60)
        if 'market_analysis' in result and 'error' not in result['market_analysis']:
            ma = result['market_analysis']
            print("MARKET ANALYSIS:")
            print(f"  Market Question: {ma['market_question']}")
            print(f"  Market Probability (Yes): {ma['market_prob_yes']:.0%}")
            print(f"  Our Probability (Yes): {ma['our_probability']:.0%}")
            print(f"  Probability Difference: {ma['probability_difference']:+.3f}")
            print(f"  Expected Value: {ma['expected_value']:+.3f}")
            print(f"  Market Volume: ${ma['market_volume']}")
            print(f"  Market Liquidity: ${ma['market_liquidity']}")
        print("-" * 60)
        print("RECOMMENDATION:")
        rec = result
        print(f"  Decision: {rec['recommendation']}")
        print(f"  Confidence: {rec['confidence']*100:.0f}%")
        print(f"  Expected Value: {rec['expected_value']:+.3f}")
        print(f"  Reasoning: {rec['reasoning']}")
        
        if rec['recommendation'] in ['YES', 'NO']:
            action = "Consider betting YES" if rec['recommendation'] == 'YES' else "Consider betting NO"
            print(f"  Suggested Action: {action}")
        else:
            print(f"  Suggested Action: Do not place a bet")
        
        print("=" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description='Weather Prediction AI Agent for Polymarket')
    parser.add_argument('--location', type=str, default='New York, US',
                        help='Location for weather analysis (city, country)')
    parser.add_argument('--hours', type=int, default=24,
                        help='Forecast hours to analyze')
    parser.add_argument('--market-query', type=str, default=None,
                        help='Specific Polymarket query to analyze')
    parser.add_argument('--config', type=str, default='config.yaml',
                        help='Path to configuration file')
    parser.add_argument('--quiet', action='store_true',
                        help='Suppress verbose output')
    
    args = parser.parse_args()
    
    if args.quiet:
        logging.getLogger().setLevel(logging.WARNING)
    
    # Predefined locations for easy lookup
    locations_db = {
        'new york, us': {'name': 'New York, US', 'lat': 40.7128, 'lon': -74.0060},
        'london, uk': {'name': 'London, UK', 'lat': 51.5074, 'lon': -0.1278},
        'tokyo, jp': {'name': 'Tokyo, JP', 'lat': 35.6762, 'lon': 139.6503},
        'sydney, au': {'name': 'Sydney, AU', 'lat': -33.8688, 'lon': 151.2093},
        'paris, fr': {'name': 'Paris, FR', 'lat': 48.8566, 'lon': 2.3522},
        'berlin, de': {'name': 'Berlin, DE', 'lat': 52.5200, 'lon': 13.4050},
        'mumbai, in': {'name': 'Mumbai, IN', 'lat': 19.0760, 'lon': 72.8777},
        'sao paulo, br': {'name': 'São Paulo, BR', 'lat': -23.5505, 'lon': -46.6333}
    }
    
    # Get location coordinates
    location_key = args.location.lower()
    if location_key in locations_db:
        location = locations_db[location_key]
    else:
        # For simplicity, use New York as default if not found
        # In a real implementation, you'd use a geocoding API
        location = locations_db['new york, us']
        location['name'] = args.location
        logger.warning(f"Location '{args.location}' not found in database. Using New York coordinates.")
    
    # Initialize agent
    agent = WeatherPolymarketAgent(args.config)
    
    # Run analysis
    result = agent.analyze_weather_market(
        location=location,
        forecast_hours=args.hours,
        market_query=args.market_query
    )
    
    # Output results
    if not args.quiet:
        agent.print_recommendation(result)
    
    # Also output as JSON for programmatic use
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()