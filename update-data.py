#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Builds data.js for the local KSA MOFA applicant-check page.

Sources:
  * visa.mofa.gov.sa applicant page  -> nationality / visa type / embassy lists
  * same site in English + Arabic    -> Arabic->English label glossary
  * public country datasets          -> English + Bengali country names

Run again whenever MOFA changes the form:

    python update-data.py
"""

import datetime
import json
import os
import re
import sys
import urllib.request

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

BASE = "https://visa.mofa.gov.sa"
FORM_URL = BASE + "/visaperson/getapplicantdata"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data.js")
CACHE = os.path.join(ROOT, ".cache-names.json")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

WC_URL = "https://cdn.jsdelivr.net/npm/world-countries@5.1.0/countries.json"
ISO_LANG = "https://cdn.jsdelivr.net/npm/i18n-iso-countries@7.11.0/langs/%s.json"

# ---- English names the site does not give us -------------------------------

VISA_EN = {
    "1": "Work",
    "3": "Residence (Iqama)",
    "4": "Hajj",
    "5": "Umrah",
    "6": "Transit",
    "8": "Diplomatic",
    "9": "Special",
    "10": "Tourist visit",
    "11": "Medical treatment",
    "12": "Study",
    "13": "Temporary work visa for Hajj & Umrah services",
    "14": "Cargo / passenger transport",
    "20": "Government visit",
    "21": "Business visit",
    "22": "Work visit",
    "23": "Commercial visit",
    "24": "Family visit",
    "27": "Personal visit",
    "28": "Visit to missions & organisations",
    "30": "Event visit",
    "31": "Premium residency",
    "33": "Return extension",
    "38": "Temporary work",
    "40": "Companion",
    "45": "Long-term study visa",
    "46": "Short-term study visa",
    "47": "Electronic visa waiver",
    "48": "Electronic travel authorisation",
}

EMBASSY_EN = {
    "311": "Abuja", "214": "Abu Dhabi", "334": "Abidjan", "409": "Athens",
    "301": "Addis Ababa", "253": "Erbil", "228": "Astana", "233": "Istanbul",
    "412": "Stockholm", "210": "Islamabad", "327": "Asmara", "308": "Accra",
    "321": "Alexandria", "304": "Algiers", "307": "Khartoum", "217": "Doha",
    "305": "Rabat", "320": "Suez", "302": "Cairo", "213": "Kuwait City",
    "216": "Manama", "319": "N'Djamena", "201": "Ankara", "502": "Ottawa",
    "428": "Oslo", "602": "Auckland", "403": "Paris", "239": "Baku",
    "316": "Bamako", "223": "Bangkok", "551": "Brasilia", "419": "Prague",
    "405": "Berlin", "410": "Brussels", "335": "Pretoria", "203": "Baghdad",
    "234": "Beijing", "238": "Bandar Seri Begawan", "420": "Bucharest",
    "418": "Budapest", "331": "Port Louis", "605": "Bogota", "404": "Bern",
    "208": "Beirut", "249": "Bishkek", "552": "Buenos Aires", "224": "Taipei",
    "432": "Tbilisi", "303": "Tunis", "415": "Tirana", "211": "Jakarta",
    "414": "Geneva", "314": "Djibouti", "333": "Dar es Salaam", "312": "Dakar",
    "425": "Dublin", "230": "Dubai", "218": "Dhaka", "207": "Damascus",
    "242": "Dushanbe", "406": "Rome", "559": "Santiago", "236": "Sarajevo",
    "220": "Singapore", "604": "Sydney", "225": "Seoul", "247": "Shanghai",
    "204": "Sanaa", "430": "Sofia", "306": "Tripoli", "227": "Tashkent",
    "202": "Tehran", "222": "Tokyo", "212": "Aden", "226": "Ashgabat",
    "206": "Amman", "431": "Frankfurt", "332": "Freetown", "408": "Vienna",
    "254": "Guangzhou", "205": "Kabul", "601": "Canberra", "322": "Kano",
    "252": "Kathmandu", "231": "Karachi", "553": "Caracas", "318": "Kampala",
    "219": "Kuala Lumpur", "411": "Copenhagen", "237": "Colombo",
    "317": "Conakry", "343": "Kinshasa", "427": "Kyiv", "402": "The Hague",
    "421": "Lisbon", "401": "London", "509": "Los Angeles", "323": "Lusaka",
    "328": "Libreville", "513": "Lima", "339": "Maputo", "251": "Male",
    "221": "Manila", "407": "Madrid", "215": "Muscat", "246": "Mashhad",
    "503": "Mexico City", "424": "Malacca", "330": "Moroni", "235": "Moscow",
    "232": "Mumbai", "556": "Montevideo", "310": "Nouakchott", "313": "Niamey",
    "315": "Nairobi", "433": "Nicosia", "209": "New Delhi", "507": "New York",
    "511": "Havana", "241": "Hanoi", "426": "Helsinki", "245": "Hong Kong",
    "508": "Houston", "417": "Warsaw", "501": "Washington", "337": "Ouagadougou",
    "603": "Wellington", "248": "Yangon", "326": "Yaounde",
}

# MOFA uses a few non-ISO codes for nationality
NAT_FALLBACK_EN = {
    "NEM": "Non-Emirati", "NBH": "Non-Bahraini", "NOM": "Non-Omani",
    "NQT": "Non-Qatari", "NKW": "Non-Kuwaiti", "ROM": "Romania",
    "RKS": "Kosovo", "ATN": "Netherlands Antilles", "FXX": "Metropolitan France",
    "SJM": "Svalbard", "TMP": "East Timor", "VAT": "Vatican City",
}


# গ্লসারিতে না থাকা সাধারণ শব্দ (status/field) — সাইটের নিজের অনুবাদের পরে যোগ হয়
EXTRA_LABELS = {
    "الحالة": "Status",
    "حالة الطلب": "Application status",
    "حالة التأشيرة": "Visa status",
    "تمت الموافقة": "Approved",
    "تم الموافقة": "Approved",
    "مرفوض": "Rejected",
    "قيد المعالجة": "Processing",
    "تحت الإجراء": "Under process",
    "قيد المراجعة": "Under review",
    "لم تصدر": "Not issued",
    "لم يتم الصدور": "Not issued",
    "صادر": "Issued",
    "منتهي": "Expired",
    "منتهية الصلاحية": "Expired",
    "ملغي": "Cancelled",
    "ملغاة": "Cancelled",
    "مطبوع": "Printed",
    "لم يتم الطباعة": "Not printed",
    "الاسم الأول": "First name",
    "اسم العائلة": "Family name",
    "الاسم بالكامل": "Full name",
    "تاريخ الميلاد": "Date of birth",
    "مكان الميلاد": "Place of birth",
    "تاريخ الإصدار": "Issue date",
    "تاريخ الانتهاء": "Expiry date",
    "تاريخ التقديم": "Submission date",
    "الجنس": "Gender",
    "ذكر": "Male",
    "أنثى": "Female",
    "المهنة": "Profession",
    "رقم الإقامة": "Iqama number",
    "مدة الإقامة": "Duration of stay",
    "مدة الصلاحية": "Validity",
    "نوع الطلب": "Application type",
    "رقم الجواز": "Passport Number",
    "ملاحظات": "Notes",
    "التاريخ": "Date",
    "الوقت": "Time",
}


def fetch(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url):
    return json.loads(fetch(url))


def options(html, name):
    block = re.search(r'<select[^>]*name="%s"[\s\S]*?</select>' % name, html, re.I)
    if not block:
        return []
    items = []
    for value, text in re.findall(
        r'<option[^>]*value="([^"]*)"[^>]*>([\s\S]*?)</option>', block.group(0), re.I
    ):
        label = re.sub(r"<[^>]+>", "", text)
        label = re.sub(r"\s+", " ", label).strip()
        if value.strip():
            items.append({"v": value.strip(), "t": label})
    return items


def dict_pairs(html):
    """All "key":"value" pairs from the inline JS dictionaries on the page."""
    pairs = {}
    for block in re.findall(r"=\s*(\{[\s\S]*?\})\s*;?\s*</script>", html):
        for key, value in re.findall(r'"([^"\\]{1,90})"\s*:\s*"((?:[^"\\]|\\.)*)"', block):
            try:
                value = json.loads('"' + value + '"')
            except Exception:  # noqa: BLE001
                pass
            pairs.setdefault(key, value)
    return pairs


def label_glossary():
    """Arabic label -> English label, built from the site's own two language versions."""
    try:
        ar = {}
        en = {}
        for url in (BASE + "/", FORM_URL):
            ar.update(dict_pairs(fetch(url, {"Accept-Language": "ar", "Cookie": "VisaPortalUICulture=ar"})))
            en.update(dict_pairs(fetch(url, {"Accept-Language": "en", "Cookie": "VisaPortalUICulture=en"})))
        out = {}
        for key, ar_text in ar.items():
            en_text = en.get(key, "")
            if not ar_text or not en_text:
                continue
            if ar_text == en_text:
                continue
            if not re.search(r"[\u0600-\u06FF]", ar_text):
                continue
            out[ar_text.strip()] = en_text.strip()
        return out
    except Exception as exc:  # noqa: BLE001
        print("  (label glossary skipped: %s)" % exc)
        return {}


