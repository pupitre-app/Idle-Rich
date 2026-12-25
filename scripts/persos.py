"""Lit les personnages de joueurs.json (niveau, métiers, recettes connues) par l'API de Blizzard.

Écrit persos.json, lu par l'appli. recettes.json garde l'objet fabriqué par chaque recette, déjà demandé à Blizzard.
Usage : python persos.py <dossier des données>
"""
import concurrent.futures, json, os, sys, urllib.error, urllib.parse, urllib.request
from releve import jeton

API = 'https://eu.api.blizzard.com'
METIERS = {171: 'alch', 164: 'forge', 333: 'ench', 165: 'cuir', 197: 'cout', 202: 'inge',
           186: 'mine', 185: 'cuis', 129: 'soin', 182: 'herb', 393: 'depe'}


def lire(chemin, espace, tok):
    url = f'{API}{chemin}?namespace={espace}-forever-eu&locale=fr_FR'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok}), timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, ValueError):
        return 0, None


def ouvrir_json(f, defaut):
    return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else defaut


def main():
    dossier = sys.argv[1]
    fp, fr = os.path.join(dossier, 'persos.json'), os.path.join(dossier, 'recettes.json')
    anciens = {p['s']: p for p in ouvrir_json(fp, [])}
    recettes, tok, sortie = ouvrir_json(fr, {}), jeton(), []

    def objet(r):
        c, d = lire(f'/data/wow/recipe/{r}', 'static', tok)
        return r, c, ((d or {}).get('crafted_item') or {}).get('id')

    for nom in ouvrir_json('joueurs.json', []):
        s = '-'.join(nom.lower().split())
        base = '/profile/wow/character/' + urllib.parse.quote(s)
        c, f = lire(base, 'profile', tok)
        c2, m = lire(base + '/professions', 'profile', tok) if f else (c, None)
        if not f or not m:
            print(nom, ': pas de réponse,', c, c2)
            sortie.append(anciens.get(s) or {'s': s, 'nom': nom, 'err': c or 1})
            continue
        met = {}
        for p in m.get('primaries', []) + m.get('secondaries', []):
            k = METIERS.get(p['profession']['id'])
            if not k:
                continue
            tiers = p.get('tiers') or [p]
            ids = [str(r['id']) for t in tiers for r in t.get('known_recipes', [])]
            with concurrent.futures.ThreadPoolExecutor(8) as ex:
                for r, code, o in ex.map(objet, [i for i in ids if i not in recettes]):
                    if code == 200:
                        recettes[r] = o
            met[k] = {'n': max(t.get('skill_points') or 0 for t in tiers), 'r': sorted({recettes[i] for i in ids if recettes.get(i)})}
        sortie.append({'s': s, 'nom': f"{f['name']} {f.get('surname', '')}".strip(), 'niv': f['level'],
                       'classe': f['character_class']['name'], 'vu': f.get('last_login_timestamp'), 'met': met})
        print(nom, ': niveau', f['level'], {k: (v['n'], len(v['r'])) for k, v in met.items()})
    if sortie != list(anciens.values()):
        json.dump(sortie, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        json.dump(recettes, open(fr, 'w', encoding='utf-8'), separators=(',', ':'))
        open(os.path.join(dossier, 'nouveau'), 'w').close()


if __name__ == '__main__':
    main()
