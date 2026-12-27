"""Relevé horaire des prix de l'hôtel des ventes (WoW Forever, PvP Europe, Alliance) par l'API de Blizzard.

Lit la clé dans BLIZZARD_CLIENT_ID et BLIZZARD_CLIENT_SECRET, met à jour prix.json (lu par l'appli)
et etat.json.gz (annonces du relevé précédent, pour estimer les ventes). Prix en pièces d'argent.
Usage : python releve.py <dossier des données> <fichier de départ>
"""
import offres
import previsions
import base64, datetime as dt, email.utils, gzip, json, os, statistics, sys, time, urllib.error, urllib.request

MAISON = 110  # Alliance, PvP
BASE = f'https://eu.api.blizzard.com/data/wow/ruleset/1/auctions/{MAISON}'
UTC = dt.timezone.utc


def ouvrir(req):
    for essai in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read()), r.headers
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404) or essai == 3:
                sys.exit(f'Blizzard répond {e.code} pour {req.full_url.split("?")[0]}')
        except (OSError, ValueError) as e:
            if essai == 3:
                sys.exit(f'Blizzard injoignable : {type(e).__name__}')
        time.sleep(10 * (essai + 1))


def jeton():
    i, s = (os.environ.get(k, '').strip() for k in ('BLIZZARD_CLIENT_ID', 'BLIZZARD_CLIENT_SECRET'))
    if not i or not s:
        sys.exit('Il manque BLIZZARD_CLIENT_ID ou BLIZZARD_CLIENT_SECRET dans les secrets du dépôt.')
    b = base64.b64encode(f'{i}:{s}'.encode()).decode()
    return ouvrir(urllib.request.Request('https://oauth.battle.net/token', b'grant_type=client_credentials',
                                         {'Authorization': 'Basic ' + b}))[0]['access_token']


def lire(url, tok):
    return ouvrir(urllib.request.Request(url + '?namespace=dynamic-forever-eu', headers={'Authorization': 'Bearer ' + tok}))


def moyenne(lots, part=.3):
    """Prix moyen des 30 % d'objets les moins chers : les annonces délirantes ne comptent pas."""
    reste = but = max(1, sum(q for _, q in lots) * part)
    total = 0
    for p, q in sorted(lots):
        n = min(q, reste)
        total += p * n
        reste -= n
        if reste <= 0:
            break
    return total / but


