"""Prévisions par objet : 24 prochaines heures, et semaine type en période de classe ou de vacances.

Principe : chaque relevé est comparé à la moyenne des 24 heures qui l'entourent, ce qui retire la tendance.
Les écarts sont rangés par heure de Paris et par type de journée (semaine ou week-end, classe ou vacances).
Quand un objet a peu de recul, son écart est tiré vers celui de tous les objets, puis vers zéro.
La tendance (hausse ou baisse de fond) n'est pas prolongée.
"""
import datetime as dt, statistics
from zoneinfo import ZoneInfo

PARIS, UTC = ZoneInfo('Europe/Paris'), dt.timezone.utc
# Vacances scolaires de France métropolitaine, du premier jour à la veille de la reprise. Source : service-public.gouv.fr.
# Une journée compte comme vacances dès qu'une des trois zones y est. Été 2027 : date de reprise pas encore publiée.
VACANCES = [('2026-10-17', '2026-11-01', 'Toussaint'), ('2026-12-19', '2027-01-03', 'Noël'),
            ('2027-02-06', '2027-03-07', 'hiver'), ('2027-04-03', '2027-05-02', 'printemps'),
            ('2027-07-03', '2027-08-31', 'été')]
FERIES = {'2026-11-01', '2026-11-11', '2026-12-25', '2027-01-01', '2027-03-29', '2027-05-01', '2027-05-06',
          '2027-05-07', '2027-05-08', '2027-05-17', '2027-07-14', '2027-08-15'}
# Écarts de prix mesurés sur un mois pour la potion de libre action, en % par heure de Paris (relevé du 25/11 au 24/12/2026)
ACQUIS = {'5634': [-1.3,-.8,-1.2,0,1.2,.8,1.4,1,1.6,3.4,3.7,2.4,1.9,2,2.3,2.1,1,.1,-.1,.5,1,-.2,-1.5,-2.1]}
ACQUIS_STOCK = {'5634': [24,24,8,-4,-15,-22,-34,-37,-36,-21,-10,-5,-4,-3,2,7,12,6,5,8,10,14,22,25]}
FORCE_ACQUIS, K_OBJET, K_TOUS = 10, 4, 2


def vacances(jour):
    return next((n for a, b, n in VACANCES if a <= jour <= b), None)


def contexte(t):
    """'es' classe en semaine, 'ew' classe le week-end, 'vs' et 'vw' pour les vacances. Le week-end commence vendredi à 18 h."""
    p = t.astimezone(PARIS)
    j = p.strftime('%Y-%m-%d')
    we = p.weekday() >= 5 or j in FERIES or (p.weekday() == 4 and p.hour >= 18)
    return ('v' if vacances(j) else 'e') + ('w' if we else 's')


def heure(k):
    return dt.datetime.fromisoformat(k + ':00:00+00:00')


def ecarts(serie):
    """{heure UTC: valeur} -> {heure UTC: (rapport à la moyenne des 24 h autour, définitif ?)}"""
    T = {heure(k): v for k, v in serie.items()}
    if len(T) < 6:
        return {}
    fin, sortie = max(T), {}
    for t, v in T.items():
        autour = [T[u] for h in range(-12, 13) if (u := t + dt.timedelta(hours=h)) in T]
        m = sum(autour) / len(autour)
        if len(autour) >= 6 and m > 0:
            sortie[t] = (v / m, fin - t >= dt.timedelta(hours=12))
    return sortie


def _local(t, memo={}):
    if t not in memo:
        memo[t] = contexte(t), str(t.astimezone(PARIS).hour)
    return memo[t]


def cumuler(acquis, serie, depuis):
    """Ajoute à acquis[contexte][heure] = [n, somme] les écarts définitifs plus récents que depuis ; rend aussi les provisoires."""
    prov, dernier = {}, depuis
    for t, (r, sur) in sorted(ecarts(serie).items()):
        k = t.strftime('%Y-%m-%dT%H')
        if depuis and k <= depuis:
            continue
        cible = acquis if sur else prov
        x, y = _local(t)
        c = cible.setdefault(x, {}).setdefault(y, [0, 0])
        c[0] += 1
        c[1] += min(r, 3)
        if sur:
            dernier = k
    return prov, dernier


def fusion(a, b):
    s = {c: {h: list(x) for h, x in H.items()} for c, H in a.items()}
    for c, H in b.items():
        for h, (n, x) in H.items():
            y = s.setdefault(c, {}).setdefault(h, [0, 0])
            y[0] += n
            y[1] += x
    return s


def profils(tous, prior=None):
    """tous : {objet: {contexte: {heure: [n, somme]}}} -> fonction (objet, contexte, heure) -> (écart, n)"""
    def moy(P, c, h):
        L = [x for k, H in P.items() if c is None or k == c for q, x in H.items() if q == h]
        n = sum(x[0] for x in L)
        return n, (sum(x[1] for x in L) / n if n else 1)
    commun = {}
    for h in map(str, range(24)):
        A = [moy(P, None, h) for P in tous.values()]
        A = [x for x in A if x[0]]
        n = statistics.median(x[0] for x in A) if A else 0
        g = 1 + (statistics.median(x[1] for x in A) - 1) * n / (n + K_TOUS) if A else 1
        for c in ('es', 'ew', 'vs', 'vw'):
            B = [x for x in (moy(P, c, h) for P in tous.values()) if x[0]]
            n = statistics.median(x[0] for x in B) if B else 0
            commun[c, h] = (n * statistics.median(x[1] for x in B) + K_TOUS * g) / (n + K_TOUS) if B else g

    def brut(o, c, h):
        P, base, k = tous.get(o, {}), commun[c, h], K_OBJET
        if prior and prior.get(o):
            base, k = 1 + prior[o][int(h)] / 100, FORCE_ACQUIS
        nt, mt = moy(P, None, h)
        base = (nt * mt + 2 * k * base) / (nt + 2 * k)   # d'abord toutes les journées de l'objet
        n, m = moy(P, c, h)
        return (n * m + k * base) / (n + k), n
    cache = {}

    def f(o, c, h):
        if (o, c) not in cache:
            B = [brut(o, c, str(x)) for x in range(24)]
            m = sum(b[0] for b in B) / 24 or 1
            cache[o, c] = [(b[0] / m, b[1]) for b in B]
        return cache[o, c][h]
    return f


