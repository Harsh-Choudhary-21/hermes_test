---
name: weather-polymarket-ai-agent
description: A comprehensive AI agent that analyzes weather and climate data to provide yes/no investment recommendations for Polymarket weather markets. Uses Apify for web scraping, n8n for workflow automation, and Python for data analysis and decision making.
category: mlops
---

# Weather Prediction AI Agent for Polymarket

## Description
A comprehensive AI agent that analyzes weather and climate data to provide yes/no investment recommendations for Polymarket weather markets. Uses Apify for web scraping, n8n for workflow automation, and Python for data analysis and decision making.

## Features
- Collects comprehensive weather data (temperature, precipitation, humidity, wind, pressure, etc.)
- Analyzes historical climate patterns and trends
- Queries Polymarket for relevant weather markets
- Compares weather predictions with market odds
- Provides clear yes/no investment recommendations with confidence scores
- Fully automated via n8n workflows
- Built with Python for flexibility and extensibility

## Architecture Overview
```
[Apify Weather Scrapers] --> [n8n Workflow] --> [Python Analysis Engine] --> [Polymarket Market Data] 
                           [Historical Climate Data] --> [Decision Engine] --> [Yes/No Recommendation]
```

## Prerequisites
- Python 3.7+
- Apify account (for web scraping)
- n8n instance (self-hosted or cloud)
- Polymarket API access (public endpoints)
- Optional: Weather API keys (OpenWeatherMap, WeatherAPI, etc.) for enhanced data

## Installation
```bash
pip install requests pandas numpy python-dotenv schedule
```

For n8n: Follow installation guide at https://docs.n8n.io/

## Configuration
1. Create `.env` file with your API keys:
   ```
   APIFY_TOKEN=your_apify_token_here
   OPENWEATHER_API_KEY=your_openweather_key (optional)
   WEATHERAPI_KEY=your_weatherapi_key (optional)
   ```

2. Configure n8n workflow (see `n8n-workflow.json` below)

3. Configure Python settings in `config.yaml`

## Components

### 1. Data Collection Layer (Apify + n8n)
- **Apify Actors**: Scrape weather data from multiple sources:
  - OpenWeatherMap, WeatherAPI, Weather.com, AccuWeather
  - NOAA, Weather.gov for official data
  - Climate data sources (NOAA Climate Data Online, etc.)
  - Polymarket weather markets

- **n8n Workflow**: Orchestrates data collection:
  - Trigger: Cron schedule (e.g., every hour)
  - Apify actors: Fetch current weather, forecasts, historical data
  - HTTP requests: Polymarket API for market data
  - Data aggregation and formatting
  - Trigger Python analysis script

### 2. Python Analysis Engine (`weather_polymarket_agent.py`)
- Fetches aggregated data from n8n webhook or direct API calls
- Analyzes multiple weather parameters:
  - Temperature (current, forecast, historical averages)
  - Precipitation probability and amounts
  - Humidity levels
  - Wind speed and direction
  - Atmospheric pressure
  - Cloud cover
  - UV index
  - Severe weather indicators
- Compares forecasts with historical norms
- Analyzes Polymarket market odds vs. predicted probabilities
- Generates confidence scores

### 3. Decision Engine
Outputs clear YES/NO recommendation with:
- Confidence score (0-100%)
- Reasoning summary
- Key factors influencing decision
- Suggested stake sizing (optional)

## File Structure
```
weather-polymarket-agent/
├── weather_polymarket_agent.py     # Main analysis script
├── config.yaml                     # Configuration file
├── n8n-workflow.json               # n8n workflow definition
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variables template
└── README.md                       # This file
```

## Configuration (`config.yaml`)
```yaml
# Default locations for analysis
default_locations:
  - name: "New York, US"
    lat: 40.7128
    lon: -74.0060
  - name: "London, UK"
    lat: 51.5074
    lon: -0.1278

# Analysis parameters
analysis:
  forecast_hours: 24          # Hours ahead to forecast
  climate_normal_years: 30    # Years for climate normals
  confidence_threshold: 0.6   # Minimum confidence for recommendation

# Polymarket market types of interest
polymarket_markets:
  - "Will temperature exceed X°F in [city] on [date]?"
  - "Will there be precipitation in [city] on [date]?"
  - "Will temperature be below freezing in [city] on [date]?"

# Thresholds for analysis
thresholds:
  temperature_variance_threshold: 5.0    # Degrees from normal
  precipitation_probability_threshold: 0.3
  extreme_wind_threshold: 25             # mph
```

