import requests

response = requests.get(
    "https://api.edenai.run/v3/info"
)

feature = response.json()
print(feature)