def country_names():
    """ISO3 -> {en, bn}."""
    try:
        world = get_json(WC_URL)
        en = get_json(ISO_LANG % "en")["countries"]
        bn = get_json(ISO_LANG % "bn")["countries"]
        names = {}
        for country in world:
            cca3, cca2 = country.get("cca3"), country.get("cca2")
            if not cca3 or not cca2:
                continue
            names[cca3] = {
                "en": en.get(cca2) or country.get("name", {}).get("common") or "",
                "bn": bn.get(cca2, ""),
            }
        with open(CACHE, "w", encoding="utf-8") as fh:
            json.dump(names, fh, ensure_ascii=False)
        return names
    except Exception as exc:  # noqa: BLE001
        print("  (country names unavailable: %s)" % exc)
        if os.path.isfile(CACHE):
            with open(CACHE, encoding="utf-8") as fh:
                return json.load(fh)
        return {}


def main():
    html = fetch(FORM_URL, {"Accept-Language": "ar"})
    nationality = options(html, "Nationality")
    visa = options(html, "VisaType")
    embassy = options(html, "Embassy")
    if not nationality or not visa or not embassy:
        sys.exit("Lists not found - the site HTML probably changed.")

    names = country_names()
    for item in nationality:
        extra = names.get(item["v"], {})
        item["en"] = extra.get("en") or NAT_FALLBACK_EN.get(item["v"], "")
        if extra.get("bn"):
            item["bn"] = extra["bn"]

    for item in visa:
        item["en"] = VISA_EN.get(item["v"], "")
    for item in embassy:
        item["en"] = EMBASSY_EN.get(item["v"], "")

    labels = label_glossary()
    for ar, en in EXTRA_LABELS.items():
        labels.setdefault(ar, en)
    print("  glossary entries:", len(labels))

    data = {
        "nationality": nationality,
        "visaType": visa,
        "embassy": embassy,
        "labels": labels,
        "fetchedAt": datetime.date.today().isoformat(),
    }

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("// auto-generated by update-data.py - do not edit by hand\n")
        fh.write("window.MOFA_DATA = ")
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write(";\n")

    print("OK:", OUT)
    print("  nationality:", len(nationality), "| english:", sum(1 for i in nationality if i["en"]))
    print("  visaType   :", len(visa), "| english:", sum(1 for i in visa if i["en"]))
    print("  embassy    :", len(embassy), "| english:", sum(1 for i in embassy if i["en"]))


if __name__ == "__main__":
    main()
