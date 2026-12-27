"""Contrôle la traduction : textes de en.json introuvables dans index.html, et lignes de l'appli où il reste du français.

Usage : python scripts/anglais.py
"""
import json, os, re

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
page = open(os.path.join(R, 'index.html'), encoding='utf-8').read()
T = dict(json.load(open(os.path.join(R, 'en.json'), encoding='utf-8')))
vus = set()


def rem(m):
    vus.add(m[0])
    return T[m[0]]


s = re.sub('|'.join(map(re.escape, sorted(T, key=len, reverse=True))), rem, page)
s = re.sub(r'<p class="n"><b>Versions? [^<]*\.</b>.*?</p>\n?', '', s)
for k in T:
    if k not in vus:
        print('INUTILISÉ :', k[:120])
fr = re.compile(r"[àâçéèêëîïôùûœ]|\b(le|la|les|des|du|un|une|pour|avec|dans|sur|prix|en vente|par|pas|est|ton|tes|mes|mon)\b", re.I)
for n, l in enumerate(s.split('\n'), 1):
    if re.match(r'\s*(//|\d+:\[|/\*|const O=)', l) or l.startswith(('<style', '<meta name="claude')):
        continue
    l = re.sub(r'(^|[;{} ])//.*$', '', re.sub(r'https?://\S+', '', l))
    # textes entre guillemets, ou entre balises
    for t in re.findall(r"'((?:[^'\\\n]|\\.)*)'|>([^<>{}`]+)<|`([^`]*)`", l):
        t = next(filter(None, t), '')
        if fr.search(re.sub(r'\$\{[^{}]*\}', '', t)) and ' ' in t.strip() + ' ':
            print(n, ':', t[:160])
