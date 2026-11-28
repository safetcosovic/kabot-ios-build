# Replaces the en-US screenshots of the editable ZOOMBLE version with zoomble/shots2/{phone,ipad}/*.png
# (owner approved new screenshots on 28.11.2026). No submission. Prints statuses only.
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
for dtype, folder in (('APP_IPHONE_67', 'phone'), ('APP_IPAD_PRO_3GEN_129', 'ipad')):
    files = sorted(glob.glob(os.path.join(HERE, 'shots2', folder, '*.png')))
    if len(files) < 3: print(' skip', dtype, 'files', len(files)); continue
    sid = sets.get(dtype)
    if not sid:
        s4, d4 = call('POST', '/v1/appScreenshotSets', {'data': {'type': 'appScreenshotSets', 'attributes': {'screenshotDisplayType': dtype}, 'relationships': {'appStoreVersionLocalization': {'data': {'type': 'appStoreVersionLocalizations', 'id': lid}}}}})
        print(' create set', dtype, s4, '' if s4 < 300 else d4)
        if s4 >= 300: continue
        sid = d4['data']['id']
    # upload the new ones first; delete the old ones only if every new one uploaded
    s5, d5 = call('GET', f'/v1/appScreenshotSets/{sid}/appScreenshots')
    old = [o['id'] for o in (d5.get('data', []) if s5 == 200 else [])]
    new_ok = []
    for f in files:
        data = open(f, 'rb').read()
        s6, d6 = call('POST', '/v1/appScreenshots', {'data': {'type': 'appScreenshots', 'attributes': {'fileName': os.path.basename(f), 'fileSize': len(data)}, 'relationships': {'appScreenshotSet': {'data': {'type': 'appScreenshotSets', 'id': sid}}}}})
        if s6 >= 300: print(' reserve', os.path.basename(f), s6, d6); continue
        shot = d6['data']
        for op in shot['attributes']['uploadOperations']:
            req = urllib.request.Request(op['url'], method=op['method'], data=data[op['offset']:op['offset'] + op['length']], headers={h['name']: h['value'] for h in op['requestHeaders']})
            with urllib.request.urlopen(req) as r: pass
        s7, d7 = call('PATCH', f"/v1/appScreenshots/{shot['id']}", {'data': {'type': 'appScreenshots', 'id': shot['id'], 'attributes': {'uploaded': True, 'sourceFileChecksum': hashlib.md5(data).hexdigest()}}})
        print(' upload', dtype, os.path.basename(f), s7, '' if s7 < 300 else d7)
        if s7 < 300: new_ok.append(shot['id'])
    if len(new_ok) == len(files):
        for o in old:
            s8, _ = call('DELETE', f'/v1/appScreenshots/{o}')
            print(' delete old', dtype, s8)
        s9, _ = call('PATCH', f'/v1/appScreenshotSets/{sid}/relationships/appScreenshots', {'data': [{'type': 'appScreenshots', 'id': i} for i in new_ok]})
        print(' order', dtype, s9)
    else:
        print(' NOT deleting old screenshots in', dtype, '- only', len(new_ok), 'of', len(files), 'uploaded')
time.sleep(20)
for dtype, sid in list(sets.items()) + []:
    pass
s, ss = call('GET', f'/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets?include=appScreenshots')
inc = {i['id']: i for i in ss.get('included', [])}
for st in ss.get('data', []):
    ids = [x['id'] for x in st.get('relationships', {}).get('appScreenshots', {}).get('data', [])]
    states = [((inc.get(i, {}).get('attributes', {}).get('assetDeliveryState') or {}).get('state'), inc.get(i, {}).get('attributes', {}).get('fileName')) for i in ids]
    print(' set', st['attributes']['screenshotDisplayType'], len(ids), states)
print('DONE shots')
