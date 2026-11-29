"""heldout4 group B: invoices rendered with three third-party Typst Universe templates
(invoice-maker 1.1.0 ISC, ledger-rail 0.1.0 MIT/MIT-0, rubrol-invoice 0.1.0 Apache-2.0) via the typst
Python package. Data is random with a fixed seed; ground truth = the values passed in (totals computed with the
template's own formula). No rendered text is printed; a script checks that number, total and date strings occur."""
import json, random, datetime, os, subprocess, typst, math
R = random.Random(20261130); OUT = os.path.dirname(os.path.abspath(__file__)) + "/synth"
def tr2(x):  # invoice-maker add-zeros: truncate str(float) to 2 decimals
    s = repr(float(x)); i, _, d = s.partition("."); return float(i + "." + (d + "00")[:2]) if "e" not in s else round(x, 2)
def iban(cc, bban):
    n = "".join(str(int(c, 36)) for c in (bban + cc + "00")); return cc + "%02d" % (98 - int(n) % 97) + bban
WORDS = ["Nordlicht", "Alvarez", "Brightwater", "Castellano", "Delmonte", "Eikenhout", "Fjordline", "Granada", "Hollandse", "Isola",
         "Juniper", "Kestrel", "Lumen", "Marisol", "Noorder", "Oceanic", "Palisade", "Quercia", "Riverbend", "Solana", "Tramonto", "Uplands", "Vesta", "Willow"]
SUF = {"en": ["Ltd", "LLC", "Inc."], "de": ["GmbH", "KG"], "es": ["S.L.", "S.A."], "it": ["S.r.l.", "S.p.A."], "nl": ["B.V."], "fr": ["SARL", "SAS"]}
ITEMS = {"en": ["Consulting hours", "Website maintenance", "Logo design", "Server hosting", "Data migration", "Training session"],
         "de": ["Beratung", "Wartung Webseite", "Lizenzgebühr", "Montage", "Schulung", "Datensicherung"],
         "es": ["Consultoría", "Mantenimiento web", "Diseño gráfico", "Alojamiento", "Formación", "Soporte técnico"],
         "it": ["Consulenza", "Manutenzione sito", "Progettazione", "Hosting", "Formazione", "Assistenza tecnica"],
         "nl": ["Advieswerk", "Onderhoud website", "Ontwerp", "Hosting", "Training", "Ondersteuning"],
         "fr": ["Prestation de conseil", "Maintenance du site", "Conception graphique", "Hébergement", "Formation", "Assistance"]}
used = set()
def seller(lang):
    while True:
        n = R.choice(WORDS) + " " + R.choice(WORDS) + " " + R.choice(SUF[lang])
        if n not in used: used.add(n); return n
def date():
    return datetime.date(2026, 1, 1) + datetime.timedelta(days=R.randrange(0, 320))
def items(lang, k):
    return [dict(d=R.choice(ITEMS[lang]), q=R.randint(1, 12), p=R.randrange(500, 250000) / 100) for _ in range(k)]
def typ_str(s): return json.dumps(s, ensure_ascii=False)
IM_LANG = {
 "es": dict(id="es", country="ES", recipient="Destinatario", biller="Emisor", invoice="Factura", **{"cancellation-invoice": "Factura rectificativa", "invoice-id": "Número de factura", "issuing-date": "Fecha de emisión", "delivery-date": "Fecha de entrega"}, items="Conceptos", closing="¡Gracias por su confianza!", number="Nº", date="Fecha", description="Descripción", duration="Duración", quantity="Cantidad", price="Precio", **{"total-time": "Tiempo total", "discount-of": "Descuento de", "reverse-charge": "Inversión del sujeto pasivo"}, subtotal="Base imponible", vat="IVA del", total="Total", owner="Titular", iban="IBAN"),
 "it": dict(id="it", country="IT", recipient="Destinatario", biller="Fornitore", invoice="Fattura", **{"cancellation-invoice": "Nota di credito", "invoice-id": "Numero fattura", "issuing-date": "Data fattura", "delivery-date": "Data consegna"}, items="Prestazioni", closing="Grazie per la collaborazione!", number="N.", date="Data", description="Descrizione", duration="Durata", quantity="Quantità", price="Prezzo", **{"total-time": "Tempo totale", "discount-of": "Sconto del", "reverse-charge": "Inversione contabile"}, subtotal="Imponibile", vat="IVA al", total="Totale", owner="Intestatario", iban="IBAN"),
}
DUE = {"es": "Por favor, transfiera el importe antes del", "it": "Si prega di effettuare il bonifico entro il"}
def lang_dict(l):
    d = IM_LANG[l]; body = ", ".join(f"{typ_str(k)}: {typ_str(v)}" for k, v in d.items())
    return "(" + body + ', "cancellation-notice": (id, d) => [' + d["invoice"] + ' #id], "due-text": val => [' + DUE[l] + ' *#val*:])'
