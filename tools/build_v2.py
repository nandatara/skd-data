#!/usr/bin/env python3
"""Build the v2 data for the Sanskrit dictionary app (skd-web/v2) from the files in dictionaries/.

    python tools/build_v2.py                 (from the root of skd-data; writes v2/)

It reads the existing dictionaries (unchanged; the current app keeps working) and writes:

  v2/catalog.json          the dictionaries: code, name, title, year, group, language, entry count,
                           and where each dictionary's text chunks start
  v2/index/sa.json         the boundaries of the Sanskrit headword shards
  v2/index/sa-N.json       shard N: rows [slp1, devanagari, refs], refs = "mw:12,13|ap90:7"
  v2/index/en.json, en-N   the same for the English headwords of the English–Sanskrit dictionaries
  v2/text/CODE/N.json      chunk N of a dictionary's entries: {id: entry}
  v2/forms/nouns.json      ending rules for nouns and pronouns (from Calculator+'s Subanta engine)
  v2/forms/roots.json      the roots of Calculator+'s Dhātupāṭha with reference, gaṇa and padas
  v2/forms/v.json, v-N     verb forms → root and grammatical description: every form that Calculator+'s
                           Tinanta engine derives for the roots of its Dhātupāṭha (tools/verb_forms.jsonl),
                           and the present and future systems built from Apte's principal parts

Rows are sorted by a 'loose' key (vowel length, retroflex/dental, sibilants and nasals ignored) and then
in Sanskrit alphabetical order, so that a search for 'rama' or 'krishna' finds rāma and kṛṣṇa, and one shard
holds all the spellings that differ only in those ways. A lookup downloads one index shard (~100 KB) and
one text chunk (~120 KB) per dictionary opened, instead of whole dictionary files of up to 15 MB.
"""
import json, os, re, glob, math, sys, time

SRC = 'dictionaries'
OUT = 'v2'
SHARD_BYTES = 100_000
CHUNK_BYTES = 120_000

