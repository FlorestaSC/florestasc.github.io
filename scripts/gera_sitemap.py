#!/usr/bin/env python3
"""Gera sitemap.xml e robots.txt do site do FlorestaSC (https://floresta.sc.gov.br).

Uso: python3 gera_sitemap.py [pasta_do_site]   (padrão: pasta atual)

- Lista as páginas .html em português (raiz), inglês (en/) e espanhol (es/).
- Deixa de fora 404.html e páginas de teste/rascunho (nomes com teste, rascunho, draft, test, tmp, placeholder).
- <lastmod> = data do último commit que alterou o arquivo (git); sem git, a data de modificação do arquivo.
- Cada página traz as versões nos outros idiomas (hreflang pt, en, es e x-default = português).
- Também corrige, no <head> das páginas, os links de idioma (rel="alternate") que ainda apontam
  para o endereço antigo (florestasc-furb.github.io), para que fiquem iguais ao sitemap.
- Põe em cada página o <link rel="canonical"> com o endereço principal dela.
"""
import os, re, sys, subprocess, datetime
from xml.sax.saxutils import escape

BASE = 'https://floresta.sc.gov.br/'
ANTIGO = 'https://florestasc-furb.github.io/'
LANGS = {'pt': '', 'en': 'en/', 'es': 'es/'}
FORA = re.compile(r'(^404\.html$|^google[0-9a-f]+\.html$|teste|test|rascunho|draft|tmp|placeholder)', re.I)

raiz = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')


def paginas(pasta):
    d = os.path.join(raiz, pasta)
    if not os.path.isdir(d):
        return set()
    return {f for f in os.listdir(d) if f.endswith('.html') and not FORA.search(f)}


def noindex(caminho):
    t = open(caminho, encoding='utf-8').read()
    return bool(re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', t, re.I))


def lastmod(rel):
    try:
        out = subprocess.run(['git', '-C', raiz, 'log', '-1', '--format=%cs', '--', rel],
                             capture_output=True, text=True, check=True).stdout.strip()
        if out:
            return out
    except Exception:
        pass
    ts = os.path.getmtime(os.path.join(raiz, rel))
    return datetime.date.fromtimestamp(ts).isoformat()


def url(lang, nome):
    if nome == 'index.html':
        return BASE + LANGS[lang]          # página inicial: endereço da pasta
    return BASE + LANGS[lang] + nome


por_lang = {l: paginas(p) for l, p in LANGS.items()}
todas = sorted(set().union(*por_lang.values()), key=lambda n: (n != 'index.html', n))
avisos = []

linhas = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"',
          '        xmlns:xhtml="http://www.w3.org/1999/xhtml">']
total = 0
for nome in todas:
    versoes = {l: nome for l in LANGS if nome in por_lang[l]
               and not noindex(os.path.join(raiz, LANGS[l], nome))}
    for l in LANGS:
        if nome in por_lang[l] and l not in versoes:
            avisos.append(f'noindex: {LANGS[l]}{nome} (fora do sitemap)')
    for l in versoes:
        linhas.append('  <url>')
        linhas.append(f'    <loc>{escape(url(l, nome))}</loc>')
        linhas.append(f'    <lastmod>{lastmod(LANGS[l] + nome)}</lastmod>')
        if len(versoes) > 1:
            for l2 in versoes:
                linhas.append(f'    <xhtml:link rel="alternate" hreflang="{l2}" href="{escape(url(l2, nome))}"/>')
            if 'pt' in versoes:
                linhas.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{escape(url("pt", nome))}"/>')
        linhas.append('  </url>')
        total += 1
linhas.append('</urlset>')
open(os.path.join(raiz, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(linhas) + '\n')

open(os.path.join(raiz, 'robots.txt'), 'w', encoding='utf-8').write(
    'User-agent: *\nAllow: /\n\nSitemap: ' + BASE + 'sitemap.xml\n')

# links de idioma no <head> das páginas: endereço antigo -> domínio atual
corrigidas = 0
for l, p in LANGS.items():
    for nome in por_lang[l]:
        c = os.path.join(raiz, p, nome)
        t = open(c, encoding='utf-8').read()
        t2 = re.sub(r'(<link rel="alternate" hreflang="[a-z-]+" href=")' + re.escape(ANTIGO), r'\1' + BASE, t)
        # endereço principal (canonical) de cada página, sem index.html nem ?v=
        can = f'<link rel="canonical" href="{url(l, nome)}">'
        if 'rel="canonical"' in t2:
            t2 = re.sub(r'<link rel="canonical"[^>]*>', can, t2, count=1)
        else:
            t2 = re.sub(r'(<link rel="alternate" hreflang=)', can + r'\1', t2, count=1) if 'hreflang=' in t2 \
                 else t2.replace('</head>', can + '\n</head>', 1)
        t2 = t2.replace(BASE + 'index.html"', BASE + '"').replace(BASE + 'en/index.html"', BASE + 'en/"') \
               .replace(BASE + 'es/index.html"', BASE + 'es/"')
        if t2 != t:
            open(c, 'w', encoding='utf-8').write(t2)
            corrigidas += 1

print(f'sitemap.xml: {total} endereços ({", ".join(f"{l}: {len(v)}" for l, v in por_lang.items())})')
print(f'robots.txt: ok · páginas com cabeçalho atualizado (idioma/canonical): {corrigidas}')
for a in avisos:
    print('AVISO', a)
