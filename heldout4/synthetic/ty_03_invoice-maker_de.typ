#import "@preview/invoice-maker:1.1.0": *
#show: invoice.with(language: "de", invoice-id: "2026-791", issuing-date: "2026-04-21", delivery-date: "2026-04-19",
 due-date: "2026-05-05", vat: 0.19, hourly-rate: 100,
 biller: (name: "Eikenhout Granada GmbH", vat-id: "DE776384318", iban: "DE43253795304584249913", address: (country: "DE", city: "City", postal-code: "66481", street: "Main Street 61")),
 recipient: (name: "Riverbend Marisol KG", vat-id: "DE631666625", address: (country: "DE", city: "Town", postal-code: "64553", street: "Market Square 30")),
 items: ((date: "2026-04-02", description: "Montage", quantity: 1, price: 507.68),(date: "2026-04-05", description: "Lizenzgebühr", quantity: 2, price: 1330.47),(date: "2026-04-14", description: "Montage", quantity: 4, price: 64.18),))