def r_invoice_maker(i, lang):
    cc = {"en": "GB", "de": "DE", "es": "ES", "it": "IT"}[lang]
    ib = {"GB": lambda: iban("GB", "NWBK" + "".join(R.choice("0123456789") for _ in range(14))), "DE": lambda: iban("DE", "".join(R.choice("0123456789") for _ in range(18))),
          "ES": lambda: iban("ES", "".join(R.choice("0123456789") for _ in range(20))), "IT": lambda: iban("IT", "X" + "".join(R.choice("0123456789") for _ in range(22)))}[cc]()
    vat = {"en": 0.2, "de": 0.19, "es": 0.21, "it": 0.22}[lang]
    d = date(); no = f"{d.year}-{R.randint(100, 999)}"; its = items(lang, R.randint(2, 5)); s = seller(lang)
    vid = cc + str(R.randint(100000000, 999999999))
    rows = ",".join(f'(date: "{(d - datetime.timedelta(days=R.randint(1, 20))).isoformat()}", description: {typ_str(x["d"])}, quantity: {x["q"]}, price: {x["p"]})' for x in its)
    sub = sum(x["p"] * x["q"] for x in its)  # typst: sum of price*quantity in order
    sub = 0.0
    for x in its: sub = sub + x["p"] * x["q"]
    tot = sub - 0 + sub * vat
    lang_arg = typ_str(lang) if lang in ("en", "de") else lang_dict(lang)
    src = f'''#import "@preview/invoice-maker:1.1.0": *
#show: invoice.with(language: {lang_arg}, invoice-id: "{no}", issuing-date: "{d.isoformat()}", delivery-date: "{(d - datetime.timedelta(days=2)).isoformat()}",
 due-date: "{(d + datetime.timedelta(days=14)).isoformat()}", vat: {vat}, hourly-rate: 100,
 biller: (name: {typ_str(s)}, vat-id: "{vid}", iban: "{ib}", address: (country: "{cc}", city: "City", postal-code: "{R.randint(10000, 99999)}", street: "Main Street {R.randint(1, 99)}")),
 recipient: (name: {typ_str(seller(lang))}, vat-id: "{cc}{R.randint(100000000, 999999999)}", address: (country: "{cc}", city: "Town", postal-code: "{R.randint(10000, 99999)}", street: "Market Square {R.randint(1, 99)}")),
 items: ({rows},))
'''
    gt = dict(invoice_no=no, invoice_date=d.isoformat(), currency="EUR", total=tr2(tot), subtotal=tr2(sub), line_count=len(its),
              line_amounts=sorted(tr2(x["p"] * x["q"]) for x in its), type_code="380")
    return src, gt, s, "invoice-maker 1.1.0 (ISC)", {"total": "%.2f" % tr2(tot), "number": no}
LR = {"en": dict(labels={}, cur="$", money=None, meta=lambda d, due: {"Issued": d.strftime("%B %-d, %Y"), "Due": due.strftime("%B %-d, %Y")}, tax=("Sales tax", 0.08), curc="USD"),
      "nl": dict(labels={"title": "Factuur", "bill-to": "Factuur aan", "description": "Omschrijving", "quantity": "Aantal", "price": "Prijs", "amount": "Bedrag", "subtotal": "Subtotaal", "total": "Totaal te betalen", "payment": "Betaling", "page": "Pagina", "of": "van"},
                 cur="", money='v => "€ " + format-money(v, currency: "", thousands: ".", decimal: ",")', meta=lambda d, due: {"Factuurdatum": d.strftime("%d-%m-%Y"), "Vervaldatum": due.strftime("%d-%m-%Y")}, tax=("BTW 21%", 0.21), curc="EUR"),
      "fr": dict(labels={"title": "Facture", "bill-to": "Facturé à", "description": "Désignation", "quantity": "Qté", "price": "Prix unitaire", "amount": "Montant", "subtotal": "Total HT", "total": "Total TTC", "payment": "Règlement", "page": "Page", "of": "sur"},
                 cur="", money='v => format-money(v, currency: "", thousands: " ", decimal: ",") + " €"', meta=lambda d, due: {"Date de facture": d.strftime("%d/%m/%Y"), "Échéance": due.strftime("%d/%m/%Y")}, tax=("TVA 20 %", 0.20), curc="EUR")}
