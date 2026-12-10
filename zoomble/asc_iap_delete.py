# Deletes the ZOOMBLE in-app purchases zoomble_no_ads and zoomble_vip from App Store Connect.
# Owner approved in chat on 10 Dec 2026 ("izbrisi sve sto ima veze sa kupovinom" - the game is ads only).
# They were never submitted for review. Prints only status codes (public repo).
import os, re, time, json, jwt, urllib.request, urllib.error
APP = '6834303301'
TARGET = {'zoomble_no_ads', 'zoomble_vip'}
kid = re.sub('[^A-Z0-9]', '', os.environ.get('ASC_KEY_ID', ''))
if len(kid) != 10: kid = '4UJ35AQA52'
iss = re.sub('[^0-9a-f-]', '', os.environ.get('ASC_ISSUER_ID', '').lower())
if len(iss) != 36: iss = '31319e07-4ccb-43a4-9397-f6b6cacdf22a'
key = '\n'.join(l.strip() for l in os.environ['ASC_KEY_P8'].replace('\r', '').lstrip('﻿').split('\n') if l.strip())
TOK = jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid, 'typ': 'JWT'})
def call(method, path):
    req = urllib.request.Request('https://api.appstoreconnect.apple.com' + path, method=method, headers={'Authorization': 'Bearer ' + TOK})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read(); return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        txt = e.read().decode('utf8', 'replace')
        try: txt = ' | '.join((x.get('code', '') + ': ' + x.get('detail', '')[:300]) for x in json.loads(txt).get('errors', []))
        except Exception: txt = txt[:400]
        return e.code, txt
s, d = call('GET', f'/v1/apps/{APP}/inAppPurchasesV2?limit=200')
items = d.get('data', []) if s == 200 else []
print('list', s, [(x['attributes']['productId'], x['attributes'].get('state')) for x in items])
for x in items:
    if x['attributes']['productId'] in TARGET:
        s2, d2 = call('DELETE', f"/v2/inAppPurchases/{x['id']}")
        print('delete', x['attributes']['productId'], s2, d2 if s2 >= 300 else 'OK')
s, d = call('GET', f'/v1/apps/{APP}/inAppPurchasesV2?limit=200')
print('after', s, [x['attributes']['productId'] for x in d.get('data', [])] if s == 200 else d)
print('DONE')
