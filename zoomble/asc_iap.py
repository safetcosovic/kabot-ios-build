# Creates the ZOOMBLE in-app purchases in App Store Connect (owner approved on 2 Dec 2026:
# "Remove ads" 3.99 EUR, "VIP" 6.99 EUR, both non-consumable). Idempotent: existing products are left alone,
# missing parts (localizations, price, availability) are added. Nothing is submitted for review.
# Prints only HTTP status codes and non-personal info (this repo is public).
import os, re, time, json, jwt, urllib.request, urllib.error

APP = '6834303301'
BASE = 'DEU'   # prices are set in euros; Apple derives the other countries
PRODUCTS = [
    {'id': 'zoomble_no_ads', 'ref': 'Remove Ads', 'price': '3.99',
     'note': 'Non-consumable. Removes the banner and the ads shown between races; optional reward videos stay. Buy: Customize > GEMS > REMOVE ADS. Restore: Settings > RESTORE.',
     'loc': {'en-US': ('Remove Ads', 'No ads between races and no banner.'),
             'pt-BR': ('Remover anúncios', 'Sem anúncios entre corridas e sem banner.'),
             'es-MX': ('Quitar anuncios', 'Sin anuncios entre carreras ni banner.'),
             'id': ('Hapus Iklan', 'Tanpa iklan antar balapan, tanpa banner.'),
             'tr': ('Reklamları Kaldır', 'Yarışlar arasında reklam ve banner yok.')}},
    {'id': 'zoomble_vip', 'ref': 'VIP Pass', 'price': '6.99',
     'note': 'Non-consumable VIP pass: VIP cosmetic items (looks only, no gameplay advantage), friends rooms for up to 13 players and no ads. Not offered in the game yet.',
     'loc': {'en-US': ('VIP Pass', 'VIP looks, rooms for 13 players, no ads.'),
             'pt-BR': ('Passe VIP', 'Visual VIP, salas de 13, sem anúncios.'),
             'es-MX': ('Pase VIP', 'Estilo VIP, salas de 13, sin anuncios.'),
             'id': ('Pass VIP', 'Tampilan VIP, room 13 pemain, tanpa iklan.'),
             'tr': ('VIP Pass', 'VIP görünüm, 13 kişilik oda, reklamsız.')}},
]
EXCLUDED = {'CHN', 'VNM'}   # same as the app's availability (China mainland and Vietnam excluded on 28 Nov)

kid = re.sub('[^A-Z0-9]', '', os.environ.get('ASC_KEY_ID', ''))
if len(kid) != 10: kid = '4UJ35AQA52'
iss = re.sub('[^0-9a-f-]', '', os.environ.get('ASC_ISSUER_ID', '').lower())
if len(iss) != 36: iss = '31319e07-4ccb-43a4-9397-f6b6cacdf22a'
key = '\n'.join(l.strip() for l in os.environ['ASC_KEY_P8'].replace('\r', '').lstrip('﻿').split('\n') if l.strip())
TOK = jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid, 'typ': 'JWT'})

