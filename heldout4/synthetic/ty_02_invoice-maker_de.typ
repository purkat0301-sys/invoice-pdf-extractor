#import "@preview/invoice-maker:1.1.0": *
#show: invoice.with(language: "de", invoice-id: "2026-801", issuing-date: "2026-08-10", delivery-date: "2026-08-08",
 due-date: "2026-08-24", vat: 0.19, hourly-rate: 100,
 biller: (name: "Lumen Juniper KG", vat-id: "DE706830732", iban: "DE12432032535064043767", address: (country: "DE", city: "City", postal-code: "74676", street: "Main Street 71")),
 recipient: (name: "Palisade Juniper GmbH", vat-id: "DE613269653", address: (country: "DE", city: "Town", postal-code: "56966", street: "Market Square 68")),
 items: ((date: "2026-08-09", description: "Montage", quantity: 11, price: 962.96),(date: "2026-07-26", description: "Montage", quantity: 7, price: 218.79),(date: "2026-07-22", description: "Montage", quantity: 9, price: 809.59),(date: "2026-07-30", description: "Datensicherung", quantity: 7, price: 2101.93),(date: "2026-07-31", description: "Datensicherung", quantity: 7, price: 1459.45),))
