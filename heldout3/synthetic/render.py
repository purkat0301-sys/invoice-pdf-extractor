"""Group B of heldout3: invoices rendered by the third-party InvoiceGenerator library (BSD, v1.2.0,
https://github.com/creckx/InvoiceGenerator) with its own layout and translations (en, cs, pt_BR).
Data are seeded random values; ground truth = the values passed to the library.
Fixed before any v0.5 code change. The PDFs are never opened or printed."""
import os, random, json, datetime, warnings
from decimal import Decimal
warnings.filterwarnings("ignore")
OUT = "/workspace/forge/heldout3_src/synth"
PLAN = [("en", "en_US", "USD"), ("en", "en_US", "USD"), ("en", "en_GB", "GBP"), ("en", "en_IE", "EUR"),
        ("cs", "cs_CZ", "CZK"), ("cs", "cs_CZ", "CZK"), ("cs", "cs_CZ", "EUR"), ("cs", "cs_CZ", "CZK"),
        ("pt_BR", "pt_BR", "BRL"), ("pt_BR", "pt_BR", "BRL"), ("pt_BR", "pt_BR", "BRL"), ("pt_BR", "pt_BR", "USD")]
TAX = {"en": [Decimal(20), Decimal(10), Decimal(0)], "cs": [Decimal(21), Decimal(12)], "pt_BR": [Decimal(0)]}
SELLERS = ["Northwind Joinery Ltd", "Bluepeak Analytics", "Harbor Lane Studio", "Kestrel Field Services", "Pivovar U Mostu s.r.o.",
           "Stavby Novák a.s.", "Tiskárna Vltava s.r.o.", "Kovo Hradec s.r.o.", "Padaria Boa Vista Ltda", "Construtora Serra Azul Ltda",
           "Café do Porto ME", "Ateliê Ipanema Ltda"]
BUYERS = ["Acorn Retail Group", "Meridian Health", "Obchod Lípa s.r.o.", "Mercado Central Ltda", "Delta Logistics"]
ITEMS = {"en": ["Consulting hours", "Oak shelving unit", "Site survey", "Data migration", "Annual support plan", "Printed brochures"],
         "cs": ["Montážní práce", "Dřevěný regál", "Doprava materiálu", "Tisk letáků", "Servisní prohlídka", "Konzultace"],
         "pt_BR": ["Serviço de instalação", "Pão francês (kg)", "Projeto arquitetônico", "Manutenção mensal", "Frete", "Consultoria"]}
def main():
    from InvoiceGenerator.api import Invoice, Item, Client, Provider, Creator
    rnd = random.Random(20261129)
    gts = []
    for i, (lang, loc, cur) in enumerate(PLAN):
        os.environ["INVOICE_LANG"] = lang
        from InvoiceGenerator.pdf import SimpleInvoice
        inv = Invoice(Client(rnd.choice(BUYERS), address="12 Market Street", city="Springfield", zip_code="10001"),
                      Provider(SELLERS[i], address="5 Station Road", city="Riverton", zip_code="20002", bank_account="2600420569", bank_code="2010"),
                      Creator("Accounts Desk"))
        inv.currency = cur; inv.currency_locale = loc; inv.use_tax = (lang != "pt_BR")  # pt_BR translation of the taxable-invoice title drops the number
        inv.number = f"{rnd.choice(['INV', 'FV', 'NF', ''])}{rnd.randint(2023, 2025)}-{rnd.randint(1, 9999):04d}".lstrip("-")
        d = datetime.date(rnd.randint(2023, 2025), rnd.randint(1, 12), rnd.randint(1, 28))
        inv.date = d; inv.payback = d + datetime.timedelta(days=rnd.choice([14, 30]))
        lines = []
        for _ in range(rnd.randint(1, 5)):
            cnt = rnd.randint(1, 12); price = Decimal(rnd.randint(5, 900))
            it = Item(cnt, price, description=rnd.choice(ITEMS[lang]), unit=rnd.choice(["pcs", "h", "kg"]), tax=rnd.choice(TAX[lang]))
            inv.add_item(it); lines.append(float(it.total))
        path = f"{OUT}/ig_{i:02d}_{loc}.pdf"
        SimpleInvoice(inv).gen(path, generate_qr_code=False)
        gts.append({"file": os.path.basename(path), "lang": lang, "locale": loc, "seller": SELLERS[i],
                    "gt": {"invoice_no": inv.number, "invoice_date": d.isoformat(), "currency": cur,
                           "total": float(inv.price_tax), "subtotal": float(inv.price), "line_count": len(lines),
                           "line_amounts": sorted(lines), "type_code": "380"}})
    json.dump(gts, open(f"{OUT}/gt.json", "w"), indent=1, ensure_ascii=False)
    print("rendered", len(gts))
main()
