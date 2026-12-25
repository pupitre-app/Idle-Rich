"""Envoie les alertes sur Discord par un webhook (secret DISCORD_WEBHOOK). Réglages : alertes.json.

Usage : python alertes.py <dossier des données>. Un message au plus par relevé.
"""
import datetime as dt, json, os, statistics, sys, urllib.request
from zoneinfo import ZoneInfo


def po(x):
    x = round(x)
    return (f'{x // 100} PO ' if x >= 100 else '') + (f'{x % 100} PA' if x % 100 or x < 100 else '')


def affaires(cat, prix, perso, regles):
    """Recettes connues du personnage, rentables, qui se vendent, sans hausse suspecte. [(gain du lot, texte, clé)]"""
    sortie = []
    def fiche(i):
        d = prix['o'].get(i)
        if d and d.get('p'):
            j = prix['h'].get(i, {})
            s = j.get('s', {})
            J = j.get('j', {})
            return d['p'], d.get('v'), s[max(s)] if s else 0, J[sorted(J)[-2]] if len(J) > 1 else None
        d = cat['o'].get(i)
        return (d[0], d[1], d[2], d[3]) if d else (None, None, 0, None)
    for m, x in perso.get('met', {}).items():
        for o, y, c, _ in cat['r'].get(m, []):
            if o not in x.get('r', []):
                continue
            p, v, stock, hier = fiche(str(o))
            if not p or not v or v < 100 or (hier and p > 1.25 * hier):
                continue
            C = [min((z for z in (fiche(i)[0], cat['m'].get(i)) if z), default=None) for i in c]
            if None in C:
                continue
            cout = sum(a * n for a, n in zip(C, c.values()))
            b = p * .95 * y - cout
            n = max(1, min(20, int(.05 * v / y)))
            if m == 'alch' and set(c) & {'12363', '248819'}:  # arcanite et légionite : une par 47 h
                n = 1
            if b >= regles['gain_unite'] and b * n >= regles['gain_lot']:
                bas = ' Stock presque vide.' if stock < .07 * v else ''
                sortie.append((b * n, f"**{cat['n'].get(str(o), o)}** : lot de {n}, mise {po(n * cout)}, gain {po(n * b)}.{bas}", f"{perso['s']}:{o}"))
    return sorted(sortie, reverse=True)


def envoyer(url, texte):
    corps = json.dumps({'content': texte[:1900], 'username': 'Idle Rich', 'allowed_mentions': {'parse': []}}).encode()
    req = urllib.request.Request(url, corps, {'Content-Type': 'application/json', 'User-Agent': 'IdleRich (https://github.com/pupitre-app/Idle-Rich, 1.0)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status


def messages(cat, prix, persos, regles, memo, mnt):
    """Au plus un message par passage : le résumé du jour à l'heure choisie, sinon les nouvelles bonnes affaires."""
    p = mnt.astimezone(ZoneInfo('Europe/Paris'))
    a, b = regles['silence']
    if (p.hour >= a or p.hour < b) if a > b else a <= p.hour < b:
        return []
    resume = p.hour >= regles['resume'] and memo.get('resume') != p.strftime('%Y-%m-%d')
    vus, blocs = memo.setdefault('vus', {}), []
    for x in persos:
        if x['s'] not in regles['persos'] or not x.get('met'):
            continue
        A = affaires(cat, prix, x, regles)
        if not resume:
            A = [z for z in A if mnt.timestamp() - vus.get(z[2], 0) > regles['repos_heures'] * 3600]
        A = A[:3]
        for z in A:
            vus[z[2]] = mnt.timestamp()
        if A:
            blocs.append(f"__{x['nom']}__\n" + '\n'.join('• ' + z[1] for z in A))
    if resume:
        memo['resume'] = p.strftime('%Y-%m-%d')
    if not blocs:
        return []
    h = dt.datetime.fromisoformat(cat['t'].replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Paris'))
    return [('📋 **À fabriquer ce soir**\n' if resume else '💰 **Bonne affaire à fabriquer**\n') + '\n'.join(blocs)
            + f"\n-# Prix de {h:%H h %M}. Vérifie en jeu avant d'acheter. <https://pupitre-app.github.io/Idle-Rich/>"]


def main():
    url = os.environ.get('DISCORD_WEBHOOK', '').strip()
    if not url:
        return print('Pas de webhook Discord : aucune alerte.')
    D = sys.argv[1]
    lire = lambda n, x=None: json.load(open(os.path.join(D, n), encoding='utf-8')) if os.path.exists(os.path.join(D, n)) else x
    cat, memo = lire('catalogue.json'), lire('alertes-envoyees.json', {})
    regles = json.load(open('alertes.json', encoding='utf-8'))
    bienvenue = not memo
    if not cat:
        return print('Pas encore de catalogue.')
    mnt = dt.datetime.now(dt.timezone.utc)
    if mnt - dt.datetime.fromisoformat(cat['t'].replace('Z', '+00:00')) > dt.timedelta(hours=2):
        return print('Prix trop anciens : aucune alerte.')
    if memo.get('photo') == cat['t']:
        return print('Déjà traité.')
    M = messages(cat, lire('prix.json'), lire('persos.json', []), regles, memo, mnt)
    if bienvenue:
        M.insert(0, '✅ **Idle Rich est branché.** Les bonnes affaires à fabriquer arriveront ici.')
    for m in M:
        try:
            print('Discord :', envoyer(url, m))
        except Exception as e:  # ne jamais afficher l'adresse du webhook
            return print('::warning::Discord refuse le message :', type(e).__name__, getattr(e, 'code', ''))
    memo['photo'] = cat['t']
    json.dump(memo, open(os.path.join(D, 'alertes-envoyees.json'), 'w'))
    open(os.path.join(D, 'nouveau'), 'w').close()


if __name__ == '__main__':
    main()
