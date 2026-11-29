#import "@preview/rubrol-invoice:0.1.0": *
#show: invoice.with(invoice-number: "INV-2026-6701", issued-date: "2026-05-16", due-date: "2026-06-15", status: "DUE", currency: "GBP", currency-symbol: "£",
 seller: (name: "Lumen Willow LLC", vat-id: "GB867276011", address: "55 High Street", city: "London"),
 buyer: (name: "Granada Uplands Ltd", vat-id: "GB437645775", address: "54 Station Road", city: "Leeds"),
 items: ((name: "Training session", qty: 9, unit-price: 1755.94),(name: "Logo design", qty: 8, unit-price: 19.7),(name: "Website maintenance", qty: 6, unit-price: 967.05),(name: "Server hosting", qty: 3, unit-price: 2144.86),), tax-rate: 0.21, payment-details: (bank: "Bank", iban: "GB54NWBK60899682646002", bic: "NWBKGB2L"))
