"""Build Data/al-furjan-projects-2026-12-22.json from DLD exports plus a sourced location table.

Location evidence codes: O = named in OpenStreetMap, F = coordinates published on the
fam Properties building/project page, R = position implied by the DLD land-registry plot
sequence between known neighbours, I = checked against dated imagery. None is a surveyed boundary.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
LAND = Path(sys.argv[1])  # DLD land registry CSV
FAM = 'https://famproperties.com/'
OSM = 'https://www.openstreetmap.org/'

# number: (lon, lat, evidence, OSM object, fam page, developer as published)
LOC = {
 1370: (55.146462,25.033803,'OFR','way/498373909','buildings/avenue-residence-1','Al Jaziri Brothers'),
 1509: (55.147439,25.033041,'OFR','way/921431449','buildings/azizi-feirouz','Azizi'),
 1510: (55.147006,25.033305,'OR','way/921431450','buildings/azizi-yasamine','Azizi'),
 1511: (55.149827,25.031305,'OFR','way/921431454','al-furjan-dubai/azizi-liatris-residence','Azizi'),
 1512: (55.148990,25.031919,'OFR','way/921431452','al-furjan-dubai/azizi-iris-residence','Azizi'),
 1513: (55.149339,25.031613,'OFR','way/921431453','buildings/azizi-orchid','Azizi'),
 1569: (55.140624,25.037910,'OFR','way/921431447','al-furjan-dubai/avenue-residence-2','Al Jaziri Brothers'),
 1572: (55.155671,25.027027,'OFR','way/921433714','al-furjan-dubai/azizi-daisy-residence','Azizi'),
 1573: (55.156129,25.026692,'OR','way/921433713','buildings/azizi-freesia','Azizi'),
 1574: (55.153420,25.028681,'OFR','way/921433712','buildings/azizi-tulip','Azizi'),
 1699: (55.140723,25.032001,'OFR','way/921111594','al-furjan-dubai/starz-apartments','Danube'),
 1711: (55.140350,25.024010,'OFR','way/1058610642','buildings/murano-residence-1','Ghreiwati'),
 1737: (55.157726,25.025528,'OFR','way/921433716','al-furjan-dubai/candace-acacia','Azizi'),
 1738: (55.156902,25.026129,'OR','way/921433715','buildings/candace-aster-hotel-apartments','Azizi'),
 1739: (55.153831,25.028384,'OFR','way/921433711','buildings/victoria-residency','Cpl Development'),
 1749: (55.141741,25.033437,'OR','way/921111593','buildings/glamz-residence-tower-1','Danube'),
 1762: (55.155492,25.021742,'OFR','way/921472022','buildings/roy-mediterranean-hotel-apartments','Azizi'),
 1763: (55.129555,25.018037,'OFR','way/921472028','al-furjan-dubai/montrell-serviced-apartments','Azizi'),
 1783: (55.140313,25.030387,'OFR','way/921111595','al-furjan-dubai/shaista-residences-serviced-apartments','Azizi'),
 1789: (55.139005,25.021890,'OFR','way/921113426','buildings/azizi-plaza-hotel-apartments','Azizi'),
 1810: (55.139064,25.024164,'OFR','way/921113427','buildings/azizi-farishta-residence','Azizi'),
 1814: (55.138947,25.025754,'OFR','way/921113429','buildings/azizi-samia-residence','Azizi'),
 1822: (55.138972,25.025004,'OFR','way/921113428','buildings/azizi-star-hotel-apartments','Azizi'),
 1858: (55.149081,25.019952,'OFR','way/921472025','buildings/al-fouad','Sooma Developer'),
 1917: (55.128691,25.018108,'FRI',None,'al-furjan-dubai/azizi-pearl-apartments','Azizi'),
 1918: (55.150092,25.020186,'OFR','way/921472024','buildings/azizi-berton','Azizi'),
 1985: (55.156378,25.022687,'OFR','way/921472020','al-furjan-dubai/micasa-avenue',None),
 2078: (55.138884,25.030092,'OFR','way/921113433','buildings/maria-tower','N M S'),
 2209: (55.140259,25.028434,'OR','way/1058610639','buildings/murano-residence-5','Ghreiwati'),
 2276: (55.145330,25.019350,'FRI',None,'al-furjan-dubai/prime-residency-3','Prescott'),
 2376: (55.154670,25.027811,'FR',None,'buildings/pearlz-by-danube','Danube'),
 2395: (55.140590,25.018240,'FI',None,'buildings/gemz-by-danube','Danube'),
 2427: (55.138950,25.031900,'FRI',None,'buildings/pg-upper-house','Pg Properties'),
 2431: (55.138911,25.039782,'FR',None,'buildings/westwood-by-imtiaz','Imtiaz'),
 2474: (55.137050,25.040200,'FI',None,'buildings/zazen-gardens','Zazen'),
 2491: (55.139663,25.033115,'OFR','way/1147835615','buildings/equiti-arcade','BNH'),
 2497: (55.138754,25.040141,'FR',None,'buildings/equiti-residence','BNH'),
 2531: (55.144040,25.019080,'FRI',None,'buildings/amalia-residences','Deyaar'),
 2546: (55.152800,25.029110,'FRI',None,'buildings/avenue-residence-4','Al Jaziri Brothers'),
 2570: (55.151660,25.020350,'RI',None,'buildings/talia-residences','Deyaar'),
 2624: (55.122250,25.018250,'FI',None,'buildings/azizi-amber','Azizi'),
 2721: (55.157282,25.025877,'FR',None,'buildings/azizi-central','Azizi'),
 2744: (55.151170,25.030590,'FI',None,'buildings/avenue-residence-5','Al Jaziri Brothers'),
 2748: (55.148215,25.032482,'FR',None,'buildings/nadine-residences','London Gate'),
 2749: (55.147827,25.032762,'FR',None,'buildings/nadine-residences-2','London Gate'),
 2818: (55.142763,25.034672,'FRI',None,'buildings/pg-one-at-al-furjan','Pg Properties'),
 2863: (55.138791,25.018235,'FI',None,'buildings/equiti-home-b','BNH'),
 2900: (55.143263,25.035121,'FI',None,'buildings/trussardi-residences','Mira'),
 2911: (55.145140,25.034210,'FRI',None,'al-furjan-dubai/rosalia-residences','Deyaar'),
 2936: (55.146060,25.034073,'FRI',None,'buildings/avenue-residence-6','Nabni'),
 2951: (55.140257,25.027437,'FRI',None,'buildings/the-stella-residences','Algouta'),
 2988: (55.140333,25.022515,'FRI',None,'buildings/symbolic-aura','Symbolic'),
 3005: (55.140405,25.020695,'FRI',None,'buildings/primero-residences-by-main-realty','Main Realty'),
 3020: (55.127450,25.018200,'FRI',None,'buildings/azizi-jewel','Azizi'),
 3047: (55.138946,25.031567,'FRI',None,'buildings/minati-homes-1','Januss'),
 3068: (55.128135,25.018121,'FR',None,'buildings/valores-residences','Ocean Pearl'),
 3069: (55.154426,25.020870,'FR',None,'buildings/pristine-by-zoya','Zoya'),
 3109: (55.136398,25.039500,'FI',None,'buildings/zazen-ivy','Zazen'),
 3151: (55.138862,25.026420,'FRI',None,'buildings/pg-maison','Pg Properties'),
 3191: (55.139198,25.039471,'FR',None,'buildings/evora-residence','Anax'),
 3203: (55.140311,25.038419,'FR',None,'buildings/azizi-neila','Azizi'),
 3242: (55.136650,25.018091,'FI',None,'al-furjan-dubai/equiti-garden-prices','BNH'),
 3300: (55.141472,25.036834,'FRI',None,'buildings/avenue-residence-7','Nabni'),
 3335: (55.138300,25.040361,'FR',None,'buildings/azizi-zain','Azizi'),
 3400: (55.133343,25.018068,'FI',None,'buildings/999-residences-by-reef-luxury-development-1','Reef Luxury'),
 3412: (55.127030,25.017998,'FRI',None,'buildings/la-cle-by-maaia-developers','Maaia Developers'),
 3419: (55.150323,25.031206,'FR',None,'buildings/the-hub-residences-by-zazen','Zazen'),
 3434: (55.140464,25.021623,'FRI',None,'buildings/orvessa-residences-by-michel-adam','BnW'),
 3448: (55.140313,25.026263,'FRI',None,'buildings/vistara-house','Object One'),
 3485: (55.150675,25.030778,'FRI',None,'buildings/sunbliss-residences-by-purvanchal-real-estate-developers','Purvanchal Developers'),
 3508: (55.121552,25.018498,'F',None,'buildings/raffi-by-azizi','Azizi'),
 3509: (55.148258,25.019894,'FRI',None,'al-furjan-dubai/almaara-residences','Hamara Home'),
 3511: (55.153971,25.020773,'OFR','way/1471619861','buildings/celeste-heights-by-zimaya-properties','Zimaya'),
 3516: (55.138803,25.029447,'FRI',None,'buildings/amaya-residences','Polygon'),
 3551: (55.144640,25.034380,'FRI',None,'buildings/avenue-residence-8','Nabni'),
 3611: (55.135637,25.039135,'FI',None,'al-furjan-dubai/sparklz-by-danube','Danube'),
 3755: (55.138785,25.031200,'FRI',None,'buildings/symbolic-zen-residences','Moizziyah'),
 3766: (55.140281,25.030859,'FRI',None,'buildings/vistara-house-2','Object One'),
 3782: (55.155820,25.022016,'FR',None,'al-furjan-dubai/maison-cannelle-residences','Casa Moderna'),
 3824: (55.125888,25.018246,'FR',None,'buildings/gate-royale-residences','Baron Development'),
 3826: (55.140290,25.029491,'FRI',None,'al-furjan-dubai/kingdom-gate-apartments','MAG'),
 3831: (55.138979,25.020209,'FRI',None,'al-furjan-dubai/manam-pearl-apartments-prices','Manam'),
 3844: (55.145530,25.034080,'RI',None,'buildings/azizi-ameer','Azizi'),
 3845: (55.121953,25.018392,'F',None,'buildings/azizi-sikander','Azizi'),
 3873: (55.138900,25.020920,'RI',None,'buildings/al-ghaf-2-x',None),
 4012: (55.138950,25.029800,'FRI',None,'al-furjan-dubai/repose-residence',None),
 4130: (55.138856,25.029151,'FRI',None,'buildings/w1','Malina W1'),
 4196: (55.138821,25.028709,'FRI',None,'buildings/sunvale','Prysm'),
 4316: (55.140297,25.020227,'FRI',None,'buildings/casa-altia','Yas Developers'),
 4356: (55.131765,25.018072,'F',None,'buildings/hqa-by-arista','Arista'),
 4488: (55.138841,25.030851,'FRI',None,'buildings/aryam-tower','Abu Alnaga Development'),
 # Communities and villas: a point inside the built area, not a boundary.
 1283: (55.149700,25.022300,'I',None,None,'Nakheel'),
 1534: (55.136587,25.025612,'OF','way/509407454','buildings/dreamz','Danube'),
 1661: (55.148117,25.027410,'OR','way/1058361483',None,'Nakheel'),
 1686: (55.149416,25.024260,'OR','way/1058561986',None,'Nakheel'),
 1959: (55.136138,25.036543,'F',None,'buildings/al-burooj-residence-5','Ank Developers'),
 2257: (55.138263,25.021920,'F',None,'buildings/the-estate-2','Invest Group Overseas'),
 2261: (55.143857,25.028191,'OF','way/1058301801','buildings/murooj-al-furjan-1','Nakheel'),
 2262: (55.143700,25.024700,'OI','way/1058301801','buildings/murooj-al-furjan-2','Nakheel'),
 2273: (55.129546,25.020536,'F',None,'buildings/murooj-al-furjan-west','Nakheel'),
 2337: (55.126645,25.025822,'F',None,'buildings/tilal-al-furjan-phase-2','Nakheel'),
 2338: (55.126645,25.025822,'F',None,'buildings/tilal-al-furjan-phase-1','Nakheel'),
 2362: (55.134777,25.022827,'F',None,'buildings/prime-townhouses','Prescott'),
 2667: (55.135018,25.021090,'F',None,'buildings/the-stella','Algouta'),
 3779: (55.137433,25.033129,'F',None,'buildings/the-mansions-by-mag','MAG'),
}
NOTES = {
 1283: 'The point sits in the original south-east villa area. The registry record covers packages 1 and 2.',
 1661: 'House 1927 in OpenStreetMap falls inside this package\'s registry plot range (1801 to 1949).',
 1686: 'House 1124 in OpenStreetMap falls inside this package\'s registry plot range (1025 to 1266).',
 2257: 'The registry lists plots in more than one street. Published pages disagree on the position.',
 2262: 'Placed in the southern half of the mapped Murooj area, where townhouses are visible. The registry lists 202 townhouse plots here and none in Murooj 1.',
 2337: 'Phases 1 and 2 share one published point. The split between them is unconfirmed.',
 2338: 'Phases 1 and 2 share one published point. The split between them is unconfirmed.',
 2570: 'Placed on the finished building in this plot sequence. Published points differ by 70 to 110 metres.',
 2748: 'The published page swaps this building with Nadine Residences 2. The registry plot order is used here.',
 2749: 'The published page swaps this building with Nadine Residences. The registry plot order is used here.',
 3621: 'The registry export has no plot for this project, and no source gives a reliable position.',
 3844: 'Placed by registry plot order. A published page puts it about 80 metres west.',
}
NAMES = {1283:'Al Furjan Villas (Packages 1 and 2)',1370:'Avenue Residence 1',1509:'Azizi Feirouz',1510:'Azizi Yasamine',1511:'Azizi Liatris',1512:'Azizi Iris',1513:'Orchid by Azizi',1534:'Dreamz by Danube',1572:'Azizi Daisy',1573:'Azizi Freesia',1574:'Azizi Tulip',1661:'Al Furjan Package 6',1686:'Al Furjan Package 4',1699:'Starz by Danube',1749:'Glamz by Danube',1737:'Candace Acacia',1738:'Candace Aster',1739:'Victoria Residency',1762:'Roy Mediterranean',1763:'Montrell by Azizi',1985:'Micasa Avenue',2209:'Murano Residence 5',3621:'Cubital Heights 2',2395:'Gemz by Danube',2376:'Pearlz by Danube',3611:'Sparklz by Danube',2427:'PG Upperhouse',2818:'PG One',2900:'Trussardi Residences',3109:'Zazen Ivy',3844:'Azizi Amir',3400:'999 Residences',3508:'Raffi by Azizi',2257:'The Estate II',2273:'Murooj Al Furjan West',2337:'Tilal Al Furjan Phase 2',2338:'Tilal Al Furjan Phase 1',3300:'Avenue Residence 7',3485:'Sunbliss Residences',3511:'Celeste Heights',3782:'Maison Cannelle Residences',3412:'La Cle',4488:'Aryam Tower',3005:'Primero Residences',3434:'Orvessa Residences',3419:'The Hub Residences',4130:'W1'}
KEEP = {'BY','AT','AL'}


def rows(path):
    with open(path, encoding='utf-8-sig', newline='') as handle:
        yield from csv.DictReader(handle)


def nice(name):
    name = re.sub(r'\s+', ' ', name).strip()
    if name.isupper() or re.search(r'[A-Z]{4}', name):
        name = ' '.join(w if re.fullmatch(r'PG|HQA|W1|[IVX]+', w) else w.capitalize() for w in name.split())
    return re.sub(r'\bBy\b', 'by', re.sub(r'\b(At|The)\b(?!^)', lambda m: m[0], name))


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main():
    projects = {p['project_id']: p for p in rows(PROJECT/'Data'/'projects_2026-11-01_18-17-23_0001.csv')
                if p['master_project_en'] == 'Al Furjan'}
    buildings = collections.defaultdict(list)
    for b in rows(PROJECT/'Data'/'buildings_2026-11-13_17-47-11_0001.csv'):
        if b['project_id'] in projects:
            buildings[b['project_id']].append(b)
    land = {}
    for l in rows(LAND):
        if l['master_project_en'] == 'Al Furjan' and l['parcel_id']:
            land[str(int(float(l['parcel_id'])))] = l
    out = []
    for pid, p in projects.items():
        n = int(p['project_number'])
        b = buildings[pid]
        parcels = sorted({str(int(float(x['parcel_id']))) for x in b if x['parcel_id']})
        plots = [land[x] for x in parcels if x in land]
        villas = int(number(p['no_of_villas']) or 0)
        kinds = collections.Counter(x['property_sub_type_en'] for x in b)
        desc = p['project_description_en'].strip()
        english = next((x['project_name_en'] for x in b if x['project_name_en']), '')
        name = NAMES.get(n) or nice(english)
        if n in VILLAS:
            kind = 'Community' if max(villas, len(parcels)) >= 100 else 'Villas and townhouses'
        else:
            kind = 'Hotel apartments' if re.search('hotel', english + ' ' + desc, re.I) else 'Apartments'
        loc = LOC.get(n)
        item = dict(id=f'af-{n}', number=n, name=name, arabic=p['project_name'], kind=kind,
                    status=p['project_status'], percent=number(p['percent_completed']),
                    start=p['project_start_date'][:10], due=p['project_end_date'][:10],
                    completed=p['completion_date'][:10], units=int(number(p['no_of_units']) or 0),
                    villas=villas or (len(parcels) if n in VILLAS else 0), buildings=int(number(p['no_of_buildings']) or 0), description=desc,
                    escrow=p['escrow_agent_name'], developerRecord=p['developer_name'],
                    masterDeveloper=p['master_developer_name'], plots=len(parcels),
                    parcel=parcels[0] if len(parcels) == 1 else None,
                    plotCode=plots[0]['pre_registration_number'] if len(plots) == 1 else None,
                    plotArea=round(sum(number(x['actual_area']) or 0 for x in plots)) or None,
                    floors=next((x['floors'] for x in b if x.get('floors') not in (None, '', '0')), None),
                    note=NOTES.get(n))
        if loc:
            lon, lat, ev, osm, fam, dev = loc
            item.update(point=[lon, lat], evidence=ev, developer=dev,
                        match='good' if len(ev) > 1 and ev != 'RI' else 'approximate',
                        osm=OSM + osm if osm else None, listing=FAM + fam if fam else None)
        else:
            item.update(point=None, evidence='', developer=None, match='unconfirmed', osm=None, listing=None)
        out.append(item)
    out.sort(key=lambda x: x['name'].lower())
    (PROJECT/'Data'/'al-furjan-projects-2026-12-22.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for key in ('kind', 'status', 'match'):
        print(key, dict(collections.Counter(x[key] for x in out)))
    print(len(out), 'missing', [x['number'] for x in out if not x['point']], 'extra', set(LOC) - {x['number'] for x in out})
    return out


VILLAS = {1283,1534,1661,1686,1959,2257,2261,2262,2273,2337,2338,2362,2667,3779}
if __name__ == '__main__':
    for x in main():
        print(x['number'], x['name'], '|', x['kind'], '|', x['status'], x['percent'], '|', x['developer'], '|', x['developerRecord'], '|', x['escrow'], '|', x['units'], x['villas'], x['floors'], x['start'], x['due'], x['completed'])