def traiter(prix, etat, annonces, quand, base=None, connues=()):
    """annonces : liste de (id, objet, quantité, prix unitaire en pièces d'argent, temps restant)."""
    T, jour, heure = quand.strftime('%Y-%m-%dT%H:%M:%SZ'), quand.strftime('%Y-%m-%d'), quand.strftime('%Y-%m-%dT%H')
    avant = etat.get('a', {})
    # Objets suivis en détail : ceux de l'appli, plus les recettes connues des personnages. Le reste du catalogue est suivi en léger.
    leger = etat.setdefault('l', {})
    if base:
        for m, o, _, c, _ in base['r']:
            if o in connues:
                for x in [str(o), *c]:
                    if x not in prix['o'] and x not in base['m']:
                        prix['o'][x] = {}
        for x in [*base['n'], *(str(p[0]) for L in base['p'].values() for p in L)]:
            leger.setdefault(x, {})
    deb = etat.setdefault('deb', {})
    ecart = (quand - dt.datetime.fromisoformat(etat['t'])).total_seconds() / 3600 if etat.get('t') else None
    par, apres = {}, {}
    for ident, o, q, p, reste in annonces:
        if o in prix['o'] or o in leger:
            par.setdefault(o, []).append((p, q))
            apres[str(ident)] = [o, q, reste]
    # Ventes estimées : annonces disparues ou entamées. Celles qui allaient expirer (moins de 2 h) sont ignorées.
    if ecart and .5 <= ecart <= 2.5:
        parti = {}
        for ident, (o, q, reste) in avant.items():
            n = q - (apres[ident][1] if ident in apres else 0)
            if n > 0 and (ident in apres or reste in ('LONG', 'VERY_LONG')):
                parti[o] = parti.get(o, 0) + n
        etat.setdefault('v', []).append([T, round(ecart, 3), parti])
    lim = (quand - dt.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ')
    etat['v'] = [x for x in etat.get('v', []) if x[0] > lim]
    if avant:
        for o in [*prix['o'], *leger]:
            if o not in deb:  # un nouvel objet n'a des ventes estimables qu'à partir du relevé suivant
                deb[o] = T if o in leger and base else ''

    def ventes(o):
        L = [x for x in etat['v'] if x[0] > deb.get(o, '')]
        n = sum(x[1] for x in L)
        return round(sum(x[2].get(o, 0) for x in L) / n * 24) if n >= 20 else None
    if etat.get('jour') != jour:
        etat['jour'], etat['n'] = jour, {}
    lim_s = (quand - dt.timedelta(days=4)).strftime('%Y-%m-%dT%H')
    lim_j = (quand - dt.timedelta(days=45)).strftime('%Y-%m-%d')
    for o, d in prix['o'].items():
        h = prix['h'].setdefault(o, {})
        h['s'] = {k: v for k, v in h.get('s', {}).items() if k > lim_s}
        hp = etat.setdefault('hp', {}).setdefault(o, {})
        hp.update(h.pop('p', {}))
        etat['hp'][o] = hp = {k: v for k, v in hp.items() if k > lim_s}
        hv = {k: v for k, v in etat.setdefault('hv', {}).get(o, {}).items() if k > lim_s}
        for x in etat['v']:  # ventes estimées dans l'heure qui précède chaque relevé
            if x[0] > deb.get(o, ''):
                hv.setdefault(x[0][:13], round(x[2].get(o, 0) / x[1]))
        etat['hv'][o] = hv
        h['j'] = {k: v for k, v in h.get('j', {}).items() if k > lim_j}
        lots = par.get(o, [])
        h['s'][heure] = sum(q for _, q in lots)
        if (n := ventes(o)) is not None:
            d['v'] = n
        if not lots:
            continue
        m, n = moyenne(lots), etat['n'].get(o, 0)
        h['j'][jour] = round((h['j'].get(jour, 0) * n + m) / (n + 1), 4) if n else round(m, 4)
        etat['n'][o] = n + 1
        d['p'], d['t'] = round(min(lots)[0], 4), T
        hp[heure] = [d['p'], round(m, 4)]  # prix le plus bas et prix moyen, heure par heure
        il_y_a = h['j'].get((quand - dt.timedelta(days=7)).strftime('%Y-%m-%d'))
        d.pop('d7', None)
        if il_y_a:
            d['d7'] = round((h['j'][jour] / il_y_a - 1) * 100, 1)
        mois = [v for k, v in h['j'].items() if k > (quand - dt.timedelta(days=30)).strftime('%Y-%m-%d')]
        if len(mois) >= 14:
            d['md'] = h['md'] = round(statistics.median(mois), 4)
        d.pop('st', None)  # taux de vente : Blizzard ne le donne pas
    lim_l = (quand - dt.timedelta(days=30)).strftime('%Y-%m-%d')
    for o, d in leger.items():
        if o in prix['o']:
            continue
        lots = par.get(o, [])
        d['s'], d['v'] = sum(q for _, q in lots), ventes(o)
        if lots:
            m, n = moyenne(lots), d.get('n', 0) if d.get('d') == jour else 0
            J = {k: v for k, v in d.get('j', {}).items() if k > lim_l}
            J[jour] = round((J.get(jour, 0) * n + m) / (n + 1), 3)
            d.update(p=round(min(lots)[0], 4), t=T, j=J, d=jour, n=n + 1)
    etat['t'], etat['a'] = quand.isoformat(), apres
    prix.update(essai=T, etat='ok', raison='', fait=sum(o in par for o in prix['o']), total=len(prix['o']), source='Blizzard')
    return par


def publier(prix, etat, base, connues, quand, complet=False):
    """catalogue.json : les recettes calculables en ce moment, rentables ou connues d'un personnage."""
    lim = (quand - dt.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ')
    L, hier = etat.get('l', {}), (quand - dt.timedelta(days=1)).strftime('%Y-%m-%d')

    def cours(i):
        d = prix['o'].get(i) or L.get(i, {})
        return d['p'] if d.get('p') and d.get('t', '') > lim else None

    def cout(i):
        return min((x for x in (cours(i), base['m'].get(i)) if x), default=None)
    R, utiles, X = {}, set(), []
    for m, o, y, c, _ in base['r']:
        i, v = str(o), cours(str(o))
        P = [cout(x) for x in c]
        if not v or None in P:
            if complet:  # pas calculable : objet jamais en vente, ou composant introuvable
                X.append([m, base['n'].get(i) or '', [base['n'].get(x) or 'composant inconnu' for x, p in zip(c, P) if p is None],
                          i, [x for x, p in zip(c, P) if p is None]])
            continue
        b = v * .95 * y - sum(p * n for p, n in zip(P, c.values()))
        if not complet and o not in connues and b < 1:
            continue
        pat = [[p[0], p[1], p[2], cours(str(p[0])), L.get(str(p[0]), {}).get('s', 0) if cours(str(p[0])) else 0] for p in base['p'].get(i, [])]
        R.setdefault(m, []).append([o, y, c, pat])
        utiles |= {i, *c}
    O = {}
    for i in utiles:
        d = L.get(i, {})
        if i not in prix['o'] and d.get('p'):
            J = [d['j'][k] for k in sorted(d.get('j', {}))]
            O[i] = [d['p'], d.get('v'), d.get('s', 0), d.get('j', {}).get(hier), round(statistics.median(J), 4) if len(J) >= 14 else None, d['t']]
    return {'t': quand.strftime('%Y-%m-%dT%H:%M:%SZ'), 'r': R, 'o': O, 'm': {i: v for i, v in base['m'].items() if i in utiles},
            'n': {i: base['n'][i] for i in utiles if i in base['n']}, 'nb': len(base['r']), 'x': X}


def prevoir(dossier, prix, etat, quand):
    try:
        prev = previsions.calculer(prix, etat, quand)
        json.dump(prev, open(os.path.join(dossier, 'previsions.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    except Exception as e:  # une panne des prévisions ne doit jamais bloquer les prix
        print('::warning::Prévisions non calculées :', type(e).__name__, e)


def cataloguer(dossier, prix, etat, base, connues, quand):
    if base:
        try:
            cat = publier(prix, etat, base, connues, quand)
            json.dump(cat, open(os.path.join(dossier, 'catalogue.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            tout = publier(prix, etat, base, connues, quand, True)
            json.dump(tout, open(os.path.join(dossier, 'catalogue-complet.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            print('Catalogue complet :', sum(map(len, tout['r'].values())), 'calculables,', len(tout['x']), 'sans prix')
            print('Catalogue publié :', {m: len(x) for m, x in cat['r'].items()})
        except Exception as e:
            print('::warning::Catalogue non publié :', type(e).__name__, e)


def enregistrer(dossier, prix, etat):
    json.dump(prix, open(os.path.join(dossier, 'prix.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    with gzip.open(os.path.join(dossier, 'etat.json.gz'), 'wt') as f:
        json.dump(etat, f, separators=(',', ':'))
    open(os.path.join(dossier, 'nouveau'), 'w').close()


def main():
    dossier, depart = sys.argv[1:3]
    fp, fe = os.path.join(dossier, 'prix.json'), os.path.join(dossier, 'etat.json.gz')
    prix = json.load(open(fp if os.path.exists(fp) else depart, encoding='utf-8'))
    etat = json.load(gzip.open(fe, 'rt')) if os.path.exists(fe) else {}
    lire_json = lambda n, x: json.load(open(os.path.join(dossier, n), encoding='utf-8')) if os.path.exists(os.path.join(dossier, n)) else x
    base = lire_json('base.json', None)
    connues = {i for p in lire_json('persos.json', []) for x in p.get('met', {}).values() for i in x.get('r', [])}
    tok = jeton()
    print('Clé Blizzard acceptée.')
    com, tete = lire(BASE + '/commodities', tok)
    date = tete.get('Last-Modified')
    quand = email.utils.parsedate_to_datetime(date).astimezone(UTC) if date else dt.datetime.now(UTC).replace(microsecond=0)
    if etat.get('t') and quand <= dt.datetime.fromisoformat(etat['t']):
        if not all(os.path.exists(os.path.join(dossier, x)) for x in ('previsions.json', 'catalogue-complet.json')):
            prevoir(dossier, prix, etat, dt.datetime.fromisoformat(etat['t']))
            cataloguer(dossier, prix, etat, base, connues, dt.datetime.fromisoformat(etat['t']))
            enregistrer(dossier, prix, etat)
        return print('Pas de nouveau relevé chez Blizzard depuis', etat['t'])
    autres, _ = lire(BASE, tok)
    A = [(a['id'], str(a['item']['id']), a['quantity'], a['unit_price'] / 100, a.get('time_left', '')) for a in com.get('auctions') or []]
    A += [(a['id'], str(a['item']['id']), a['quantity'], a['buyout'] / a['quantity'] / 100, a.get('time_left', ''))
          for a in autres.get('auctions') or [] if a.get('buyout') and a.get('quantity')]
    if len(A) < 1000:
        sys.exit(f'Seulement {len(A)} annonces reçues : relevé ignoré.')
    ref = {o: (d.get('p'), d.get('t')) for o, d in prix['o'].items()}
    par = traiter(prix, etat, A, quand, base, connues)
    os.makedirs(dossier, exist_ok=True)
    prevoir(dossier, prix, etat, quand)
    cataloguer(dossier, prix, etat, base, connues, quand)
    try:
        off = offres.publier(par, base, prix, quand)
        json.dump(off, open(os.path.join(dossier, 'offres.json'), 'w', encoding='utf-8'), separators=(',', ':'))
        suivi = offres.suivre(lire_json('suivi.json', {}), lire_json('catalogue.json', {'r': {}, 'o': {}, 'm': {}}), prix, off, quand)
        json.dump(suivi, open(os.path.join(dossier, 'suivi.json'), 'w', encoding='utf-8'), separators=(',', ':'))
        print('Offres :', len(off['o']), 'objets. Conseils suivis :', len(suivi['c']))
    except Exception as e:
        print('::warning::Offres non publiées :', type(e).__name__, e)
    enregistrer(dossier, prix, etat)
    print(f"Maison : {autres.get('name')}. Relevé de {quand:%d/%m %H:%M} UTC. {len(A)} annonces, {len(par)} objets trouvés sur {len(prix['o'])}.")
    print('Absents :', ', '.join(o for o in prix['o'] if o not in par) or 'aucun')
    for o in list(prix['o'])[:40]:
        print(o, 'avant', ref.get(o), '| prix', prix['o'][o].get('p'), '| moyenne', prix['h'][o].get('j', {}).get(quand.strftime('%Y-%m-%d')),
              '| en vente', prix['h'][o]['s'][quand.strftime('%Y-%m-%dT%H')], '| ventes', prix['o'][o].get('v'))


if __name__ == '__main__':
    main()