def semaine(jours, memo, hier):
    """Prix moyens par jour -> écart de chaque jour de la semaine à la moyenne des 7 jours autour, par période."""
    fig = memo.setdefault('w', {})
    prov = {}
    for j, v in sorted(jours.items()):
        if j > hier or memo.get('wt', '') >= j:
            continue
        d = dt.date.fromisoformat(j)
        for k in (3, 2, 1):
            A = [jours.get((d + dt.timedelta(days=x)).isoformat()) for x in range(-k, k + 1)]
            if all(A) and (d + dt.timedelta(days=k)).isoformat() <= hier:
                cible = fig if k == 3 else prov
                c = cible.setdefault('v' if vacances(j) else 'e', {}).setdefault(str(d.weekday()), [0, 0])
                c[0] += 1
                c[1] += v / (sum(A) / len(A))
                if k == 3:
                    memo['wt'] = j
                break
    return fusion(fig, prov)


def calculer(prix, etat, quand):
    memo = etat.setdefault('prev', {})
    P, S, V, W = {}, {}, {}, {}
    hier = (quand.astimezone(UTC).date() - dt.timedelta(days=1)).isoformat()
    for o in prix['o']:
        m, h = memo.setdefault(o, {}), prix['h'].get(o, {})
        for nom, serie, sortie in (('p', {k: x[1] for k, x in etat.get('hp', {}).get(o, {}).items()}, P),
                                   ('s', h.get('s', {}), S), ('v', etat.get('hv', {}).get(o, {}), V)):
            prov, m[nom + 't'] = cumuler(m.setdefault(nom, {}), serie, m.get(nom + 't'))
            sortie[o] = fusion(m[nom], prov)
        W[o] = semaine(h.get('j', {}), m, hier)
    fp, fs, fv = profils(P, ACQUIS), profils(S, ACQUIS_STOCK), profils(V)
    H = [quand + dt.timedelta(hours=k) for k in range(1, 25)]
    C = [(contexte(t), t.astimezone(PARIS).hour) for t in H]
    recents = [quand - dt.timedelta(hours=k) for k in range(24)]

    def niveau(serie, f, o):
        """Valeur de fond : moyenne des 24 dernières heures, une fois l'effet de l'heure retiré, avec plus de poids au récent."""
        s = p = 0
        for k, t in enumerate(recents):
            x = serie.get(t.strftime('%Y-%m-%dT%H'))
            if x is not None:
                w = .85 ** k
                s += w * x / max(.2, f(o, contexte(t), t.astimezone(PARIS).hour)[0])
                p += w
        return s / p if p else None

    def commune_semaine(per, j):
        A = [x[per][j] for x in W.values() if x.get(per, {}).get(j)]
        if not A:
            return 1
        n = statistics.median(a[0] for a in A)
        return 1 + (statistics.median(a[1] / a[0] for a in A) - 1) * n / (n + 3)
    CW = {(per, str(j)): commune_semaine(per, str(j)) for per in 'ev' for j in range(7)}
    sortie = {}
    for o, d in prix['o'].items():
        if not d.get('p'):
            continue
        hp = {k: x[0] for k, x in etat.get('hp', {}).get(o, {}).items()}
        np_, ns, nv = niveau(hp, fp, o) or d.get('p'), niveau(prix['h'].get(o, {}).get('s', {}), fs, o), niveau(etat.get('hv', {}).get(o, {}), fv, o)
        ent = lambda n, f: [round(n * f(o, c, h)[0]) for c, h in C] if n is not None else []
        x = {'p': [round(np_ * fp(o, c, h)[0], 3 if np_ < 1 else 2) for c, h in C], 's': ent(ns, fs), 'v': ent(nv, fv),
             'n': round(sum(fp(o, c, h)[1] for c, h in C) / 24, 1), 'ns': round(sum(fs(o, c, h)[1] for c, h in C) / 24, 1), 'w': {}}
        if ACQUIS.get(o):
            x['a'] = 1
        for per in 'ev':
            n = [W[o].get(per, {}).get(str(j), [0, 0]) for j in range(7)]
            r = [(a[1] + 3 * CW[per, str(j)]) / (a[0] + 3) for j, a in enumerate(n)]
            m = sum(r) / 7
            x['w'][per] = [[round((y / m - 1) * 100, 1) for y in r], [a[0] for a in n]]
        sortie[o] = x
    p = quand.astimezone(PARIS)
    return {'t': quand.strftime('%Y-%m-%dT%H:%M:%SZ'), 'c': [c for c, _ in C], 'vac': vacances(p.strftime('%Y-%m-%d')), 'o': sortie}