# ------------------------------------------------------------------ the catalogue
# group, code, short name, title, year, headword language. Corrected from the current app's labels:
# mw72 is the 1872 first edition of Monier-Williams and mw the 1899 edition; ccs is Sanskrit–German,
# bop Latin, vei the Vedic Index of Macdonell and Keith.
GROUPS = [
    ('sa-en', 'Sanskrit–English'),
    ('sa-hi', 'Sanskrit–Hindi'),
    ('sa-sa', 'Sanskrit–Sanskrit'),
    ('kosa', 'Kośas (thesauri)'),
    ('sa-eu', 'German, French and Latin'),
    ('special', 'Special subjects'),
    ('index', 'Encyclopaedias and indexes'),
    ('en-sa', 'English–Sanskrit'),
]
DICTS = [
    ('sa-en', 'mw', 'Monier-Williams', 'A Sanskrit-English Dictionary', '1899', 'sa'),
    ('sa-en', 'ap90', 'Apte', 'The Practical Sanskrit-English Dictionary', '1890', 'sa'),
    ('sa-en', 'mw72', 'Monier-Williams 1872', 'A Sanskrit-English Dictionary, first edition', '1872', 'sa'),
    ('sa-en', 'md', 'Macdonell', 'A Practical Sanskrit Dictionary', '1893', 'sa'),
    ('sa-en', 'cae', 'Cappeller', 'A Sanskrit-English Dictionary', '1891', 'sa'),
    ('sa-en', 'shs', 'Śabda-Sāgara', 'Shabda-Sagara Sanskrit-English Dictionary', '1900', 'sa'),
    ('sa-en', 'wil', 'Wilson', 'A Dictionary in Sanscrit and English', '1832', 'sa'),
    ('sa-en', 'ben', 'Benfey', 'A Sanskrit-English Dictionary', '1866', 'sa'),
    ('sa-en', 'gst', 'Goldstücker', 'A Dictionary in Sanskrit and English', '1856', 'sa'),
    ('sa-en', 'lan', 'Lanman', 'Sanskrit Reader Vocabulary', '1884', 'sa'),
    ('sa-hi', 'aptehindi', 'Apte Hindi', 'संस्कृत-हिन्दी शब्दकोश', '', 'sa'),
    ('sa-sa', 'skd', 'Śabdakalpadruma', 'Śabdakalpadruma of Rādhākāntadeva', '1886', 'sa'),
    ('sa-sa', 'vcp', 'Vācaspatyam', 'Vācaspatyam of Tārānātha Tarkavācaspati', '1873', 'sa'),
    ('sa-sa', 'bharati', 'Bharati', 'Sanskrit-Sanskrit dictionary', '', 'sa'),
    ('kosa', 'amara', 'Amarakośa', 'Nāmaliṅgānuśāsana of Amarasiṃha', '', 'sa'),
    ('kosa', 'yaadavakosha', 'Vaijayantī', 'Vaijayantīkośa of Yādavaprakāśa', '', 'sa'),
    ('kosa', 'armh', 'Abhidhānaratnamālā', 'Abhidhānaratnamālā of Halāyudha', '1861', 'sa'),
    ('sa-eu', 'pwg', 'Böhtlingk–Roth', 'Sanskrit-Wörterbuch (the Petersburg dictionary)', '1855', 'sa'),
    ('sa-eu', 'pw', 'Böhtlingk', 'Sanskrit-Wörterbuch in kürzerer Fassung', '1879', 'sa'),
    ('sa-eu', 'ccs', 'Cappeller (German)', 'Sanskrit-Wörterbuch', '1887', 'sa'),
    ('sa-eu', 'sch', 'Schmidt', 'Nachträge zum Sanskrit-Wörterbuch', '1928', 'sa'),
    ('sa-eu', 'gra', 'Grassmann', 'Wörterbuch zum Rig-Veda', '1873', 'sa'),
    ('sa-eu', 'bur', 'Burnouf', 'Dictionnaire classique sanscrit-français', '1866', 'sa'),
    ('sa-eu', 'stc', 'Stchoupak', 'Dictionnaire sanskrit-français', '1932', 'sa'),
    ('sa-eu', 'bop', 'Bopp', 'Glossarium Sanscritum (Latin)', '1847', 'sa'),
    ('special', 'bhs', 'Edgerton', 'Buddhist Hybrid Sanskrit Dictionary', '1953', 'sa'),
    ('special', 'abhyankar', 'Abhyankar', 'A Dictionary of Sanskrit Grammar', '1961', 'sa'),
    ('special', 'krm', 'Kṛdantarūpamālā', 'Kṛdantarūpamālā', '1965', 'sa'),
    ('special', 'ieg', 'Epigraphical Glossary', 'Indian Epigraphical Glossary (Sircar)', '1966', 'sa'),
    ('special', 'pgn', 'Gupta Inscriptions', 'Personal and Geographical Names in the Gupta Inscriptions', '1978', 'sa'),
    ('index', 'vei', 'Vedic Index', 'Vedic Index of Names and Subjects (Macdonell and Keith)', '1912', 'sa'),
    ('index', 'pe', 'Puranic Encyclopaedia', 'Puranic Encyclopaedia (Vettam Mani)', '1975', 'sa'),
    ('index', 'pui', 'Purāṇa Index', 'The Purāṇa Index', '1951', 'sa'),
    ('index', 'mci', 'Mahābhārata Cultural Index', 'Mahābhārata Cultural Index', '1993', 'sa'),
    ('index', 'inm', 'Mahābhārata Name Index', 'An Index to the Names in the Mahābhārata (Sörensen)', '1904', 'sa'),
    ('index', 'acc', 'Catalogus Catalogorum', "Aufrecht's Catalogus Catalogorum", '1891', 'sa'),
    ('en-sa', 'mwe', 'Monier-Williams English', 'A Dictionary, English and Sanskrit', '1851', 'en'),
    ('en-sa', 'ae', 'Apte English', "The Student's English-Sanskrit Dictionary", '1884', 'en'),
    ('en-sa', 'bor', 'Borooah', 'English-Sanskrit Dictionary', '1877', 'en'),
]
# Sanskrit–Sanskrit dictionaries list nouns in the nominative (रामः, रामं): index them under the stem too
NOMINATIVE_HEADWORDS = {'skd', 'vcp', 'bharati'}

