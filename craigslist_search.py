import os
import smtplib
import re
import requests
from bs4 import BeautifulSoup
from email.mime.text import MIMEText

# --- Configuration ---
CRAIGSLIST_URL = 'https://sfbay.craigslist.org/d/apartments-housing-for-rent/search/apa?br=3&max_br=5'
ROUTES_API_URL = 'https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix'
DESTINATION = 'Google 1225 Crossman, 1225 Crossman Ave, Sunnyvale, CA 94089'
MAX_COMMUTE_TIME = 2700  # 45 minutes in seconds
MAX_PRICE_PER_ROOM = 2400
EMAIL_ADDRESS = 'rohanibajpai@gmail.com'
EMAIL_PASSWORD = os.environ.get('EMAIL_PASSWORD') # Get email password from environment variable
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT = 587

def get_listings():
    """Gets listings from Craigslist."""
    try:
        response = requests.get(CRAIGSLIST_URL)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        return soup.find_all('li', class_='cl-static-search-result')
    except requests.exceptions.RequestException as e:
        print(f"Error fetching Craigslist data: {e}")
        return []

def get_commute_time(origin):
    """Gets commute time from Google Maps Routes API."""
    api_key = os.environ.get('GOOGLE_MAPS_API_KEY')
    if not api_key:
        return None

    headers = {
        'Content-Type': 'application/json',
        'X-Goog-Api-Key': api_key,
        'X-Goog-FieldMask': 'originIndex,destinationIndex,duration,distanceMeters,status'
    }
    payload = {
        "origins": [
            {
                "waypoint": {
                    "address": origin
                }
            }
        ],
        "destinations": [
            {
                "waypoint": {
                    "address": DESTINATION
                }
            }
        ],
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE"
    }
    try:
        response = requests.post(ROUTES_API_URL, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        if data and isinstance(data, list) and 'duration' in data[0]:
            # duration is in seconds, i.e. "3.000s"
            return int(float(data[0]['duration'][:-1]))
        else:
            print(f"Error from Routes API: {data}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"Error fetching commute time: {e}")
    except (KeyError, IndexError, TypeError) as e:
        print(f"Error parsing commute time data: {e}")
    return None

def send_email(subject, body):
    """Sends an email."""
    if not EMAIL_PASSWORD:
        return

    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = EMAIL_ADDRESS
    msg['To'] = EMAIL_ADDRESS

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.sendmail(EMAIL_ADDRESS, [EMAIL_ADDRESS], msg.as_string())
            print(f"Email sent: {subject}")
    except smtplib.SMTPException as e:
        print(f"Error sending email: {e}")

def main():
    """Main function to run the search."""
    if not os.environ.get('GOOGLE_MAPS_API_KEY'):
        print("GOOGLE_MAPS_API_KEY environment variable not set. Commute time checks will be skipped.")
    if not os.environ.get('EMAIL_PASSWORD'):
        print("EMAIL_PASSWORD environment variable not set. Emails will not be sent.")

    listings = get_listings()
    for i, listing in enumerate(listings):
        print(f"--- Processing listing {i+1} ---")
        try:
            price_str = listing.find('div', class_='price').text.strip().lstrip('$')
            price = int(price_str.replace(',', ''))
            title = listing.find('div', class_='title').text
            location_element = listing.find('div', class_='location')
            location = location_element.text.strip() if location_element else "N/A"
            meta_element = listing.find('div', class_='meta')
            meta_text = meta_element.text.strip() if meta_element else ""
            
            print(f"Title: {title}")
            print(f"Price: {price}")
            print(f"Location: {location}")
            print(f"Meta: {meta_text}")

            bedrooms = 1  # Default to 1 bedroom
            if meta_text:
                match = re.search(r'(\d+)\s*(br|bd)', meta_text.lower())
                if match:
                    bedrooms = int(match.group(1))

            print(f"Bedrooms: {bedrooms}")

            link = listing.find('a')['href']

            price_per_room = price / bedrooms
            print(f"Price per room: {price_per_room}")

            if price_per_room <= MAX_PRICE_PER_ROOM:
                print("Price per room is within limit.")
                commute_time = get_commute_time(location)
                print(f"Commute time: {commute_time}")
                if commute_time and commute_time <= MAX_COMMUTE_TIME:
                    print("Commute time is within limit.")
                    subject = f"New Apartment Listing: {title}"
                    body = f"""
                    Hi Rohan,

                    I found a new apartment that matches your criteria:

                    - Title: {title}
                    - Price: ${price}
                    - Bedrooms: {bedrooms}
                    - Price per room: ${price / bedrooms:.2f}
                    - Location: {location}
                    - Commute time to Google Sunnyvale: {commute_time / 60:.0f} minutes

                    Link: {link}

                    Best,
                    Your Apartment Finder
                    """
                    send_email(subject, body)
                else:
                    print("Skipping listing due to commute time.")
            else:
                print("Skipping listing due to price per room.")
        except (AttributeError, ValueError, ZeroDivisionError) as e:
            print(f"Skipping listing due to error: {e}")
            pass

if __name__ == '__main__':
    main()