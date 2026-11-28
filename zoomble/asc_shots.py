# Replaces the en-US screenshots of the editable ZOOMBLE version with zoomble/shots2/{phone,ipad}/*.png
# (owner approved new screenshots on 28.11.2026). No submission. Prints statuses only.
# Apple allows max 10 per set, so: keep screenshots whose checksum matches a new file, delete every other one,
# upload the missing new files, then order them like the files.
import os, re, time, json, glob, hashlib, jwt, urllib.request, urllib.error
APP = '6834303301'
HERE = os.path.dirname(os.path.abspath(__file__))
kid = re.sub('[^A-Z0-9]', '', os.environ.get('ASC_KEY_ID', ''))
if len(kid) != 10: kid = '4UJ35AQA52'
iss = re.sub('[^0-9a-f-]', '', os.environ.get('ASC_ISSUER_ID', '').lower())
if len(iss) != 36: iss = '31319e07-4ccb-43a4-9397-f6b6cacdf22a'
key = '\n'.join(l.strip() for l in os.environ['ASC_KEY_P8'].replace('\r', '').lstrip('﻿').split('\n') if l.strip())
TOK = jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid, 'typ': 'JWT'})
def call(method, path, body=None):
    req = urllib.request.Request('https://api.appstoreconnect.apple.com' + path, method=method, headers={'Authorization': 'Bearer ' + TOK, 'Content-Type': 'application/json'}, data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read(); return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        txt = e.read().decode('utf8', 'replace')
        try: txt = ' | '.join((x.get('code', '') + ': ' + x.get('detail', '')[:300]) for x in json.loads(txt).get('errors', []))
        except Exception: txt = txt[:400]
        return e.code, txt
print('\n===== ZOOMBLE screenshots')
s, v = call('GET', f'/v1/apps/{APP}/appStoreVersions?filter[platform]=IOS&limit=5')
ver = [x for x in v.get('data', []) if x['attributes'].get('appStoreState') == 'PREPARE_FOR_SUBMISSION']
if not ver: print(' no editable version', s); raise SystemExit
s, locs = call('GET', f"/v1/appStoreVersions/{ver[0]['id']}/appStoreVersionLocalizations")
loc = [l for l in locs.get('data', []) if l['attributes']['locale'] == 'en-US']
if not loc: print(' no en-US localization'); raise SystemExit
lid = loc[0]['id']
s, ss = call('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets')
sets = {x['attributes']['screenshotDisplayType']: x['id'] for x in (ss.get('data', []) if s == 200 else [])}

def upload(sid, f, data):
    s6, d6 = call('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(data)}, 'relationships': {'appScreenshotSet': {'data': {'type': 'appScreenshotSets', 'id': sid}}}}})
    if s6 >= 300: print(' reserve', os.path.basename(f), s6, d6); return None
    shot = d6['data']
    for op in shot['attributes']['uploadOperations']:
        req = urllib.request.Request(op['url'], method=op['method'], data=data[op['offset']:op['offset'] + op['length']], headers={h['name']: h['value'] for h in op['requestHeaders']})
        with urllib.request.urlopen(req) as r: pass
    s7, d7 = call('PATCH', f"/v1/appScreenshots/{shot['id']}", {'data': {'type': 'appScreenshots', 'id': shot['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(data).hexdigest()}}})
    print(' upload', os.path.basename(f), s7, '' if s7 < 300 else d7)
    return shot['id'] if s7 < 300 else None

for dtype, folder in (('APP_IPHONE_67', 'phone'), ('APP_IPAD_PRO_3GEN_129', 'ipad')):
    files = sorted(glob.glob(os.path.join(HERE, 'shots2', folder, '*.png')))
    if len(files) < 3: print(' skip', dtype, 'files', len(files)); continue
    sid = sets.get(dtype)
    if not sid: print(' no set', dtype); continue
    want = {}
    for f in files:
        data = open(f, 'rb').read(); want[hashlib.md5(data).hexdigest()] = (f, data)
    s5, d5 = call('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots?limit=50')
    have = {}
    for o in (d5.get('data', []) if s5 == 200 else []):
        ck = o['attributes'].get('sourceFileChecksum')
        st = (o['attributes'].get('assetDeliveryState') or {}).get('state')
        if ck in want and ck not in have and st == 'COMPLETE': have[ck] = o['id']
        else:
            s8, _ = call('DELETE', f"/v1/appScreenshots/{o['id']}")
            print(' delete', dtype, o['attributes'].get('fileName'), s8)
    print(' kept new', dtype, len(have), 'of', len(want))
    for ck, (f, data) in want.items():
        if ck not in have:
            i = upload(sid, f, data)
            if i: have[ck] = i
    order = [have[ck] for ck in [hashlib.md5(open(f, 'rb').read()).hexdigest() for f in files] if ck in have]
    s9, d9 = call('PATCH', f'/v1/appScreenshotSets/{sid}/relationships/appScreenshots', {'data': [{'type': 'appScreenshots', 'id': i} for i in order]})
    print(' order', dtype, len(order), s9, '' if s9 < 300 else d9)
time.sleep(25)
s, ss = call('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets?include=appScreenshots')
inc = {i['id']: i for i in ss.get('included', [])}
for st in ss.get('data', []):
    ids = [x['id'] for x in st.get('relationships', {}).get('appScreenshots', {}).get('data', [])]
    states = [((inc.get(i, {}).get('attributes', {}).get('assetDeliveryState') or {}).get('state'), inc.get(i, {}).get('attributes', {}).get('fileName')) for i in ids]
    print(' set', st['attributes']['screenshotDisplayType'], len(ids), states)
print('DONE shots')
