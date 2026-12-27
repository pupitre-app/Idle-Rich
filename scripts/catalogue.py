"""Toutes les recettes de métier connues de Blizzard, leurs ingrédients et leurs patrons.

Écrit base.json dans le dossier des données (refait chaque semaine), lu ensuite par releve.py.
Usage : python catalogue.py <dossier des données>
"""
import concurrent.futures, datetime as dt, json, os, sys, time, urllib.error, urllib.request
from releve import jeton

API = 'https://eu.api.blizzard.com/data/wow'
METIERS = {171: 'alch', 164: 'forge', 333: 'ench', 165: 'cuir', 197: 'cout', 202: 'inge', 186: 'mine', 185: 'cuis', 129: 'soin'}
# Fournitures vendues par les marchands : leur prix d'achat fixe sert de plafond.
MARCHAND = [3371, 3372, 8925, 18256, 2320, 2321, 4291, 8343, 14341, 2604, 6260, 2605, 4341, 4340, 2325, 4342, 6261, 10290,
            4289, 3857, 2880, 3466, 18567, 2678, 2692, 2665, 3713, 159, 1179, 1205, 1708, 17194, 4399, 4400, 2324, 6217, 4470,
            11291, 2594, 2595, 2593, 2596, 4536, 30817, 10647, 10648, 17020, 6530, 38682]


def lire(chemin, tok, langue='fr_FR'):
    url = API + chemin + ('&' if '?' in chemin else '?') + 'namespace=static-forever-eu&locale=' + langue
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok}), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except (OSError, ValueError):
            pass
        time.sleep(2 * (essai + 1))
    return None


def main():
    f = os.path.join(sys.argv[1], 'base.json')
    if os.path.exists(f):
        b = json.load(open(f, encoding='utf-8'))
        if dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(b['t']) < dt.timedelta(days=7):
            return print('Catalogue à jour :', len(b['r']), 'recettes.')
    tok, A = jeton(), []
    for n, m in METIERS.items():
        for t in (lire(f'/profession/{n}', tok) or {}).get('skill_tiers', []):
            for c in (lire(f"/profession/{n}/skill-tier/{t['id']}", tok) or {}).get('categories', []):
                if 'DÉCOUVERTE' not in c['name'].upper():
                    A += [(m, r['id']) for r in c['recipes']]
    noms, recettes, patrons = {}, [], {}
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        for (m, i), d in zip(A, ex.map(lambda a: lire(f'/recipe/{a[1]}', tok), A)):
            o = (d or {}).get('crafted_item')
            if not o or not d.get('reagents'):
                continue
            q = d.get('crafted_quantity') or {}
            noms[o['id']] = o.get('name', '')
            for x in d['reagents']:
                noms[x['reagent']['id']] = x['reagent'].get('name', '')
            recettes.append([m, o['id'], q.get('value') or q.get('minimum') or 1, {str(x['reagent']['id']): x['quantity'] for x in d['reagents']}, i])
        ids, debut = [], 0
        while True:
            x = lire(f'/search/item?item_class.id=9&orderby=id&_pageSize=1000&id=[{debut},]', tok)
            L = [y['data']['id'] for y in (x or {}).get('results', [])]
            ids += [i for i in L if i not in ids]
            if len(L) < 1000:
                break
            debut = max(L) + 1
        for i, d in zip(ids, ex.map(lambda i: lire(f'/item/{i}', tok), ids)):
            p = (d or {}).get('preview_item') or {}
            o = (((p.get('recipe') or {}).get('item') or {}).get('item') or {}).get('id')
            if o:
                patrons.setdefault(str(o), []).append([i, ((p.get('requirements') or {}).get('skill') or {}).get('level'),
                                                       (d.get('purchase_price') or 0) / 100, d['name']])
        marchand = {}
        for i, d in zip(MARCHAND, ex.map(lambda i: lire(f'/item/{i}', tok), MARCHAND)):
            if d and d.get('purchase_price'):
                marchand[str(i)] = d['purchase_price'] / (d.get('purchase_quantity') or 1) / 100
                noms.setdefault(i, d['name'])
    if len(recettes) < 500:
        return print('::warning::Catalogue incomplet, ignoré :', len(recettes))
    json.dump({'t': dt.datetime.now(dt.timezone.utc).isoformat(), 'r': recettes, 'n': noms, 'p': patrons, 'm': marchand},
              open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    open(os.path.join(sys.argv[1], 'nouveau'), 'w').close()
    print('Catalogue refait :', len(recettes), 'recettes,', len(ids), 'patrons lus,', sum(map(len, patrons.values())), 'reliés.', {m: sum(r[0] == m for r in recettes) for m in METIERS.values()})
    print('Marchand :', {noms.get(int(i), i): v for i, v in marchand.items()})


if __name__ == '__main__':
    main()
