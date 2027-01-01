"""Find the waterlogged places named in news reports and city lists on the map, using OpenStreetMap names.

A place is the middle point of all streets, shops and buildings that carry its name.
It is dropped when those are spread out (typical distance over 400 m), because the point would mean little.
"""
import geopandas as gpd
import numpy as np
import pandas as pd

from config import DATA, RAW, UTM

# place: (how reports write it, how OpenStreetMap writes it)
PLACES = {
    'Green Road': ('green ?road', 'green road|গ্রীন রোড|গ্রিন রোড'),
    'Shewrapara': ('sh?ew?rapara|shewra para', 'shewrapara|শেওড়াপাড়া'),
    'Kazipara': ('kazi ?para', 'kazipara|কাজীপাড়া|কাজিপাড়া'),
    'Shantinagar': ('shantinagar', 'shantinagar|শান্তিনগর'),
    'Kalshi': ('kalsh?i', 'kalshi|কালশী'),
    'Malibagh': ('malibagh', 'malibagh|মালিবাগ'),
    'Dhanmondi 27': ('dhanmondi.?27|rapa plaza', 'rapa plaza|রাপা প্লাজা'),
    'Rajarbagh': ('rajarbagh', 'rajarbagh|রাজারবাগ'),
    'New Market': ('new market(?! area)|hawkers market', '^(dhaka )?new market|নিউ মার্কেট|নিউমার্কেট'),
    'Karwan Bazar': ('k[aw]+r[aw]+n bazar', 'karwan ?bazar|kawran ?bazar|কারওয়ান বাজার'),
    'Motijheel': ('mot?ij?i?jheel|matijheel|shapla', 'motijheel|মতিঝিল'),
    'Moghbazar': ('moghbazar', 'moghbazar|mogbazar|মগবাজার'),
    'Tejturi Bazar': ('tejturi', 'tejturi|তেজতুরী'),
    'Dakshinkhan': ('da[kh]+s?h?in ?khan|dokkhin khan', 'dakshin ?khan|দক্ষিণখান'),
    'Panthapath': ('panthapath', '^(panthapath|পান্থপথ)'),
    'Fakirapool': ('fakirap', 'fakirapool|fakirapul|fakirerpool|ফকিরাপুল'),
    'Khilgaon': ('^khilgaon', 'khilgaon|খিলগাঁও'),
    'Mouchak': ('mouchak|mauchak', 'mouchak|মৌচাক'),
    'Bijoy Sarani': ('bij[oa]y sarani', '^(bijoy sh?arani|bijoy sarawni|বিজয় সরণি)'),
    'Azimpur': ('^azimpur|to azimpur', 'azimpur|আজিমপুর'),
    'Elephant Road': ('elephant', 'elephant road|এলিফ্যান্ট রোড'),
    'Sayedabad': ('sayedabad', 'sayedabad|সায়েদাবাদ'),
    'Bangshal': ('bangshal|bongshal', 'bangshal|বংশাল'),
    'Dayaganj': ('dayaganj', 'dayaganj|দয়াগঞ্জ'),
    'Matsya Bhaban': ('matsya', 'matsya|matshya|মৎস্য ভবন'),
    'Arambagh': ('arambag', 'arambagh|আরামবাগ'),
    'Bakshibazar': ('bakshibazar', 'baks?h?i ?bazar|বকশীবাজার|বকশিবাজার'),
    'Kakrail': ('kakrail', 'kakrail|কাকরাইল'),
    'Sobhanbagh': ('sobhanbagh|sukrabad', 'sobhanbagh|সোবহানবাগ'),
    'Shantibagh': ('shantibagh', 'shantibagh|শান্তিবাগ'),
    'Manik Mia Avenue': ('manik mia', 'manik mia|মানিক মিয়া'),
    'Jurain': ('jurain', 'jurain|জুরাইন'),
    'Nilkhet': ('n(il|eel)khet', 'nilkhet|নীলক্ষেত'),
    'Baitul Mukarram': ('baitul', 'baitul mukarr|বায়তুল মোকাররম'),
    'Nimtali': ('nimto?a?li', 'nimto?a?li|নিমতলী'),
    'Farmgate': ('farmgate', 'farmgate|ফার্মগেট'),
    'Mazar Road': ('mazar road', 'mazar road|মাজার রোড'),
    'Naya Paltan': ('naya ?paltan', 'naya ?paltan|নয়াপল্টন|নয়া পল্টন'),
    'Purana Paltan': ('^paltan|purana paltan|to paltan', 'purana paltan|পুরানা পল্টন'),
    'Kalyanpur': ('kalyanpur', 'kalyanpur|কল্যাণপুর'),
    'Kamalapur': ('kamalapur|kamlapur|toy[eo]n', 'kamalapur|কমলাপুর'),
    'Bashundhara R/A': ('bashundhara res|^bashundhara$|bashundhara gate', 'bashundhara (r/?a|residential)|বসুন্ধরা আবাসিক'),
    'Nikunja': ('nikunja', 'nikunja|নিকুঞ্জ'),
    'Agargaon': ('agargaon', 'agargaon|আগারগাঁও'),
    'Mugda': ('mugda', 'mugda|মুগদা'),
    'Bashabo': ('bashabo', 'bashabo|basabo|বাসাবো'),
    'Nakhalpara': ('nakhalpara', 'nakhalpara|নাখালপাড়া'),
    'Jhigatala': ('jh?igatala', 'jh?igatola|jh?igatala|ঝিগাতলা|জিগাতলা'),
    'Banani': ('^banani|to banani', 'banani|বনানী'),
    'Mohakhali': ('mohakhali', 'mohakhali|মহাখালী'),
    'Khilkhet': ('khilkhet', 'khilkhet|খিলক্ষেত'),
    'Chankharpool': ('chankhar', 'chankhar|চানখাঁরপুল|চাঁনখারপুল'),
    'Mirpur 10': ('mirpur.?(no\\. )?10', 'mirpur.?10|মিরপুর.?১০'),
    'Mirpur 11': ('mirpur 11', 'mirpur.?11|মিরপুর.?১১'),
    'Mirpur 12': ('mirpur.?12', 'mirpur.?12|মিরপুর.?১২'),
    'Mirpur 13': ('mirpur.?13', 'mirpur.?13|মিরপুর.?১৩'),
    'Mirpur 14': ('mirpur.?14', 'mirpur.?14|মিরপুর.?১৪'),
    'Mirpur 1': ('mirpur.?1(?!\\d)', 'mirpur.?1(?!\\d)|মিরপুর.?১(?![০-৯])'),
    'Mirpur 2': ('mirpur.?2', 'mirpur.?2(?!\\d)|মিরপুর.?২(?![০-৯])'),
    'Madhubagh': ('m[ao]dhubag', 'm[ao]dhubag|মধুবাগ'),
    'Central Road': ('central road', '^(central road|সেন্ট্রাল রোড)'),
    'Indira Road': ('indira', '^(indira road|ইন্দিরা রোড)'),
    'East Rajabazar': ('rajabazar', 'east raja ?bazar|পূর্ব রাজাবাজার'),
    'Shahjahanpur': ('shahjahanpur', 'shahjahanpur|শাহজাহানপুর'),
    'Bijoynagar': ('bijoynagar', 'bijoy ?nagar|বিজয়নগর'),
    'Bailey Road': ('bailey', '^(bailey road|বেইলি রোড)'),
    'Ashkona': ('ashkona', 'ashkona|আশকোনা'),
    'Kawla': ('kawla|kaola', 'kawla|kaola|কাওলা'),
    'South Banasree': ('south banasree', 'south bana?o?sree|দক্ষিণ বনশ্রী'),
    'Shahjadpur': ('shahjadpur', 'shah?jadpur|শাহজাদপুর'),
    'Monipur': ('monipur(?!i)', 'monipur(?!i)|মনিপুর(?!ি)'),
    'ECB Chattar': ('ecb', 'ecb|ইসিবি'),
    'Gulistan': ('gulistan', 'gulistan|গুলিস্তান'),
    'Tantibazar': ('tanti|tati bazar', 'tanti ?bazar|তাঁতী বাজার|তাঁতীবাজার'),
    'Korail': ('korail', 'korail|কড়াইল'),
    'Uttarkhan': ('uttar ?khan', 'uttar ?khan|উত্তরখান'),
    'Bhashantek': ('bhashantek', 'bhashantek|vashantek|ভাষানটেক'),
    'Paikpara': ('paikpara', 'paikpara|পাইকপাড়া'),
    'Shonir Akhra': ('shonir', 's[ho]+nir ?akhra|শনির ?আখড়া'),
    'Merul Badda': ('merul', 'merul|মেরুল'),
    'Vatara': ('vatara|bhatara', 'vatara|bhatara|ভাটারা'),
    'Kuril': ('kuril', 'kuril|কুড়িল'),
    'Nazirabazar': ('nazira', 'nazira ?bazar|নাজিরাবাজার'),
    'Abdullahpur': ('abdullahpur', 'abdullahpur|আব্দুল্লাহপুর'),
    'Eskaton': ('iskaton|eskaton', 'eskaton|ইস্কাটন'),
    'Gopibagh': ('gopibag', 'gopibag|গোপীবাগ'),
    'Tikatuli': ('tikatuli', 'tikatuli|টিকাটুলি|টিকাটুলী'),
    'Lalmatia': ('lalmatia', 'lalmatia|লালমাটিয়া'),
    'Monipuripara': ('monipuripara', 'monipuri|মনিপুরী'),
    'Hatirpool': ('hatirpool', 'hatirpool|হাতিরপুল'),
    'Kathalbagan': ('kathalbagan', 'kathal ?bagan|কাঁঠালবাগান'),
    'Hazaribagh': ('hazaribagh', 'hazaribagh|হাজারীবাগ'),
    'Kalabagan': ('kalabagan', 'kalabagan|কলাবাগান'),
    'Narinda': ('narinda', 'narinda|নারিন্দা'),
    'Nawabganj': ('nawabganj', 'nawabganj|নবাবগঞ্জ'),
    'Nawabpur': ('nawabpur', 'nawabpur|নবাবপুর'),
    'Rayerbagh': ('rayerbagh', 'rayerbag|রায়েরবাগ'),
    'Rayerbazar': ('rayerbazar', 'rayer ?bazar|রায়েরবাজার'),
    'Rupnagar': ('rupnagar', 'rupnagar|রূপনগর'),
    'Siddique Bazar': ('siddique', 'siddique? ?bazar|সিদ্দিক ?বাজার'),
    'Tolarbag': ('tolarbag', 'tolarbag|টোলারবাগ'),
    'Wari': ('^wari', '\\bwari\\b|ওয়ারী'),
    'Ahmed Nagar': ('ahmed nagar', 'ahmm?ed ?nagar|আহমেদ ?নগর|আহম্মদ নগর'),
    'Eastern Housing': ('eastern housing', 'eastern housing|ইস্টার্ন হাউজিং'),
    'Uttara Sector 1': ('uttara-1', 'uttara.*sector.?1(?!\\d)|sector.?1(?!\\d).*uttara'),
    'Kazi Alauddin Road': ('alauddin', 'alauddin road|আলাউদ্দিন রোড'),
    'Nazimuddin Road': ('nazim uddin', 'nazim ?uddin road|নাজিমউদ্দিন রোড|নাজিমুদ্দিন রোড'),
    'Satmasjid Road': ('satmasjid', '^(satmasjid road|সাত মসজিদ রোড|সাতমসজিদ রোড)'),
    'Tallabagh': ('tallabagh', 'tallabag|তল্লাবাগ'),
}

