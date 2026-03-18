import requests
import json
import os
import time

class CelesTrakClient:
    def __init__(self, cache_file="sat_cache.json", cache_expiry=43200):
        """
        :param cache_file: Local filename to store data.
        :param cache_expiry: Time in seconds before refreshing (43200s = 12 hours).
        """
        self.base_url = "https://celestrak.org/NORAD/elements/gp.php"
        self.cache_file = cache_file
        self.cache_expiry = cache_expiry
        self.cache = self._load_cache()

    def _load_cache(self):
        if os.path.exists(self.cache_file):
            with open(self.cache_file, 'r') as f:
                return json.load(f)
        return {}

    def _save_cache(self):
        with open(self.cache_file, 'w') as f:
            json.dump(self.cache, f, indent=4)

    def get_gp_data(self, catalog_number):
        """Fetches data for a specific NORAD Catalog Number."""
        now = time.time()
        cat_id = str(catalog_number)

        # Check if we have valid, non-expired data in cache
        if cat_id in self.cache:
            last_updated = self.cache[cat_id].get('timestamp', 0)
            if (now - last_updated) < self.cache_expiry:
                print(f"--- Loading Satellite {cat_id} from Local Cache ---")
                return self.cache[cat_id]['data']

        # If not in cache or expired, make the API request
        print(f"--- Requesting API for Satellite {cat_id} ---")
        params = {
            'CATNR': cat_id,
            'FORMAT': 'JSON'
        }
        
        try:
            response = requests.get(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()

            # Update cache
            self.cache[cat_id] = {
                'timestamp': now,
                'data': data
            }
            self._save_cache()
            return data

        except requests.exceptions.RequestException as e:
            print(f"Error fetching data: {e}")
            # If API fails, try to return stale cache as a backup
            return self.cache.get(cat_id, {}).get('data', None)

# --- Usage Example ---
client = CelesTrakClient()

# First run: This will hit the API
iss_data = client.get_gp_data(25544) # ISS Catalog Number

# Second run (immediate): This will load from the local JSON file
iss_data_again = client.get_gp_data(25544)