def call(method, path, body=None):
    url = path if path.startswith('http') else 'https://api.appstoreconnect.apple.com' + path
    req = urllib.request.Request(url, method=method, headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'}, data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        txt = e.read().decode('utf8', 'replace')
        try:
            txt = ' | '.join((x.get('code', '') + ': ' + x.get('detail', '')[:300]) for x in json.loads(txt).get('errors', []))
        except Exception:
            txt = txt[:400]
        return e.code, txt

def log(*a): print(*a, flush=True)

def get_all(path):
    out = []
    while path:
        s, d = call('GET', path)
        if s != 200: log('GET', path[:80], s, d); return out
        out += d.get('data', [])
        path = d.get('links', {}).get('next')
    return out

# territories for availability
terr = [t['id'] for t in get_all('/v1/territories?limit=200')]
avail = [t for t in terr if t not in EXCLUDED]
log('territories', len(terr), 'available', len(avail))

existing = {x['attributes']['productId']: x for x in get_all(f'/v1/apps/{APP}/inAppPurchasesV2?limit=200')}
log('existing products', sorted(existing))

for P in PRODUCTS:
    log('\n=====', P['id'])
    if P['id'] in existing:
        iap = existing[P['id']]
        log('exists', iap['id'], iap['attributes'].get('state'))
    else:
        s, d = call('POST', '/v2/inAppPurchases', {'data': {'type': 'inAppPurchases', 'attributes': {
            'name': P['ref'], 'productId': P['id'], 'inAppPurchaseType': 'NON_CONSUMABLE', 'reviewNote': P['note'], 'familySharable': False},
            'relationships': {'app': {'data': {'type': 'apps', 'id': APP}}}}})
        log('create', s, d if s >= 300 else d['data']['attributes'].get('state'))
        if s >= 300: continue
        iap = d['data']
    iid = iap['id']

    # localizations
    have = {x['attributes']['locale']: x for x in get_all(f'/v2/inAppPurchases/{iid}/inAppPurchaseLocalizations?limit=50')}
    for loc, (name, desc) in P['loc'].items():
        if loc in have:
            log('loc', loc, 'exists'); continue
        s, d = call('POST', '/v1/inAppPurchaseLocalizations', {'data': {'type': 'inAppPurchaseLocalizations', 'attributes': {'locale': loc, 'name': name, 'description': desc},
            'relationships': {'inAppPurchaseV2': {'data': {'type': 'inAppPurchases', 'id': iid}}}}})
        log('loc', loc, s, d if s >= 300 else '')

    # price (only if no price schedule with manual prices yet)
    s, d = call('GET', f'/v2/inAppPurchases/{iid}/iapPriceSchedule?include=manualPrices,baseTerritory')
    has_price = s == 200 and len(d.get('data', {}).get('relationships', {}).get('manualPrices', {}).get('data', []) or []) > 0
    if has_price:
        log('price exists')
    else:
        pts = get_all(f'/v2/inAppPurchases/{iid}/pricePoints?filter[territory]={BASE}&limit=200')
        pp = [x for x in pts if x['attributes'].get('customerPrice') == P['price']]
        log('price points', len(pts), 'match', len(pp))
        if pp:
            s, d = call('POST', '/v1/inAppPurchasePriceSchedules', {
                'data': {'type': 'inAppPurchasePriceSchedules', 'relationships': {
                    'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': iid}},
                    'baseTerritory': {'data': {'type': 'territories', 'id': BASE}},
                    'manualPrices': {'data': [{'type': 'inAppPurchasePrices', 'id': '${price1}'}]}}},
                'included': [{'type': 'inAppPurchasePrices', 'id': '${price1}', 'attributes': {'startDate': None},
                              'relationships': {'inAppPurchasePricePoint': {'data': {'type': 'inAppPurchasePricePoints', 'id': pp[0]['id']}}}}]})
            log('price', BASE, P['price'], s, d if s >= 300 else '')

    # availability
    s, d = call('GET', f'/v2/inAppPurchases/{iid}/inAppPurchaseAvailability')
    if s == 200 and d.get('data'):
        log('availability exists')
    else:
        s, d = call('POST', '/v1/inAppPurchaseAvailabilities', {'data': {'type': 'inAppPurchaseAvailabilities', 'attributes': {'availableInNewTerritories': True},
            'relationships': {'inAppPurchase': {'data': {'type': 'inAppPurchases', 'id': iid}},
                              'availableTerritories': {'data': [{'type': 'territories', 'id': t} for t in avail]}}}})
        log('availability', len(avail), s, d if s >= 300 else '')

    s, d = call('GET', f'/v2/inAppPurchases/{iid}')
    if s == 200: log('state now', d['data']['attributes'].get('state'))
print('DONE')
