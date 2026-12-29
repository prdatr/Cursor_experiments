# Cursor_experiments

## NIFTY and BANKNIFTY put calendar spreads

Fetches NSE option-chain data and prints adjacent-expiry put calendar metrics at ATM strike, one table for NIFTY followed by one for BANKNIFTY.

```bash
pip install -r requirements.txt
python nifty_put_calendar_spreads.py
```

A `-` means NSE has no trade, quote or IV for that contract, which is common in far BANKNIFTY expiries.
