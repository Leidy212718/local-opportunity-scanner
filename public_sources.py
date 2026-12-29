"""Keyless research sources. Never persist raw responses or contact details."""
import json
import re
import time
from datetime import datetime, timezone
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DISTRICT = 'https://www.swfwmd.state.fl.us/epermitting/well-contractors'
OVERPASS = 'https://overpass-api.de/api/interpreter'
AGENT = 'LocalOpportunityScanner/1.0 (+https://github.com/Leidy212718/local-opportunity-scanner)'
TAGS = {
    'dentist': 'amenity=dentist', 'dentists': 'amenity=dentist',
    'plumber': 'craft=plumber', 'plumbing': 'craft=plumber',
    'electrician': 'craft=electrician', 'roofing': 'craft=roofer',
    'roofer': 'craft=roofer', 'landscaping': 'craft=gardener',
    'auto repair': 'shop=car_repair', 'hair salon': 'shop=hairdresser',
    'veterinarian': 'amenity=veterinary', 'painting': 'craft=painter',
}


def fetch(url, data=None):
    req = Request(url, data=data, headers={'User-Agent': AGENT})
    with urlopen(req, timeout=35) as response:
        body = response.read(4_000_001)
        if len(body) > 4_000_000:
            raise ValueError('response too large')
        return body.decode('utf-8', errors='replace')


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th'):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr':
            self.rows.append(self.row)


@lru_cache(maxsize=1)
def district_rows():
    table = Table()
    table.feed(fetch(DISTRICT))
    table.close()
    fields = ['doing business as name', 'city', 'state', 'phone']
    for i, row in enumerate(table.rows):
        header = [v.casefold() for v in row]
        if all(f in header for f in fields):
            indices = [header.index(f) for f in fields]
            break
    else:
        raise ValueError('registry table not found')
    output = []
    for row in table.rows[i+1:]:
        if len(row) > max(indices):
            name, city, state, phone = [row[j] for j in indices]
            if name and state.upper() == 'FL':
                output.append((name, city.casefold(), bool(re.search(r'\d{3}', phone))))
    if not output:
        raise ValueError('empty registry')
    return output


def wells(city):
    names = {}
    for name, town, contact in district_rows():
        if town == city.casefold():
            item = names.setdefault(name.casefold(), dict(name=name, profile=DISTRICT,
                                    contact_listed=False, listings=0))
            item['contact_listed'] |= contact
            item['listings'] += 1
    return list(names.values())


_last_request = 0


def mapped(city, state, service):
    global _last_request
    tag = TAGS.get(service.rstrip('s')) or TAGS.get(service)
    if tag:
        match = '[' + tag + ']'
    else:
        pattern = '[^a-z0-9]+'.join(re.findall('[a-z0-9]+', service))
        if not pattern:
            raise ValueError('no searchable service words')
        match = f'["name"~"{pattern}",i]'
    query = f'''[out:json][timeout:22];
area["ISO3166-2"="US-{state}"]->.state;
rel(area.state)[boundary=administrative][admin_level=8][name={json.dumps(city)}];
out ids;map_to_area->.town;
nwr(area.town){match}[name];out tags 50;'''
    time.sleep(max(0, 3 - (time.monotonic() - _last_request)))
    _last_request = time.monotonic()
    data = json.loads(fetch(OVERPASS, urlencode({'data': query}).encode()))
    if data.get('remark'):
        raise ValueError('incomplete map query')
    elements = data['elements']
    if sum('tags' not in e for e in elements) != 1:
        raise ValueError('city boundary missing or ambiguous')
    found = {}
    for e in elements:
        tags = e.get('tags', {})
        name = tags.get('name', '').strip()
        if not name:
            continue
        item = found.setdefault(name.casefold(), dict(name=name, listings=0, contact_listed=False,
            profile=f"https://www.openstreetmap.org/{e['type']}/{e['id']}"))
        item['listings'] += 1
        item['contact_listed'] |= any(tags.get(k) for k in ('website','phone','contact:phone','contact:website'))
    return list(found.values())


def collect(city, service):
    place = re.fullmatch(r'(.+?)[, ]+([A-Za-z]{2})', city.strip())
    if not place:
        return [{'status': 'Use US city, ST (example: Ocala, FL)', 'records': []}]
    town, state = place[1].strip(), place[2].upper()
    service = ' '.join(service.lower().split())
    sources = []
    if state == 'FL' and service in ('well drilling', 'water well drilling', 'well driller', 'well drillers'):
        sources.append((DISTRICT, lambda: wells(town)))
    sources.append(('© OpenStreetMap contributors (ODbL) https://www.openstreetmap.org/copyright',
                    lambda: mapped(town, state, service)))
    reports = []
    for source, lookup in sources:
        result = dict(source=source, observed_at=datetime.now(timezone.utc).isoformat(), records=[])
        try:
            result['records'] = lookup()
            result['status'] = 'matches' if result['records'] else 'no matches in this source'
        except (OSError, ValueError, KeyError, TypeError) as exc:
            result['status'] = f'unavailable: {exc}'
        reports.append(result)
    return reports
