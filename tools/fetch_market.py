#!/usr/bin/env python3
"""Marktwerte (neu/versiegelt) von BrickLink laden und in data/marktwert.json speichern.

Benötigt die Repository-Secrets BRICKLINK_CONSUMER_KEY, BRICKLINK_CONSUMER_SECRET,
BRICKLINK_TOKEN und BRICKLINK_TOKEN_SECRET. Fehlen sie, passiert nichts.

Pro Lauf werden höchstens MAX_SETS Sets abgefragt (BrickLink erlaubt etwa 5000 Anfragen am Tag):
zuerst Sets ohne Marktwert (neueste Jahrgänge zuerst), danach die am längsten nicht aktualisierten.
So ist nach einigen Tagen der ganze Katalog ab 1999 erfasst und wird dann laufend aufgefrischt.

Format: {"10294-1": [verkauft_avg, angebot_avg, verkäufe_6_monate, "JJJJ-MM-TT"], ...}
Preise in Euro, Durchschnitt der Verkäufe der letzten 6 Monate in Europa (neu), ohne MwSt.
"""
import base64, hashlib, hmac, json, os, sys, time, urllib.parse, urllib.request, uuid, datetime

API = 'https://api.bricklink.com/api/store/v1'
KEYS = [os.environ.get(k, '') for k in ('BRICKLINK_CONSUMER_KEY', 'BRICKLINK_CONSUMER_SECRET', 'BRICKLINK_TOKEN', 'BRICKLINK_TOKEN_SECRET')]
MAX_SETS = int(os.environ.get('MAX_SETS', '1800'))
MIN_YEAR = 1999
REFRESH_DAYS = 7


def oauth_header(method, url, params):
    ck, cs, tk, ts = KEYS
    oauth = {
        'oauth_consumer_key': ck, 'oauth_token': tk, 'oauth_signature_method': 'HMAC-SHA1',
        'oauth_timestamp': str(int(time.time())), 'oauth_nonce': uuid.uuid4().hex, 'oauth_version': '1.0',
    }
    q = lambda s: urllib.parse.quote(str(s), safe='~')
    allp = sorted({**params, **oauth}.items())
    base = '&'.join([method, q(url), q('&'.join(f'{q(k)}={q(v)}' for k, v in allp))])
    sig = base64.b64encode(hmac.new(f'{q(cs)}&{q(ts)}'.encode(), base.encode(), hashlib.sha1).digest()).decode()
    oauth['oauth_signature'] = sig
    return 'OAuth ' + ', '.join(f'{k}="{q(v)}"' for k, v in oauth.items())


def price(no, guide):
    url = f'{API}/items/SET/{urllib.parse.quote(no)}/price'
    params = {'guide_type': guide, 'new_or_used': 'N', 'currency_code': 'EUR', 'region': 'europe'}
    req = urllib.request.Request(url + '?' + urllib.parse.urlencode(params), headers={'Authorization': oauth_header('GET', url, params)})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    code = body.get('meta', {}).get('code')
    if code == 404 or code == 400:
        return None
    if code != 200:
        raise RuntimeError(f"BrickLink {code}: {body.get('meta', {}).get('description')} {body.get('meta', {}).get('message')}")
    return body.get('data') or {}


def num(v):
    try:
        f = round(float(v), 2)
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def main(katalog_path, out_path):
    if not all(KEYS):
        print('BrickLink-Zugangsdaten fehlen – Marktwerte werden übersprungen.')
        return
    katalog = json.load(open(katalog_path))
    market = json.load(open(out_path)) if os.path.exists(out_path) else {}
    today = datetime.date.today()
    cands = [(no, v[1] or 0) for no, v in katalog.items() if (v[1] or 0) >= MIN_YEAR and (v[4] or 0) > 0]
    missing = sorted([c for c in cands if c[0] not in market], key=lambda c: -c[1])
    stale = sorted([c for c in cands if c[0] in market and (today - datetime.date.fromisoformat(market[c[0]][3])).days >= REFRESH_DAYS],
                   key=lambda c: market[c[0]][3])
    todo = (missing + stale)[:MAX_SETS]
    print(f'{len(cands)} Sets im Katalog ab {MIN_YEAR}, {len(missing)} ohne Marktwert, {len(stale)} veraltet, jetzt {len(todo)}.')
    done = errors = 0
    for no, _ in todo:
        try:
            sold = price(no, 'sold')
            if sold is None:
                market[no] = [None, None, 0, today.isoformat()]
                continue
            qty = int(sold.get('unit_quantity') or 0)
            avg_sold = num(sold.get('qty_avg_price') or sold.get('avg_price')) if qty else None
            avg_stock = None
            if not qty:
                stock = price(no, 'stock') or {}
                avg_stock = num(stock.get('qty_avg_price') or stock.get('avg_price'))
            market[no] = [avg_sold, avg_stock, qty, today.isoformat()]
            done += 1
        except urllib.error.HTTPError as e:
            errors += 1
            print('HTTP-Fehler', no, e.code)
            if e.code in (401, 403, 429):
                break
        except RuntimeError as e:
            errors += 1
            print(no, e)
            if 'TOKEN' in str(e).upper() or 'SIGNATURE' in str(e).upper() or 'LIMIT' in str(e).upper():
                break
        if errors > 25:
            print('Zu viele Fehler, Abbruch.')
            break
        time.sleep(0.2)
    json.dump(market, open(out_path, 'w'), separators=(',', ':'), sort_keys=True)
    print(f'{done} Marktwerte aktualisiert, {errors} Fehler, {len(market)} Sets gespeichert.')
    if errors and not done:
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
