# Cursor_experiments

## NIFTY and BANKNIFTY put calendar spreads

Fetches NSE option-chain data and prints adjacent-expiry put calendar metrics at ATM strike, one table for NIFTY followed by one for BANKNIFTY.

```bash
pip install -r requirements.txt
python nifty_put_calendar_spreads.py
```

A `-` means NSE has no trade, quote or IV for that contract, which is common in far BANKNIFTY expiries.

After both tables, the script asks whether to check NIFTY, then takes a strike price and prints the table for that strike. It repeats until you answer `n`, then does the same for BANKNIFTY. These tables use the prices fetched at start-up, so restart the script for fresh ones.