## Usage

### Method 1: n8n Automation (Recommended)
1. Import `n8n-workflow.json` into your n8n instance
2. Configure Apify actor credentials in n8n
3. Set up webhook to trigger Python script
4. Configure cron trigger (e.g., every 3 hours)
5. Activate workflow

### Method 2: Direct Python Execution
```bash
python weather_polymarket_agent.py --location "New York, US" --hours 24
```

### Method 3: API Endpoint (via n8n webhook)
POST to your n8n webhook URL with JSON:
```json
{
  "location": "New York, US",
  "forecast_hours": 24,
  "market_query": "Will temperature exceed 85°F in New York today?"
}
```

## Data Sources
### Weather Data (via Apify)
- Current conditions: Temperature, humidity, pressure, wind, precipitation
- Forecasts: Hourly and daily forecasts
- Historical: Recent observations for anomaly detection
- Climate normals: 30-year averages for anomaly detection

### Polymarket Data
- Active weather-related markets
- Current prices (implied probabilities)
- Volume and liquidity info
- Historical price data

### Analysis Components
1. **Anomaly Detection**: Compare forecasts to historical norms
2. **Trend Analysis**: Temperature/pressure trends
3. **Ensemble Forecasting**: Combine multiple data sources
4. **Market Analysis**: Compare model probability vs. market price
5. **Risk Assessment**: Consider uncertainty and volatility

## Decision Logic
The agent evaluates:
1. **Prediction Confidence**: How confident are we in our weather forecast?
2. **Market Discrepancy**: How much does our probability differ from market price?
3. **Expected Value**: (Our probability - Market price) × Potential payout
4. **Risk Assessment**: Volatility, uncertainty, liquidity
5. **Recommendation**: 
   - YES if expected value > threshold AND confidence > minimum
   - NO if expected value < -threshold OR confidence < minimum
   - NO BET (hold) otherwise

## Example Output
```
=== Weather Prediction Agent for Polymarket ===
Location: New York, US
Analysis Time: 2026-07-04 14:30:00
Market Query: Will temperature exceed 90°F in New York today?

=== Weather Analysis ===
Current Temp: 84°F
Forecast Max: 92°F (vs 88°F normal)
Precipitation Prob: 10%
Humidity: 65%
Wind: 8 mph SW
Pressure: 30.12 in (rising)
Climate Anomaly: +4°F above normal

=== Market Analysis ===
Market Price: $0.65 (65% implied probability)
Our Probability: 78%
Expected Value: +0.13 per $1 invested

=== RECOMMENDATION ===
YES - Consider investing
Confidence: 78%
Reasoning: Strong warming trend (+4°F above normal), low precipitation chance, rising pressure indicates continued warming. Market undervalues the warming trend.
Suggested stake: Up to 2% of bankroll (Kelly criterion)
```

## n8n Workflow Overview
1. **Cron Trigger** (Every 3 hours)
2. **Apify Actor**: Get current weather & forecast
3. **Apify Actor**: Get historical climate data
4. **HTTP Request**: Polymarket API for weather markets
5. **Function Node**: Aggregate and format data
6. **Webhook**: Call Python analysis script
7. **Function Node**: Format recommendation
8. **Email/Slack/Telegram**: Send alert
9. **Google Sheets/Database**: Log decision for tracking

## Customization
- **Locations**: Modify `config.yaml` or pass via parameters
- **Markets**: Update `polymarket_markets` patterns in config
- **Analysis**: Modify `weather_polymarket_agent.py` for different models
- **Notifications**: Adjust n8n workflow for preferred alert methods
- **Frequency**: Adjust cron timing in n8n

## Disclaimer
This agent provides analysis and recommendations ONLY. It does not place bets or guarantee profits. Users are responsible for their own investment decisions and should conduct independent research. Past performance does not guarantee future results.

## Extending the Agent
- Add more weather parameters (UV index, pollen, air quality)
- Integrate with specialized weather models (GFS, ECMWF)
- Add machine learning models for improved predictions
- Implement portfolio management for multiple bets
- Add backtesting framework to evaluate performance

