"""Le vrai prix d'un lot : l'échelle des annonces, de la moins chère à la plus chère, et le suivi des conseils."""
import datetime as dt


def echelle(lots, besoin=2000):
    """[[prix moyen, quantité], ...] pour les `besoin` premiers objets. Les prix voisins sont regroupés : 14 paliers au plus."""
    paliers, cumul = [], 0
    for p, q in sorted(lots):
        if cumul >= besoin:
            break
        q = min(q, besoin - cumul)
        cumul += q
        if paliers and p <= paliers[-1][0] * (1.03 if len(paliers) <= 8 else 1.2):
            paliers[-1][1] += q
            paliers[-1][2] += p * q
        elif len(paliers) == 14:
            break
        else:
            paliers.append([p, q, p * q])
    return [[round(t / q, 4), q] for _, q, t in paliers]


def vente(lots):
    """Prix de vente réaliste : on passe les annonces bradées qui pèsent moins de 2 % du stock."""
    seuil, cumul = sum(q for _, q in lots) * .02, 0
    for p, q in sorted(lots):
        cumul += q
        if cumul > seuil:
            return round(p, 4)


def acheter(E, n, marchand=None):
    """Coût de n objets. None si les annonces n'y suffisent pas."""
    total = 0
    for p, q in E or []:
        if marchand and marchand <= p:
            break
        k = min(q, n)
        total += p * k
        n -= k
        if n <= 0:
            return total
    return total + n * marchand if marchand else None


def publier(par, base, prix, quand):
    """offres.json : e = paliers d'achat des composants, v = prix de vente quand il diffère du prix le plus bas."""
    ingr = {x for r in (base or {}).get('r', []) for x in r[3]} | set(prix['o'])
    o = {}
    for i, lots in par.items():
        d, v, bas = {}, vente(lots), round(min(lots)[0], 4)
        if i in ingr:
            d['e'] = echelle(lots)
        if v and v > bas:
            d['v'] = v
        if d:
            o[i] = d
    return {'t': quand.strftime('%Y-%m-%dT%H:%M:%SZ'), 'o': o}


def gain_lot(m, y, c, p, v, offres, marchand):
    """(quantité, mise, gain) du lot le plus rentable, 20 fabrications et 5 % des ventes du jour au plus."""
    haut, mieux = max(1, min(20, int(.05 * v / y))), None
    if m == 'alch' and set(c) & {'12363', '248819'}:  # arcanite et légionite : une par 47 h
        haut = 1
    for n in {1, 2, 3, 5, 8, 10, 15, 20, haut}:
        if n <= haut:
            C = [acheter(offres.get(i, {}).get('e'), n * q, marchand.get(i)) for i, q in c.items()]
            if None not in C:
                g = n * p * .95 * y - sum(C)
                if not mieux or g > mieux[2]:
                    mieux = (n, sum(C), g)
    return mieux


def suivre(suivi, cat, prix, off, quand):
    """Note les conseils du moment, puis le prix 24 h plus tard. Sert à mesurer si l'appli voit juste."""
    T, L = quand.timestamp(), suivi.setdefault('c', [])
    def px(i):
        d = prix['o'].get(i) or {}
        x = cat['o'].get(i)
        p, v = (d['p'], d.get('v')) if d.get('p') else (x[0], x[1]) if x else (None, None)
        return off['o'].get(i, {}).get('v', p), v
    for x in L:  # [heure, recette, prix de vente, quantité, mise, gain, ventes par jour, prix 24 h après]
        if x[7] is None and T - x[0] >= 24 * 3600:
            x[7] = px(x[1].split(':')[1])[0] or 0
    vus = {x[1]: x[0] for x in L}
    for m, R in cat['r'].items():
        for o, y, c, _ in R:
            k, (p, v) = f'{m}:{o}', px(str(o))
            if p and v and v >= 100 and T - vus.get(k, 0) >= 6 * 3600:
                g = gain_lot(m, y, c, p, v, off['o'], cat['m'])
                if g and g[2] >= 50:
                    L.append([round(T), k, p, g[0], round(g[1], 1), round(g[2], 1), v, None])
    suivi['c'] = [x for x in L if T - x[0] < 28 * 86400]
    return suivi