STATIONS = {"Motijheel": (236880, 2626505), "Agargaon": (233005, 2632158), "Mirpur 10": (231864, 2635497)}   # metro stations, from OpenStreetMap


def main():
    names = gpd.read_file(RAW / "names.gpkg").to_crs(UTM)
    names["geometry"] = names.representative_point()
    names = names[names.within(gpd.read_file(DATA / "thanas.geojson").to_crs(UTM).union_all())]
    text = names[["name", "name_en", "name_latin"]].fillna("").apply(lambda c: c.str.lower())
    reports = pd.read_csv(DATA / "waterlogging_reports.csv")
    low, rows = reports.place.str.lower(), []
    for place, (said, mapped) in PLACES.items():
        r = reports[low.str.contains(said, regex=True)]
        if r.empty:
            continue
        found = names[text.apply(lambda c: c.str.contains(mapped.lower(), regex=True)).any(axis=1)].geometry
        by = "middle of matching names"
        if place in STATIONS:
            (x, y), n, gap, by = STATIONS[place], 1, 0, "metro station"
        elif len(found):
            x, y, n = found.x.median(), found.y.median(), len(found)
            gap = np.hypot(found.x - x, found.y - y).median()
        else:
            continue
        rows.append({"place": place, "storms": r.report[r.report.str[0] == "E"].nunique(), "lists": r.report[r.report.str[0] == "L"].nunique(),
                     "matches": n, "x": round(x), "y": round(y), "spread_m": round(gap), "located_by": by, "source": r.source.iloc[0]})
    d = pd.DataFrame(rows)
    d[d.spread_m <= 400].to_csv(DATA / "waterlogged_places.csv", index=False)
    print(len(d), "places found on the map,", (d.spread_m <= 400).sum(), "kept")


if __name__ == "__main__":
    main()