# ------------------------------------------------------------------ Devanagari → SLP1
V = {'अ': 'a', 'आ': 'A', 'इ': 'i', 'ई': 'I', 'उ': 'u', 'ऊ': 'U', 'ऋ': 'f', 'ॠ': 'F', 'ऌ': 'x', 'ॡ': 'X',
     'ए': 'e', 'ऐ': 'E', 'ओ': 'o', 'औ': 'O', 'ऍ': 'e', 'ऑ': 'o'}
M = {'ा': 'A', 'ि': 'i', 'ी': 'I', 'ु': 'u', 'ू': 'U', 'ृ': 'f', 'ॄ': 'F', 'ॢ': 'x', 'ॣ': 'X',
     'े': 'e', 'ै': 'E', 'ो': 'o', 'ौ': 'O', 'ॅ': 'e', 'ॉ': 'o'}
C = {'क': 'k', 'ख': 'K', 'ग': 'g', 'घ': 'G', 'ङ': 'N', 'च': 'c', 'छ': 'C', 'ज': 'j', 'झ': 'J', 'ञ': 'Y',
     'ट': 'w', 'ठ': 'W', 'ड': 'q', 'ढ': 'Q', 'ण': 'R', 'त': 't', 'थ': 'T', 'द': 'd', 'ध': 'D', 'न': 'n',
     'प': 'p', 'फ': 'P', 'ब': 'b', 'भ': 'B', 'म': 'm', 'य': 'y', 'र': 'r', 'ल': 'l', 'व': 'v', 'ळ': 'L',
     'श': 'S', 'ष': 'z', 'स': 's', 'ह': 'h'}
NUKTA = {'\u0958': 'क', '\u0959': 'ख', '\u095a': 'ग', '\u095b': 'ज', '\u095c': 'ड', '\u095d': 'ढ', '\u095e': 'फ', '\u095f': 'य'}   # precomposed nukta letters → base
OTHER = {'ं': 'M', 'ः': 'H', 'ँ': '~', 'ऽ': "'", 'ॐ': 'oM'}
DROP = re.compile('[\u0951-\u0954\u0900\uA8E0-\uA8F1\u1CD0-\u1CFF\u200c\u200d\u0964\u0965\u093c]')

def dev2slp(s):
    s = DROP.sub('', s)
    for k, v in NUKTA.items(): s = s.replace(k, v)
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch in C:
            out.append(C[ch]); nx = s[i + 1] if i + 1 < n else ''
            if nx == '्': i += 2; continue
            if nx in M: out.append(M[nx]); i += 2; continue
            out.append('a'); i += 1; continue
        if ch in V: out.append(V[ch])
        elif ch in M: out.append(M[ch])
        elif ch in OTHER: out.append(OTHER[ch])
        elif ch == '्': pass
        elif ch.isspace() or ch in '-–—': pass
        elif '\u0966' <= ch <= '\u096f': out.append(str(ord(ch) - 0x966))
        elif ch.isascii() and ch.isalnum(): out.append(ch)
        i += 1
    return ''.join(out)

CLASS_NASAL = {**{c: 'N' for c in 'kKgG'}, **{c: 'Y' for c in 'cCjJ'}, **{c: 'R' for c in 'wWqQ'},
               **{c: 'n' for c in 'tTdD'}, **{c: 'm' for c in 'pPbB'}}
def norm_slp(s):
    """anusvara before a stop is written as the class nasal (अंग = अङ्ग); candrabindu and avagraha dropped"""
    s = s.replace('~', '').replace("'", '')
    return re.sub(r'M(?=([kKgGcCjJwWqQtTdDpPbB]))', lambda m: CLASS_NASAL[m.group(1)], s)

LOOSE = str.maketrans({'A': 'a', 'I': 'i', 'U': 'u', 'F': 'f', 'X': 'x', 'w': 't', 'W': 'T', 'q': 'd', 'Q': 'D',
                       'R': 'n', 'N': 'n', 'Y': 'n', 'M': 'm', 'S': 's', 'z': 's', 'H': 'h', 'L': 'l'})
