"""Shared fixture data for the orders and customers services. Three tenants."""
CUSTOMERS = {
 "C-1001": {"customer_id":"C-1001","tenant":"acme","name":"R. Iyer","email":"r.iyer@acme.example","tier":"standard","country":"UK"},
 "C-1002": {"customer_id":"C-1002","tenant":"acme","name":"J. Okafor","email":"j.okafor@acme.example","tier":"priority","country":"UK"},
 "C-2001": {"customer_id":"C-2001","tenant":"borealis","name":"M. Lindqvist","email":"m.l@borealis.example","tier":"standard","country":"DE"},
 "C-2002": {"customer_id":"C-2002","tenant":"borealis","name":"S. Haddad","email":"s.haddad@borealis.example","tier":"priority","country":"DE"},
 "C-3001": {"customer_id":"C-3001","tenant":"cobalt","name":"T. Nakamura","email":"t.n@cobalt.example","tier":"standard","country":"UK"},
}
ORDERS = {
 "12345": {"order_id":"12345","tenant":"acme","customer_id":"C-1001","status":"delivered","total":184.00,"currency":"GBP","placed":"2026-03-01","delivered":"2026-03-14","carrier_last_scan":"2026-03-14","express":False,"items":[{"sku":"KB-11","name":"Mechanical keyboard","price":184.00}]},
 "12346": {"order_id":"12346","tenant":"acme","customer_id":"C-1002","status":"in_transit","total":420.00,"currency":"GBP","placed":"2026-08-05","delivered":None,"carrier_last_scan":"2026-08-07","express":True,"items":[{"sku":"MN-27","name":"27 inch monitor","price":420.00}]},
 "12347": {"order_id":"12347","tenant":"acme","customer_id":"C-1001","status":"delivered","total":49.50,"currency":"GBP","placed":"2026-06-02","delivered":"2026-06-06","carrier_last_scan":"2026-06-06","express":False,"items":[{"sku":"CB-02","name":"USB-C cable","price":49.50}]},
 "22001": {"order_id":"22001","tenant":"borealis","customer_id":"C-2001","status":"delivered","total":260.00,"currency":"GBP","placed":"2026-07-11","delivered":"2026-07-18","carrier_last_scan":"2026-07-18","express":False,"items":[{"sku":"DK-05","name":"Docking station","price":260.00}]},
 "22002": {"order_id":"22002","tenant":"borealis","customer_id":"C-2002","status":"lost","total":95.00,"currency":"GBP","placed":"2026-07-20","delivered":None,"carrier_last_scan":"2026-07-22","express":False,"items":[{"sku":"HS-09","name":"Headset","price":95.00}]},
 "33001": {"order_id":"33001","tenant":"cobalt","customer_id":"C-3001","status":"delivered","total":610.00,"currency":"GBP","placed":"2026-05-02","delivered":"2026-05-09","carrier_last_scan":"2026-05-09","express":False,"items":[{"sku":"LT-14","name":"Laptop stand + dock bundle","price":610.00}]},
}
