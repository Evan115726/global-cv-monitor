"""Private coverage diagnostics for the editor. No public page consumes these files."""
from collections import Counter
import datetime as dt
import json
import os
from pathlib import Path

# Natural-language queries are discovery hints. Only an editor with web
# access executes them and verifies the original page and dates.
REGIONAL = {
    '欧洲': ['Polska ciężarówki autobusy przetarg zamówienie', 'Norge Sverige elbuss lastbil upphandling',
           'Deutschland Elektro-Lkw Linienbusse Ausschreibung Auftrag', 'France poids lourds autocars aide financement',
           'España licitación autobuses camiones eléctricos', 'Romania autobuze camioane licitație'],
    '澳新': ['Australia zero emission bus manufacturing tender heavy truck', 'New Zealand bus fleet electric truck depot charging'],
    '东南亚': ['ไทย รถบรรทุก รถโดยสาร ไฟฟ้า ส่งมอบ', 'Việt Nam xe tải xe buýt lắp ráp',
            'Indonesia truk bus perakitan pengadaan', 'Philippines modern jeepney tender fleet',
            'Malaysia bas elektrik lori pemasangan tempatan'],
    '南亚': ['India e-bus procurement electric truck tenders GCC', 'Pakistan truck bus local assembly CKD tender',
           'Bangladesh commercial vehicles bus chassis tender'],
    '中东': ['السعودية حافلات شاحنات مصنع توريد', 'الإمارات توريد حافلات شاحنات كهربائية',
           'Türkiye otobüs kamyon ihale üretim', 'UAE Saudi Arabia truck assembly dealer workshop'],
    '非洲': ['Algérie montage fabrication camions autobus usine', 'مصر تجميع شاحنات أتوبيسات مصنع',
           'Kenya assembly electric buses local truck plant', 'Nigeria Ghana truck bus assembly CNG delivery',
           'South Africa fleet procurement trucks buses local assembly', 'Maroc appels offres autobus poids lourds'],
    '拉美': ['Brasil ônibus caminhões licitação montagem', 'Argentina camiones colectivos producción concesionarios',
           'Colombia buses eléctricos licitación flota', 'Chile buses camiones eléctricos entrega',
           'Perú buses camiones concesionario ensamblaje', 'México tractocamiones autobuses planta'],
    '北美': ['US transit agency awarded buses refuse truck fleet order', 'Canada autobus électriques camions assemblage achat'],
    '中亚及独联体': ['Казахстан Узбекистан сборка грузовиков автобусов завод', 'O‘zbekiston avtobus yuk avtomobili ishlab chiqarish',
               'Кыргызстан Беларусь поставка автобусов грузовиков сборка']
}
TOPICS = [
    'site:ted.europa.eu bus fleet refuse collection truck contract award',
    'site:gem.gov.in electric buses truck bid municipal vehicles',
    'site:eprocure.gov.in bus chassis garbage tipper tender',
    'site:europa.eu commercial vehicle battery origin public procurement industrial accelerator',
    'site:gov.uk OR site:gov.au OR site:dot.gov commercial vehicle emissions import regulations',
    'site:gov.dz OR site:invest.gov.kz OR site:go.ke truck assembly usine montage camions',
    '中国商用车 海外 组装 KD 投产 经销商 售后 配件中心',
    'electric truck operational leasing residual value fleet financing',
    'electric bus truck depot megawatt charging hydrogen fuel cell battery swap',
    'municipal waste collection trucks fleet tender contract award',
    'bus chassis truck CKD local assembly investment industrial park',
    'site:mitsubishi-fuso.com OR site:isuzu.co.jp truck bus press release'
]


def rolling_failures(cache, status, save):
    directory = Path(os.environ.get('CV_MONITOR_STATE_DIR') or cache)
    path = directory / 'cv-monitor-failures.json'
    if directory != cache and directory.resolve().is_relative_to(cache.parent.resolve()):
        raise ValueError('Keep CV_MONITOR_STATE_DIR outside the checkout')
    old = json.loads(path.read_text('utf-8')) if path.exists() else {}
    failed = dict.fromkeys(status['failed'], 0)
    failed.update({'search:' + name:0 for name in status['searchFailures']})
    for key in failed:
        failed[key] = old.get(key, 0) + 1
    save(path, failed)
    return {k:v for k,v in failed.items() if v >= 2}


def report(cache, cat, history, status, slot, save):
    today = dt.date.fromisoformat(status['checkedAt'][:10])
    by_region = {r:Counter() for r in cat['regions']}
    stale = []
    for name, stats in status['sources'].items():
        region = stats['region']
        total = by_region.setdefault(region, Counter())
        total.update({k:v for k,v in stats.items() if k != 'region'})
        total['sources'] += 1
        total['failed'] += int(name in status['failed'])
        if stats['tried'] and not stats['dated']:
            stale.append(name)
    countries, companies = set(), set()
    published = {}
    for item in history:
        age = (today - dt.date.fromisoformat(item['published'])).days
        if 0 <= age < 30:
            companies.update(item['companies'])
            published.setdefault(item['published'], Counter())[item['region']] += 1
            if age < 7:
                countries.update(item['countries'])
    gaps = {r:[c for c in names.split() if c not in countries] for r,names in cat['regions'].items()}
    firms = [name for name in [*cat['china'], *cat['foreign']] if name not in companies]
    report = dict(checkedAt=status['checkedAt'], bySourceRegion=by_region,
                  publishedByEventRegion=published, countriesWithoutPublication7d=gaps,
                  companiesWithoutPublication30d=firms, triedWithoutDatedArticle=stale,
                  deferred=status['deferred'])
    try:
        report['repeatedFailures'] = rolling_failures(cache, status, save)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        report['stateWarning'] = type(exc).__name__
    save(cache/'coverage.json',report)

    def cycle(items, count):
        return [items[(slot*count+i) % len(items)] for i in range(min(count,len(items)))]

    tasks = []
    def add(group, query):
        tasks.append(dict(group=group, query=query, prioritizeSince=(today-dt.timedelta(days=3)).isoformat(),
                          catchUpSince=(today-dt.timedelta(days=29)).isoformat(), through=today.isoformat()))
    for region, queries in REGIONAL.items():
        for query in cycle(queries, 2):
            add(region, query)
        for country in cycle(gaps[region], 1):
            add(region, country+' 商用车 客车 卡车 采购 组装 交付')
    for query in TOPICS[:4] + cycle(TOPICS[4:], 4):
        add('专题',query)
    for name in cycle(firms, 6):
        aliases = cat['china'].get(name) or cat['foreign'][name]
        add('企业', f'{name} {aliases} trucks buses overseas assembly fleet')
    save(cache/'search-plan.json', tasks)


def staged(history, result):
    previous = {r['id']:r for r in history['items']}
    after = result['items'] if result else []
    return dict(newByEventRegion=Counter(r['region'] for r in after if r['id'] not in previous),
                revisedByEventRegion=Counter(r['region'] for r in after
                                             if r['id'] in previous and r != previous[r['id']]))