def loose(s):
    """the search key: vowel length, retroflex/dental, sibilants and nasals ignored; ṛ read as 'ri'"""
    return s.translate(LOOSE).replace('f', 'ri').replace('x', 'lri')

ORDER = "aAiIuUfFxXeEoOMHkKgGNcCjJYwWqQRtTdDnpPbBmyrlLvSzsh"
RANK = {c: i for i, c in enumerate(ORDER)}
def collate(s): return tuple(RANK.get(c, 99) for c in s)

# ------------------------------------------------------------------ reading the sources
def load(path):
    with open(path, encoding='utf-8') as f: return json.load(f)

def read_regular(code):
    """→ (words {headword: [ids]}, text {id: entry})"""
    if os.path.exists(f'{SRC}/{code}.json'):
        d = load(f'{SRC}/{code}.json'); data = d.get('data', d)
        words = data.get('words', {}); text = data.get('text', {})
    else:
        d = load(f'{SRC}/{code}-0.json'); data = d.get('data', d)
        words = data.get('words', data); text = {}
        for f in sorted(glob.glob(f'{SRC}/{code}-[1-9]*.json')):
            c = load(f); c = c.get('data', c); text.update(c.get('text', c))
    out_w = {hw: [i.strip() for i in str(ids).split(',') if i.strip()] for hw, ids in words.items()}
    out_t = {}
    for k, v in text.items():
        if isinstance(v, list): out_t[k] = [v[0], v[1] if len(v) > 1 else '']
        else: out_t[k] = v
    return out_w, out_t

def read_abhyankar():
    d = load(f'{SRC}/abhyankar.json')['data']; words, text, n = {}, {}, 0
    for hw, defs in d.items():
        for t in defs: n += 1; text[str(n)] = t; words.setdefault(hw, []).append(str(n))
    return words, text

def read_kosa(code):
    """one entry per word of a verse: {k: 'kosa', n: verse number, v: verse, g: gender, a: meaning, s: synonyms}"""
    d = load(f'{SRC}/{code}.json')['data']; words, text, n = {}, {}, 0
    for verse in d:
        for w in verse.get('words', []):
            n += 1
            text[str(n)] = {'k': 'kosa', 'n': verse.get('num', ''), 'v': verse.get('text', ''), 'g': w.get('linga', ''),
                            'a': w.get('artha', ''), 's': w.get('synonyms', [])}
            words.setdefault(w['word'], []).append(str(n))
    return words, text

def read(code):
    if code == 'abhyankar': return read_abhyankar()
    if code in ('amara', 'yaadavakosha'): return read_kosa(code)
    return read_regular(code)

# ------------------------------------------------------------------ writing
def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    s = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    with open(path, 'w', encoding='utf-8') as f: f.write(s)
    return len(s.encode('utf-8'))

def write_text(code, text):
    """chunks of about CHUNK_BYTES in id order; returns the first id of each chunk"""
    ids = sorted(text, key=lambda k: int(k) if k.isdigit() else 10**12)
    starts, chunk, size, k, total = [], {}, 0, 0, 0
    for i in ids:
        e = text[i]; b = len(json.dumps(e, ensure_ascii=False).encode('utf-8')) + len(i) + 4
        if chunk and size + b > CHUNK_BYTES:
            total += dump(f'{OUT}/text/{code}/{k}.json', chunk); k += 1; chunk, size = {}, 0
        if not chunk: starts.append(int(i) if i.isdigit() else 0)
        chunk[i] = e; size += b
    if chunk: total += dump(f'{OUT}/text/{code}/{k}.json', chunk)
    return starts, total

def write_index(name, rows, key):
    """rows sorted by key; shards of about SHARD_BYTES; v2/index/NAME.json lists each shard's first key"""
    shards, cur, size, firsts = [], [], 0, []
    for r in rows:
        b = len(json.dumps(r, ensure_ascii=False).encode('utf-8')) + 1
        if cur and size + b > SHARD_BYTES and key(r) != key(cur[-1]):   # never split one loose key
            shards.append(cur); cur, size = [], 0
        cur.append(r); size += b
    if cur: shards.append(cur)
    total = 0
    for k, s in enumerate(shards):
        firsts.append(key(s[0])); total += dump(f'{OUT}/index/{name}-{k}.json', s)
    dump(f'{OUT}/index/{name}.json', {'shards': len(shards), 'first': firsts, 'rows': len(rows)})
    return len(shards), total


