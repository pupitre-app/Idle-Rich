"""Noms anglais des objets du catalogue, pour l'appli en anglais.

Écrit noms-en.json dans le dossier des données ({identifiant: nom}). Refait quand base.json contient des objets sans nom anglais.
Usage : python noms_en.py <dossier des données>
"""
import concurrent.futures, json, os, sys
import catalogue
from releve import jeton


def main():
    d = sys.argv[1]
    base = json.load(open(os.path.join(d, 'base.json'), encoding='utf-8'))
    f = os.path.join(d, 'noms-en.json')
    noms = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}
    veut = set(base['n'])
    if not veut - set(noms):
        return print('Noms anglais à jour :', len(noms))
    tok = jeton()
    avec = [r for r in base['r'] if str(r[1]) not in noms or any(k not in noms for k in r[3])]
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        for x in ex.map(lambda r: catalogue.lire(f'/recipe/{r[4]}', tok, 'en_US'), avec):
            for o in [(x or {}).get('crafted_item'), *(y['reagent'] for y in (x or {}).get('reagents', []))]:
                if o and o.get('name'):
                    noms[str(o['id'])] = o['name']
        reste = sorted(veut - set(noms))
        for i, x in zip(reste, ex.map(lambda i: catalogue.lire(f'/item/{i}', tok, 'en_US'), reste)):
            if x and x.get('name'):
                noms[i] = x['name']
    for i in veut - set(noms):  # introuvable en anglais : le nom français, pour ne pas le redemander à chaque passage
        noms[i] = base['n'][i]
    if len(noms) < 500:
        return print('::warning::Noms anglais incomplets, ignorés :', len(noms))
    json.dump(noms, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    open(os.path.join(d, 'nouveau'), 'w').close()
    print('Noms anglais refaits :', len(noms))


if __name__ == '__main__':
    main()
