#import "@preview/rubrol-invoice:0.1.0": *
#show: invoice.with(invoice-number: "INV-2026-7068", issued-date: "2026-11-02", due-date: "2026-12-02", status: "DUE", currency: "EUR", currency-symbol: "€",
 seller: (name: "Vesta Fjordline Inc.", vat-id: "GB641577063", address: "19 High Street", city: "London"),
 buyer: (name: "Hollandse Oceanic Ltd", vat-id: "GB189025970", address: "40 Station Road", city: "Leeds"),
 items: ((name: "Server hosting", qty: 6, unit-price: 666.42),(name: "Website maintenance", qty: 1, unit-price: 2200.96),), tax-rate: 0.19, payment-details: (bank: "Bank", iban: "GB93NWBK34766027622926", bic: "NWBKGB2L"))