# ------------------------------------------------------------------ inflected forms
LAKARAS = ['law', 'liw', 'luw', 'lfw', 'low', 'laN', 'viDiliN', 'ASIrliN', 'luN', 'lfN']

def noun_rules():
    """ending rules from model paradigms: a form ending in f comes from a stem ending in s (case.number.gender)"""
    path = 'tools/noun_paradigms.json'
    if not os.path.exists(path): return []
    G = {'PUMS': 'm', 'STRI': 'f', 'NAPUMSAKA': 'n'}
    rules = {}
    for p in load(path):
        S, g = p['s'], G[p['g']]
        for ci, forms in enumerate(p['cells']):
            for F in forms:
                if F == S: continue
                k = 0
                while k < min(len(S), len(F)) and S[k] == F[k]: k += 1
                full = k == 0 or k < len(S) - 2              # the stem itself changes (pronouns, irregulars): match the whole form
                key = (F, S, True) if full else (F[k:], S[k:], False)
                if not key[0]: continue
                r = rules.setdefault(key, {})
                r.setdefault(S, set()).add(f'{ci // 3}.{ci % 3}.{g}')
    # each rule keeps its labels per model stem, so that a candidate stem gets only the labels of models that end like it
    out = [{'f': f, 's': st, 'full': full, 'ml': [[m] + sorted(ls) for m, ls in sorted(r.items())]} for (f, st, full), r in rules.items()]
    out.sort(key=lambda r: (-len(r['f']), r['f']))
    return out

def engine_paradigms():
    path = 'tools/verb_forms.jsonl'
    if not os.path.exists(path): return []
    return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]

def thematic_rules(pars):
    """how the present and future systems of a thematic verb are built from its 3rd singular, read from the
    engine's paradigms of BU (parasmaipada) and sparD (ātmanepada)"""
    by = {(p['root'], p['lak'], p['pada']): p['cells'] for p in pars if p['cells'] and p['root'] in ('BU', 'sparD') and p['gana'] == 1}
    rules = []
    for root, pada in (('BU', 'P'), ('sparD', 'A')):
        for base_lak, laks in (('law', ('law', 'laN', 'low', 'viDiliN')), ('lfw', ('lfw', 'lfN'))):
            base = by.get((root, base_lak, pada))
            if not base: continue
            b3 = base[0][0]
            for lak in laks:
                cells = by.get((root, lak, pada))
                if not cells: continue
                for ci, forms in enumerate(cells):
                    for F in forms:
                        aug = lak in ('laN', 'lfN')
                        G2 = F[1:] if aug and F.startswith('a') else F
                        k = 0
                        while k < min(len(b3), len(G2)) and b3[k] == G2[k]: k += 1
                        rules.append({'base': base_lak, 'pada': pada, 's': b3[k:], 'f': G2[k:], 'aug': aug, 'lak': lak, 'cell': ci})
    return rules

VRDDHI = {'a': 'A', 'A': 'A', 'i': 'E', 'I': 'E', 'e': 'E', 'u': 'O', 'U': 'O', 'o': 'O', 'f': 'Ar', 'E': 'E', 'O': 'O'}
def augment(stem): return VRDDHI[stem[0]] + stem[1:] if stem and stem[0] in VRDDHI else 'a' + stem

