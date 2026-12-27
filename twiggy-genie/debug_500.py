
import json
import httpx

API = "http://127.0.0.1:8000"
AGENT = "http://127.0.0.1:8002"

with open("dataset/intents.json", encoding="utf-8") as f:
    cases = json.load(f)

with httpx.Client(timeout=240) as client:
    for case in cases:
        if case.get("id") not in (12, 23):
            continue

        p = case.get("profile", {})
        city = p.get("city", "Mumbai")

        coords = {
            "Mumbai": (19.0760, 72.8777),
            "Bengaluru": (12.9716, 77.5946),
            "Delhi": (28.6139, 77.2090),
            "Hyderabad": (17.3850, 78.4867),
            "Pune": (18.5204, 73.8567),
            "Chennai": (13.0827, 80.2707),
        }
        lat, lng = coords.get(city, coords["Mumbai"])

        token_response = client.post(
            API + "/api/eval/token",
            json={
                "diet": p.get("diet", "veg"),
                "allergens": p.get("allergens", []),
                "city": city,
                "budget": p.get("budget", 500),
                "delivery_address": "Debug location",
                "latitude": lat,
                "longitude": lng,
            },
        )
        token_response.raise_for_status()
        token = token_response.json()["token"]

        response = client.post(
            AGENT + "/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={"message": case["text"], "history": []},
        )

        print("\nINTENT:", case["id"], case["text"])
        print("HTTP STATUS:", response.status_code)
        print("RESPONSE:", response.text)
