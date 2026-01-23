from handler import lambda_handler

event = {
    "year": "2026",
    "month": "01",
    "day": "08",
    "output_bucket": "recomart-data-lake",
    "output_prefix": "data-quality/"
}

response = lambda_handler(event, None)
print(response)
