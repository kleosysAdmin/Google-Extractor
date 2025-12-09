import requests

payload = {
    'api_key': 'f274c84207299d963e6af171ac60e463',
    'url': '[https://www.google.com/search?q=saatvik+solar+similar+name+companies+in+json&hl=en]',
    'autoparse': 'true',
    'render': 'true',
    'premium': 'true'
}
# let do a request on https://api.scraperapi.com/',](https://api.scraperapi.com/',) params=payload)
response = requests.get('https://api.scraperapi.com/', params=payload)
print(response.text)