# Read-only: TestFlight crash reports for ZOOMBLE (exception + crashed thread only, no personal data).
import os, re, time, json, jwt, urllib.request, urllib.error
kid = re.sub('[^A-Z0-9]', '', os.environ.get('ASC_KEY_ID', ''))
if len(kid) != 10: kid = '4UJ35AQA52'
iss = re.sub('[^0-9a-f-]', '', os.environ.get('ASC_ISSUER_ID', '').lower())
if len(iss) != 36: iss = '31319e07-4ccb-43a4-9397-f6b6cacdf22a'
key = '\n'.join(l.strip() for l in os.environ['ASC_KEY_P8'].replace('\r', '').lstrip('﻿').split('\n') if l.strip())
TOK = jwt.encode({'iss': iss, 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'}, key, algorithm='ES256', headers={'kid': kid, 'typ': 'JWT'})
def call(path):
    req = urllib.request.Request('https://api.appstoreconnect.apple.com' + path, headers={'Authorization': 'Bearer ' + TOK})
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e: return e.code, e.read()[:300].decode('utf8', 'replace')
APP = '6834303301'
print('\n===== ZOOMBLE TestFlight crashes (read-only)')
s, r = call(f'/v1/apps/{APP}/betaFeedbackCrashSubmissions?limit=10')
if s != 200: print(' crashSubmissions', s, r)
else:
    print(' count', len(r.get('data', [])))
    for x in r.get('data', []):
        at = x['attributes']
        print(' crash', (at.get('createdDate') or '')[:16], at.get('deviceModel'), at.get('osVersion'), 'build', at.get('buildBundleId') or '', 'comment:', (at.get('comment') or '')[:200])
        s2, c = call(f"/v1/betaFeedbackCrashSubmissions/{x['id']}/crashLog")
        if s2 != 200: print('  log', s2, str(c)[:200]); continue
        txt = c.get('data', {}).get('attributes', {}).get('logText') or ''
        keep, inside = [], False
        for line in txt.split('\n'):
            if re.match(r'^(Exception Type|Exception Codes|Exception Subtype|Termination Reason|Triggered by Thread|Crashed Thread|Application Specific Information|Version|OS Version)', line): keep.append(line)
            if re.match(r'^Thread \d+ (name: .*)?Crashed:', line) or re.match(r'^Thread \d+ Crashed', line): inside = True; keep.append(line); continue
            if inside:
                if not line.strip(): inside = False; continue
                keep.append(line)
            if '"exception"' in line or '"termination"' in line or '"faultingThread"' in line: keep.append(line.strip()[:300])
        print('  ' + '\n  '.join(keep[:80]) if keep else '  (format not recognised, first lines)\n  ' + '\n  '.join(txt.split('\n')[:15]))
s, r = call(f'/v1/apps/{APP}/betaFeedbackScreenshotSubmissions?limit=5')
print(' screenshotFeedback', s, len(r.get('data', [])) if s == 200 else r)
print('DONE')
