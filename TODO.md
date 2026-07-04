# TODO - Apify integration (opt-in) for weather-polymarket-ai-agent

## Steps
1. Inspect `weather-polymarket-ai-agent/scripts/weather_polymarket_agent.py` for `get_weather_data()` and schema expectations.
2. Add opt-in configuration/env toggle for Apify run-sync dataset items.
3. Implement Apify fetch function (GET dataset items endpoint) with timeout + error handling.
4. Implement mapper to convert Apify dataset item fields into the agent’s expected `forecast` schema.
5. Wire Apify mode into `get_weather_data()` without changing default mock behavior.
6. Add minimal logging to indicate which mode is active.
7. Update `weather-polymarket-ai-agent/references/config.yaml` with optional Apify URL / token placeholders.
8. Run quick local checks (python import/run) to ensure no regression.
9. If Apify URL works for the user, verify mapping quality for real dataset items.


