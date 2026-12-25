"""Lit les personnages de joueurs.json (niveau, métiers, recettes) par l'API de Blizzard."""
import json, sys, urllib.error, urllib.parse, urllib.request
from releve import jeton


def lire(chemin, tok):
    url = f'https://eu.api.blizzard.com/profile/wow/character/{chemin}?namespace=profile-forever-eu&locale=fr_FR'
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok}), timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, None


if __name__ == '__main__':
    tok = jeton()
    for nom in json.load(open('joueurs.json', encoding='utf-8')):
        slug = urllib.parse.quote(nom.lower().replace(' ', '-'))
        for fin in ('', '/status', '/professions'):
            c, d = lire(slug + fin, tok)
            print('ESSAI', slug + fin, c, json.dumps(d, ensure_ascii=False)[:6000])