def r_ledger_rail(i, lang):
    c = LR[lang]; d = date(); due = d + datetime.timedelta(days=30); no = f"{R.choice(['INV', 'F', 'FAC', 'NR'])}-{d.year}{R.randint(1000, 9999)}"
    its = items(lang, R.randint(2, 5)); s = seller(lang)
    rows = ",".join(f'(description: {typ_str(x["d"])}, quantity: {x["q"]}, price: {x["p"]})' for x in its)
    sub = 0.0
    for x in its: sub = sub + x["q"] * x["p"]
    tax = round(sub * c["tax"][1] + 0, 2); tax = float(f"{sub * c['tax'][1]:.2f}") if False else tax
    tot = sub + tax
    meta = "(" + ", ".join(f"{typ_str(k)}: {typ_str(v)}" for k, v in c["meta"](d, due).items()) + ",)"
    labels = "(" + ", ".join(f"{typ_str(k)}: {typ_str(v)}" for k, v in c["labels"].items()) + ",)" if c["labels"] else "(:)"
    money = f", money: {c['money']}" if c["money"] else ""
    src = f'''#import "@preview/ledger-rail:0.1.0": *
#show: invoice.with(company: {typ_str(s)}, number: "{no}", meta: {meta}, bill-to: (name: {typ_str(seller(lang))}), items: ({rows},),
 currency: "{c['cur'] or '$'}"{money}, tax: (label: {typ_str(c['tax'][0])}, rate: {c['tax'][1]}), labels: {labels})
'''
    fmt = (lambda v: "{:,.2f}".format(v)) if lang == "en" else (lambda v: "{:,.2f}".format(v).replace(",", "X").replace(".", ",").replace("X", "." if lang == "nl" else " "))
    gt = dict(invoice_no=no, invoice_date=d.isoformat(), currency=c["curc"], total=round(tot, 2), subtotal=round(sub, 2), line_count=len(its),
              line_amounts=sorted(round(x["q"] * x["p"], 2) for x in its), type_code="380")
    return src, gt, s, "ledger-rail 0.1.0 (MIT AND MIT-0)", {"total": fmt(round(tot, 2)), "number": no}
def r_rubrol(i, lang):
    d = date(); due = d + datetime.timedelta(days=30); no = f"INV-{d.year}-{R.randint(1000, 9999)}"; its = items("en", R.randint(2, 5)); s = seller("en")
    rate = R.choice([0.2, 0.19, 0.21]); cur, sym = R.choice([("EUR", "€"), ("GBP", "£")])
    rows = ",".join(f'(name: {typ_str(x["d"])}, qty: {x["q"]}, unit-price: {x["p"]})' for x in its)
    sub = 0.0
    for x in its: sub = sub + float(x["q"]) * float(x["p"])
    tot = sub + sub * rate
    src = f'''#import "@preview/rubrol-invoice:0.1.0": *
#show: invoice.with(invoice-number: "{no}", issued-date: "{d.isoformat()}", due-date: "{due.isoformat()}", status: "DUE", currency: "{cur}", currency-symbol: "{sym}",
 seller: (name: {typ_str(s)}, vat-id: "GB{R.randint(100000000, 999999999)}", address: "{R.randint(1, 99)} High Street", city: "London"),
 buyer: (name: {typ_str(seller("en"))}, vat-id: "GB{R.randint(100000000, 999999999)}", address: "{R.randint(1, 99)} Station Road", city: "Leeds"),
 items: ({rows},), tax-rate: {rate}, payment-details: (bank: "Bank", iban: "{iban("GB", "NWBK" + "".join(R.choice("0123456789") for _ in range(14)))}", bic: "NWBKGB2L"))
'''
    gt = dict(invoice_no=no, invoice_date=d.isoformat(), currency=cur, total=round(tot, 2), subtotal=round(sub, 2), line_count=len(its),
              line_amounts=sorted(round(x["q"] * x["p"], 2) for x in its), type_code="380")
    t = round(tot, 2); ts = repr(t).rstrip("0").rstrip(".") if "." in repr(t) else repr(t)
    return src, gt, s, "rubrol-invoice 0.1.0 (Apache-2.0)", {"total": ts, "number": no}
PLAN = [(r_invoice_maker, l) for l in ("en", "en", "de", "de", "es", "es", "it", "it")] + [(r_ledger_rail, l) for l in ("en", "nl", "nl", "fr")] + [(r_rubrol, "en"), (r_rubrol, "en")]
os.makedirs(OUT, exist_ok=True); out = []; ok = 0
for i, (fn, lang) in enumerate(PLAN):
    src, gt, s, tmpl, probes = fn(i, lang)
    name = f"ty_{i:02d}_{tmpl.split()[0]}_{lang}"
    open(f"{OUT}/{name}.typ", "w").write(src)
    try:
        typst.compile(f"{OUT}/{name}.typ", output=f"{OUT}/{name}.pdf")
    except Exception as e:
        print(name, "COMPILE FAIL", str(e)[:300]); continue
    t = subprocess.run(["pdftotext", f"{OUT}/{name}.pdf", "-"], capture_output=True, text=True).stdout
    chk = {k: (v in t) for k, v in probes.items()}
    print(name, "probes", chk, "chars", len(t))
    out.append(dict(file=name + ".pdf", lang=lang, template=tmpl, seller=s, gt=gt, probes_found=chk))
json.dump(out, open(f"{OUT}/gt.json", "w"), indent=1, ensure_ascii=False)
