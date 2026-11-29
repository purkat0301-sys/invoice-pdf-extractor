#import "@preview/invoice-maker:1.1.0": *
#show: invoice.with(language: "en", invoice-id: "2026-371", issuing-date: "2026-07-13", delivery-date: "2026-07-11",
 due-date: "2026-07-27", vat: 0.2, hourly-rate: 100,
 biller: (name: "Fjordline Lumen LLC", vat-id: "GB316959028", iban: "GB85NWBK29055412403135", address: (country: "GB", city: "City", postal-code: "38162", street: "Main Street 26")),
 recipient: (name: "Kestrel Brightwater LLC", vat-id: "GB932538640", address: (country: "GB", city: "Town", postal-code: "87076", street: "Market Square 91")),
 items: ((date: "2026-07-07", description: "Data migration", quantity: 9, price: 1502.59),(date: "2026-07-10", description: "Data migration", quantity: 1, price: 194.45),))