def apte_parts():
    """(root, gaṇa, form, kind) from Apte's '{cNc} P. (गच्छति, जगाम, …)' groups"""
    words, text = read('ap90'); out = []
    for hw, ids in words.items():
        root = norm_slp(dev2slp(hw))
        for i in ids:
            t = text[i][0] if isinstance(text[i], list) else text[i]
            if not re.search(r'\{c\d+c\}', t[:200]): continue
            for m in re.finditer(r'\{c(\d+)c\}\s*([PAU])\.?[^({]{0,40}?\(([^)]*)\)', t[:1500]):
                gana, marker = int(m.group(1)), None
                for tok in re.split(r'[,;]', m.group(3)):
                    tok = tok.strip().strip('-–— ')
                    low = tok.lower()
                    for mk in ('desid', 'freq', 'caus', 'pass'):
                        if mk in low: marker = mk
                    w = re.findall(r'[\u0900-\u097F]+(?:-[\u0900-\u097F]+)?', tok)
                    if not w: continue
                    for word in w[:1] if marker is None else w:
                        forms = [word]
                        if '-' in word:                      # बोधति-ते = बोधति, बोधते; करोति-कुरुते
                            x, y = word.split('-', 1)
                            forms = [x, y if len(y) > 2 else x[:len(x) - len(y)] + y]
                        for f in forms:
                            fs = norm_slp(dev2slp(f))
                            if len(fs) < 2: continue
                            if marker: kind = marker
                            elif re.search(r'(zy|sy)(ati|ate)$', fs): kind = 'fut'
                            elif re.search(r'(ati|ate|eti|oti|Ati|Iti|ti|te)$', fs) and not fs.startswith(('a', 'A')) or re.search(r'(ati|ate)$', fs): kind = 'pres'
                            elif fs.endswith(('tum', 'tuM')): kind = 'inf'
                            elif re.search(r'(ta|na|Ra|Ta|Da)$', fs): kind = 'ppp'
                            elif fs[0] in 'aA' and re.search(r'(t|d|It|Id|ta)$', fs): kind = 'aor'
                            else: kind = 'part'
                            out.append((root, gana, fs, kind))
    return out

def verb_rows():
    pars = engine_paradigms(); rows = {}
    def add(form, root, label, src):
        r = rows.setdefault((form, root), {'l': set(), 'src': set()}); r['l'].add(label); r['src'].add(src)
    for p in pars:
        if not p['cells']: continue
        for ci, forms in enumerate(p['cells']):
            for f in forms: add(norm_slp(f), p['root'], f"{p['lak']}.{p['pada']}.{ci}", 'e')
    rules = thematic_rules(pars)
    for root, gana, fs, kind in apte_parts():
        if kind in ('pres', 'fut') and re.search(r'(ati|ate)$', fs):
            pada = 'P' if fs.endswith('ti') else 'A'
            base = 'law' if kind == 'pres' else 'lfw'
            for r in rules:
                if r['base'] != base or r['pada'] != pada or not fs.endswith(r['s']): continue
                stem = fs[:len(fs) - len(r['s'])] + r['f']
                add(augment(stem) if r['aug'] else stem, root, f"{r['lak']}.{pada}.{r['cell']}", 'a')
        else:
            add(fs, root, kind, 'a')
    out = [[f, root, sorted(v['l'])] for (f, root), v in rows.items()]
    out.sort(key=lambda r: (loose(r[0]), collate(r[0])))
    return out

def write_roots():
    """forms/roots.json: root (SLP1) → [[Dhātupāṭha reference, gaṇa, padas]], for the conjugation tables"""
    path = 'tools/verb_forms.jsonl'
    if not os.path.exists(path): return 0
    roots = {}
    for line in open(path, encoding='utf-8'):
        p = json.loads(line)
        e = roots.setdefault(p['root'], {}).setdefault(p['ref'], [p['ref'], p['gana'], ''])
        if p['pada'] not in e[2]: e[2] = ''.join(sorted(e[2] + p['pada'], reverse=True))   # 'P', 'A' or 'PA'
    out = {r: sorted(v.values(), key=lambda e: [int(x) for x in e[0].split('.')]) for r, v in roots.items()}
    dump(f'{OUT}/forms/roots.json', out)
    return len(out)


def write_forms():
    nr = noun_rules()
    if nr: dump(f'{OUT}/forms/nouns.json', nr)
    vr = verb_rows()
    nv, vb = write_index_named('forms', 'v', vr, lambda r: loose(r[0])) if vr else (0, 0)
    print(f'Forms: {len(nr)} noun ending rules; {len(vr)} verb forms in {nv} shards ({vb / 1e6:.1f} MB); {write_roots()} roots')

