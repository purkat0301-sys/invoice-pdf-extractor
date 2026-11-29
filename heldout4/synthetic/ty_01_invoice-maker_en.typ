#import "@preview/invoice-maker:1.1.0": *
#show: invoice.with(language: "en", invoice-id: "2026-662", issuing-date: "2026-01-28", delivery-date: "2026-01-26",
 due-date: "2026-02-11", vat: 0.2, hourly-rate: 100,
 biller: (name: "Nordlicht Vesta Ltd", vat-id: "GB880360624", iban: "GB05NWBK44921947852405", address: (country: "GB", city: "City", postal-code: "37742", street: "Main Street 78")),
 recipient: (name: "Noorder Juniper Inc.", vat-id: "GB310138104", address: (country: "GB", city: "Town", postal-code: "18467", street: "Market Square 67")),
 items: ((date: "2026-01-15", description: "Data migration", quantity: 4, price: 1094.2),(date: "2026-01-12", description: "Training session", quantity: 3, price: 2303.97),(date: "2026-01-08", description: "Data migration", quantity: 3, price: 1895.05),(date: "2026-01-23", description: "Training session", quantity: 2, price: 2200.43),(date: "2026-01-19", description: "Server hosting", quantity: 4, price: 209.79),))
