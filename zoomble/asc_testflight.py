# Makes sure the account holder can install ZOOMBLE from TestFlight:
# internal group "Tim" with access to all builds, the newest build in it, and every team user as internal tester.
# Prints only states/counts and masked emails (public repo).
import os, re, time, json, jwt, urllib.request, urllib.error
APP = '6834303301'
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
def mask(e): 
    e = e or ''; u, _, d = e.partition('@'); return (u[:2] + '***@' + d) if d else '***'
print('\n===== ZOOMBLE TestFlight')
s, bl = call('GET', f'/v1/builds?filter[app]={APP}&sort=-uploadedDate&limit=3&include=buildBetaDetail')
inc = {i['id']: i for i in bl.get('included', [])} if s == 200 else {}
build = None
for b in (bl.get('data', []) if s == 200 else []):
    bd = inc.get((b.get('relationships', {}).get('buildBetaDetail', {}).get('data') or {}).get('id'), {}).get('attributes', {})
    print(' build', b['attributes']['version'], b['attributes']['processingState'], 'internal:', bd.get('internalBuildState'), 'external:', bd.get('externalBuildState'), 'expired:', b['attributes'].get('expired'))
    if build is None and b['attributes']['version'] == '58902052.0.3': build = b
s, gr = call('GET', f'/v1/apps/{APP}/betaGroups?limit=50')
groups = gr.get('data', []) if s == 200 else []
for g in groups:
    a = g['attributes']
    s2, t = call('GET', f"/v1/betaGroups/{g['id']}/betaTesters?limit=50")
    s3, bb = call('GET', f"/v1/betaGroups/{g['id']}/builds?limit=20")
    print(' group', a.get('name'), 'internal' if a.get('isInternalGroup') else 'external', 'allBuilds:', a.get('hasAccessToAllBuilds'), 'testers:', [mask(x['attributes'].get('email')) + ':' + str(x['attributes'].get('state')) for x in (t.get('data', []) if s2 == 200 else [])], 'builds:', [x['attributes']['version'] for x in (bb.get('data', []) if s3 == 200 else [])])
internal = [g for g in groups if g['attributes'].get('isInternalGroup')]
if not internal:
    s4, d4 = call('POST', '/v1/betaGroups', {'data': {'type': 'betaGroups', 'attributes': {'name': 'Tim', 'isInternalGroup': True, 'hasAccessToAllBuilds': True}, 'relationships': {'app': {'data': {'type': 'apps', 'id': APP}}}}})
    print(' create internal group', s4, '' if s4 < 300 else d4)
    if s4 < 300: internal = [d4['data']]
if internal:
    gid = internal[0]['id']
    if build:
        s5, d5 = call('POST', f'/v1/betaGroups/{gid}/relationships/builds', {'data': [{'type': 'builds', 'id': build['id']}]})
        print(' add build to group', s5, '' if s5 < 300 else d5)
    s6, us = call('GET', '/v1/users?limit=50')
    s7, t = call('GET', f'/v1/betaGroups/{gid}/betaTesters?limit=50')
    have = {(x['attributes'].get('email') or '').lower() for x in (t.get('data', []) if s7 == 200 else [])}
    for u in (us.get('data', []) if s6 == 200 else []):
        ua = u['attributes']; em = (ua.get('username') or ua.get('email') or '')
        print(' team user', mask(em), ua.get('roles'))
        if em and em.lower() not in have:
            s8, d8 = call('POST', '/v1/betaTesters', {'data': {'type': 'betaTesters', 'attributes': {'email': em, 'firstName': ua.get('firstName') or 'Safet', 'lastName': ua.get('lastName') or 'Cosovic'}, 'relationships': {'betaGroups': {'data': [{'type': 'betaGroups', 'id': gid}]}}}})
            print(' add tester', mask(em), s8, '' if s8 < 300 else d8)
    s9, t = call('GET', f'/v1/betaGroups/{gid}/betaTesters?limit=50')
    print(' group testers now', [mask(x['attributes'].get('email')) + ':' + str(x['attributes'].get('state')) for x in (t.get('data', []) if s9 == 200 else [])])
print('DONE testflight')