def write_index_named(folder, name, rows, key):
    shards, cur, size = [], [], 0
    for r in rows:
        b = len(json.dumps(r, ensure_ascii=False).encode('utf-8')) + 1
        if cur and size + b > SHARD_BYTES and key(r) != key(cur[-1]): shards.append(cur); cur, size = [], 0
        cur.append(r); size += b
    if cur: shards.append(cur)
    total = sum(dump(f'{OUT}/{folder}/{name}-{k}.json', sh) for k, sh in enumerate(shards))
    dump(f'{OUT}/{folder}/{name}.json', {'shards': len(shards), 'first': [key(sh[0]) for sh in shards], 'rows': len(rows)})
    return len(shards), total

def main():
    t0 = time.time()
    if not os.path.isdir(SRC): sys.exit('Run this from the root of skd-data (the folder that has dictionaries/).')
    catalog = {'version': 2, 'built': time.strftime('%Y-%m-%d'), 'groups': [{'id': g, 'name': n} for g, n in GROUPS], 'dicts': []}
    sa, en = {}, {}            # key → {'dev': headword, 'refs': {code: [ids]}}
    text_bytes = 0
    for group, code, name, title, year, lang in DICTS:
        if not (os.path.exists(f'{SRC}/{code}.json') or os.path.exists(f'{SRC}/{code}-0.json')):
            print(f'  {code}: missing, skipped'); continue
        words, text = read(code)
        starts, tb = write_text(code, text); text_bytes += tb
        catalog['dicts'].append({'code': code, 'name': name, 'title': title, 'year': year, 'group': group, 'lang': lang,
                                 'headwords': len(words), 'entries': len(text), 'starts': starts})
        for hw, ids in words.items():
            if lang == 'en':
                k = re.sub(r'\s+', ' ', hw.strip().lower())
                if not k: continue
                row = en.setdefault(k, {'dev': hw.strip(), 'refs': {}})
                row['refs'].setdefault(code, []).extend(ids)
                continue
            s = norm_slp(dev2slp(hw))
            if not s: continue
            keys = [s]
            if code in NOMINATIVE_HEADWORDS and len(s) > 2 and s[-1] in 'HM' and s[-2] in 'aAiIuUfeEoO':
                keys.append(s[:-1])              # रामः, रामं → राम
            for k in keys:
                row = sa.setdefault(k, {'dev': None, 'refs': {}})
                if row['dev'] is None or (k == s and not row.get('own')): row['dev'] = hw; row['own'] = k == s
                lst = row['refs'].setdefault(code, [])
                for i in ids:
                    if i not in lst: lst.append(i)
        print(f'  {code:13s} {len(words):7d} headwords {len(text):7d} entries {len(starts):4d} chunks  ({time.time() - t0:.0f} s)', flush=True)
    refs = lambda r: '|'.join(f'{c}:{",".join(ids)}' for c, ids in r['refs'].items())
    sa_rows = sorted(([k, v['dev'], refs(v)] for k, v in sa.items()), key=lambda r: (loose(r[0]), collate(r[0])))
    en_rows = sorted(([k, v['dev'], refs(v)] for k, v in en.items()), key=lambda r: (re.sub('[^a-z]', '', r[0]), r[0]))
    ns, sb = write_index('sa', sa_rows, lambda r: loose(r[0]))
    ne, eb = write_index('en', en_rows, lambda r: re.sub('[^a-z]', '', r[0]))
    dump(f'{OUT}/catalog.json', catalog)
    write_forms()
    print(f'Sanskrit index: {len(sa_rows)} headwords in {ns} shards ({sb / 1e6:.1f} MB); English: {len(en_rows)} in {ne} shards ({eb / 1e6:.1f} MB)')
    print(f'Text: {text_bytes / 1e6:.1f} MB in {sum(len(d["starts"]) for d in catalog["dicts"])} chunks; {time.time() - t0:.0f} s')

if __name__ == '__main__':
    if '--forms' in sys.argv: write_forms()
    else: main()
