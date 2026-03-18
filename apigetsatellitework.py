import requests
import os

def download_satellite_data():
    # API Links for different groups
    groups = {
        "starlink": "https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=tle",
        "gps": "https://celestrak.org/NORAD/elements/gp.php?GROUP=gps-ops&FORMAT=tle",
        "isro": "https://celestrak.org/NORAD/elements/gp.php?GROUP=resource&FORMAT=tle"
    }
    
    headers = {'User-Agent': 'Mozilla/5.0'}

    for name, url in groups.items():
        print(f"Attempting to download {name} data...")
        try:
            response = requests.get(url, headers=headers, timeout=15)
            # Check if we got TLE data and not an HTML error page
            if response.status_code == 200 and not response.text.strip().startswith("<!DOCTYPE"):
                # Explicitly use utf-8 to avoid encoding issues on Windows
                with open(f"{name}_data.txt", "w", encoding='utf-8') as f:
                    f.write(response.text)
                print(f"SUCCESS: Saved {name}_data.txt")
            else:
                print(f"FAILED: {name} was blocked or returned invalid data.")
        except Exception as e:
            # We use standard strings here to avoid UnicodeEncodeError
            print(f"ERROR downloading {name}: {str(e)}")

if __name__ == "__main__":
    download_satellite_data()