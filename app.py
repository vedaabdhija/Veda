from flask import Flask, jsonify, request
from flask_cors import CORS
import datetime
import requests
import re
import statistics
import xarray as xr # New library for advanced data access

# Initialize the Flask application
app = Flask(__name__)
# Enable Cross-Origin Resource Sharing (CORS) to allow the frontend to make requests
CORS(app)

# --- NASA GES DISC OPeNDAP Data Fetching (GPM IMERG) ---
def get_gpm_imerg_data(lat, lon, target_date):
    """
    Fetches high-resolution precipitation data from the GPM IMERG dataset (Version 6)
    via an OPeNDAP server. This is the primary, high-quality data source.
    Requires a .netrc file for authentication.
    """
    if target_date < datetime.datetime(2000, 6, 1):
        return None

    base_url = "https://gpm1.gesdisc.eosdis.nasa.gov/opendap/GPM_L3/GPM_3IMERGD.06"
    # CORRECTED: This dataset uses day-of-year for its directory path, not month.
    url_path = f"{base_url}/{target_date.year}/{target_date.strftime('%j')}"
    filename = f"3B-DAY.MS.MRG.3IMERG.{target_date.strftime('%Y%m%d')}-S000000-E235959.V06.nc4"
    url = f"{url_path}/{filename}"
    
    print(f"Attempting to fetch GPM IMERG data from URL: {url}") # Debug print
    
    try:
        ds = xr.open_dataset(url)
        precip_data = ds['precipitation'].sel(lon=lon, lat=lat, method='nearest')
        precip_value = precip_data.values.item()
        return precip_value if precip_value >= 0 else 0
    except Exception as e:
        print(f"Could not fetch GPM IMERG data for {target_date.strftime('%Y-%m-%d')}. Error: {e}")
        return None

# --- NASA POWER API Data Fetching (for other variables and as a fallback) ---
def get_nasa_power_data(lat, lon, start_date, end_date):
    """
    Fetches historical weather data from the NASA POWER API. This is the fallback source.
    """
    api_url = "https://power.larc.nasa.gov/api/temporal/daily/point"
    params = {
        "start": start_date, "end": end_date, "latitude": lat, "longitude": lon, "community": "RE",
        "parameters": "PRECTOTCORR,T2M,T2M_MAX,RH2M,WS10M_RANGE", # Precip, Temp, Humidity, Wind
        "format": "JSON", "header": "true", "time-standard": "LST"
    }
    try:
        response = requests.get(api_url, params=params)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching NASA POWER data: {e}")
        return None

# --- Main Prediction Logic ---
@app.route('/predict', methods=['GET'])
def predict_weather():
    location_str = request.args.get('location')
    date_str = request.args.get('date')

    if not location_str or not date_str:
        return jsonify({"error": "Location and date are required"}), 400

    coords = re.findall(r'-?\d+\.\d+', location_str)
    if len(coords) < 2:
        return jsonify({"error": "Invalid location format. Please use the map."}), 400
    lat, lon = float(coords[0]), float(coords[1])

    try:
        target_date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return jsonify({"error": "Invalid date format."}), 400

    historical_precip, successful_years = [], []
    historical_max_temps, historical_avg_temps, historical_humidities, historical_winds = [], [], [], []
    
    current_year = datetime.datetime.now().year
    years_to_fetch = list(range(current_year - 20, current_year))
    
    for year in years_to_fetch:
        historical_date = target_date.replace(year=year)
        
        # --- Attempt 1: Fetch High-Resolution Precipitation from GPM IMERG ---
        precip_val = get_gpm_imerg_data(lat, lon, historical_date)
        
        # --- Always fetch other variables (and fallback precip) from POWER API ---
        date_param = f"{year}{target_date.strftime('%m%d')}"
        power_data = get_nasa_power_data(lat, lon, date_param, date_param)

        # --- Fallback Logic ---
        if precip_val is None and power_data and "PRECTOTCORR" in power_data["properties"]["parameter"]:
            print(f"GPM IMERG failed for {year}. Falling back to POWER API for precipitation.")
            precip_val = power_data["properties"]["parameter"]["PRECTOTCORR"].get(date_param, -999)
            if precip_val < 0: precip_val = None # Mark as failed if POWER also has no data

        # --- Data Aggregation ---
        if precip_val is not None and power_data and "T2M" in power_data["properties"]["parameter"]:
            avg_temp = power_data["properties"]["parameter"]["T2M"].get(date_param, -999)
            if avg_temp > -999:
                historical_precip.append(precip_val)
                historical_max_temps.append(power_data["properties"]["parameter"]["T2M_MAX"].get(date_param, -999))
                historical_avg_temps.append(avg_temp)
                historical_humidities.append(power_data["properties"]["parameter"]["RH2M"].get(date_param, -999))
                historical_winds.append(power_data["properties"]["parameter"]["WS10M_RANGE"].get(date_param, -999))
                successful_years.append(year)

    if len(successful_years) < 5:
        return jsonify({"error": "Could not retrieve sufficient historical data. This may be due to location or data availability."}), 500

    # --- Calculations ---
    rainy_days = sum(1 for p in historical_precip if p > 1.0)
    rain_chance = round((rainy_days / len(historical_precip)) * 100) if historical_precip else 0

    snowy_days = sum(1 for p, t in zip(historical_precip, historical_avg_temps) if p > 1.0 and t <= 1.0)
    snow_chance = round((snowy_days / len(historical_avg_temps)) * 100) if historical_avg_temps else 0

    prediction = {
        'rainChance': rain_chance,
        'snowChance': snow_chance,
        'heatIndexC': round(statistics.mean(historical_max_temps), 1) if historical_max_temps else 0,
        'humidity': round(statistics.mean(historical_humidities), 1) if historical_humidities else 0,
        'windSpeedKmh': round(statistics.mean(historical_winds) * 3.6, 1) if historical_winds else 0,
    }

    # --- UPDATED: Package all historical data for frontend charts ---
    chart_data = [
        {
            'year': y,
            'precipitation_mm': p,
            'max_temp_c': t_max,
            'humidity_percent': h,
            'wind_speed_kmh': round(w * 3.6, 1),
            'is_snow_day': 1 if p > 1.0 and t_avg <= 1.0 else 0
        }
        for y, p, t_max, h, w, t_avg in zip(
            successful_years,
            historical_precip,
            historical_max_temps,
            historical_humidities,
            historical_winds,
            historical_avg_temps
        )
    ]

    response_data = {
        'location': f"Lat: {lat}, Lon: {lon}",
        'date': date_str, 'prediction': prediction, 'historicalData': chart_data
    }
    return jsonify(response_data)

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)