## Requirements (`requirements.txt`)
```
requests>=2.25.1
pandas>=1.3.0
numpy>=1.21.0
python-dotenv>=0.15.0
schedule>=1.1.0
```

## Environment Variables (`.env.example`)
```
APIFY_TOKEN=your_apify_token_here
OPENWEATHER_API_KEY=your_openweather_key_here
WEATHERAPI_KEY=your_weatherapi_key_here
NOAA_TOKEN=your_noaa_token_here
POLLCACHE_DURATION=300  # Cache Polymarket data for 5 minutes (seconds)
```

## n8n Workflow JSON (`n8n-workflow.json`)
```json
{
  "name": "Weather Polymarket Agent Workflow",
  "nodes": [
    {
      "parameters": {
        "triggerTimes": [
          {
            "mode": "everyHours",
            "value": 3
          }
        ]
      },
      "name": "Cron Trigger",
      "type": "n8n-nodes-base.cron",
      "typeVersion": 1,
      "position": [
        250,
        100
      ]
    },
    {
      "parameters": {
        "operation": "run",
        "actorId": "apify/weather-scraper",
        "runInput": {
          "location": "{{ $json.location }}",
          "forecastHours": 24
        }
      },
      "name": "Get Weather Data",
      "type": "n8n-nodes-base.apify",
      "typeVersion": 1,
      "position": [
        650,
        100
      ]
    },
    {
      "parameters": {
        "operation": "run",
        "actorId": "apify/polymarket-scraper",
        "runInput": {
          "query": "weather temperature precipitation"
        }
      },
      "name": "Get Polymarket Data",
      "type": "n8n-nodes-base.apify",
      "typeVersion": 1,
      "position": [
        650,
        300
      ]
    },
    {
      "parameters": {
        "functionCode": "return [{\n  ...$json[0],\n  weatherData: $json[0],\n  polymarketData: $json[1]\n}];"
      },
      "name": "Combine Data",
      "type": "n8n-nodes-base.function",
      "typeVersion": 1,
      "position": [
        950,
        200
      ]
    },
    {
      "parameters": {
        "url": "http://your-webhook-url.com/analyze",
        "method": "POST",
        "jsonParameters": true,
        "options": {}
      },
      "name": "Call Analysis API",
      "type": "n8n-nodes-base.httpRequest",
      "typeVersion": 2,
      "position": [
        1250,
        200
      ]
    },
    {
      "parameters": {
        "functionCode": "const recommendation = $json[0];\nreturn [{\n  json: {\n    recommendation: recommendation.recommendation,\n    confidence: recommendation.confidence,\n    reasoning: recommendation.reasoning,\n    timestamp: new Date().toISOString(),\n    location: $json[0].location\n  }\n}];"
      },
      "name": "Format Recommendation",
      "type": "n8n-nodes-base.function",
      "typeVersion": 1,
      "position": [
        1550,
        200
      ]
    }
  ],
  "connections": {
    "Cron Trigger": {
      "main": [
        [
          {
            "node": "Get Weather Data",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Get Weather Data": {
      "main": [
        [
          {
            "node": "Get Polymarket Data",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Get Polymarket Data": {
      "main": [
        [
          {
            "node": "Combine Data",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Combine Data": {
      "main": [
        [
          {
            "node": "Call Analysis API",
            "type": "main",
            "index": 0
          }
        ]
      ]
    },
    "Call Analysis API": {
      "main": [
        [
          {
            "node": "Format Recommendation",
            "type": "main",
            "index": 0
          }
        ]
      ]
    }
  },
  "active": false,
  "settings": {},
  "id": "1"
}
```

## Example Usage

### Via n8n (Recommended)
1. Import the workflow
2. Configure Apify actor IDs for your weather scrapers
3. Set webhook URL to your deployed Python API or n8n webhook that calls the script
4. Activate the workflow
5. Monitor results via email/Slack/etc.

### Direct Usage
```bash
# Basic usage
python weather_polymarket_agent.py --location "New York, US" --hours 24

# Specify market query
python weather_polymarket_agent.py --location "London, UK" --hours 12 --market-query "Will it rain in London tomorrow?"

# Get specific probability
python weather_polymarket_agent.py --location "Tokyo, JP" --hours 6 --get-probability
```