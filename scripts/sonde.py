import json, urllib.request, urllib.error
from releve import jeton
tok = jeton()
def g(u, esp='static'):
    u += ('&' if '?' in u else '?') + f'namespace={esp}-forever-eu&locale=fr_FR'
    try:
        with urllib.request.urlopen(urllib.request.Request('https://eu.api.blizzard.com' + u, headers={'Authorization': 'Bearer ' + tok}), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {'ERR': e.code}
def p(n, x, k=1500): print('SONDE', n, json.dumps(x, ensure_ascii=False)[:k])
d = g('/data/wow/profession/index'); p('index', d, 1200)
d = g('/data/wow/profession/171'); p('alch', d)
for t in d.get('skill_tiers', []):
    x = g(f"/data/wow/profession/171/skill-tier/{t['id']}"); p('tier %s' % t['id'], x, 900)
    print('SONDE nb', sum(len(c['recipes']) for c in x.get('categories', [])), [c['name'] for c in x.get('categories', [])])
p('search', g('/data/wow/search/item?item_class.id=9&_pageSize=3&orderby=id'), 2500)
p('search2', g('/data/wow/search/item?name.fr_FR=Recette&_pageSize=3'), 1500)
p('item9303', g('/data/wow/item/9303'), 3500)
p('item5634', g('/data/wow/item/5634'), 1800)
p('recipe', g('/data/wow/recipe/54455'), 1500)
