import ssl
import time
from datetime import date, datetime
from urllib.parse import quote

import httpx

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.in/option-chain",
}
SYMBOLS = ("NIFTY", "BANKNIFTY")
REQUEST_GAP_SECONDS = 1.1

ctx = ssl.create_default_context()
ctx.load_default_certs()


def upcoming(labels):
    today = date.today()
    kept = []
    for label in labels:
        day = datetime.strptime(label.strip(), "%d-%b-%Y").date()
        if day >= today:
            kept.append((label.strip(), day))
    return kept


def points(raw):
    if raw in (None, ""):
        return None
    value = float(raw)
    if value <= 0:
        return None
    if value <= 1:
        return value * 100
    return value


def atm(put_iv, call_iv):
    values = [value for value in (put_iv, call_iv) if value]
    if not values:
        return None
    return sum(values) / len(values)


def cell(left, right, digits=1):
    shown = []
    for value in (left, right):
        shown.append("-" if value is None else f"{value:.{digits}f}")
    return "/".join(shown)


def difference(left, right):
    # NSE reports 0 for contracts with no trade or no quote, so 0 is not a price.
    left, right = float(left or 0), float(right or 0)
    if left <= 0 or right <= 0:
        return None
    return left - right


def amount(value):
    return "-" if value is None else f"{value:.2f}"


def fetch_chains(session, symbol):
    info = session.get(
        f"https://www.nseindia.in/api/option-chain-contract-info?symbol={symbol}"
    ).json()

    chains = []
    for label, day in upcoming(info["expiryDates"])[:7]:
        time.sleep(REQUEST_GAP_SECONDS)
        records = session.get(
            "https://www.nseindia.in/api/option-chain-v3"
            f"?type=Indices&symbol={symbol}&expiry={quote(label)}"
        ).json()["records"]
        puts = {}
        calls = {}
        for row in records["data"]:
            strike = float(row["strikePrice"])
            if row.get("PE"):
                puts[strike] = row["PE"]
            if row.get("CE"):
                calls[strike] = row["CE"]
        chains.append({
            "label": label,
            "day": day,
            "spot": float(records["underlyingValue"]),
            "puts": puts,
            "calls": calls,
        })
    return chains


def print_table(symbol, chains, chosen=None):
    today = date.today()
    spot = chains[0]["spot"]
    title = f"{symbol} Spot - {spot:.2f}"
    if chosen is not None:
        title += f" | Strike - {chosen:g}"
    print(f"\n\n                            || {title} ||\n\n")
    print(
        f"{'Pair':<22} | {'DTE':>7} | {'Put IV':>11} | {'ATM IV':>11} | "
        f"{'Debit':>8} | {'Sell Slip':>10} | {'Buy Slip':>9}\n"
    )
    for front, back in zip(chains, chains[1:]):
        common = set(front["puts"]) & set(back["puts"])
        strike = min(common, key=lambda item: abs(item - spot), default=None) if chosen is None else chosen
        # A chosen strike may not be listed in every expiry; that row shows dashes.
        short, long = front["puts"].get(strike, {}), back["puts"].get(strike, {})
        debit = difference(long.get("lastPrice"), short.get("lastPrice"))
        sell_slip = difference(short.get("lastPrice"), short.get("buyPrice1"))
        buy_slip = difference(long.get("sellPrice1"), long.get("lastPrice"))
        front_put = points(short.get("impliedVolatility"))
        back_put = points(long.get("impliedVolatility"))
        front_atm = atm(
            front_put,
            points((front["calls"].get(strike) or {}).get("impliedVolatility")),
        )
        back_atm = atm(
            back_put,
            points((back["calls"].get(strike) or {}).get("impliedVolatility")),
        )
        pair = f"{front['label'][:6]} / {back['label'][:6]}"
        days = cell((front["day"] - today).days, (back["day"] - today).days, digits=0)
        print(
            f"{pair:<22} | {days:>7} | {cell(front_put, back_put):>11} | {cell(front_atm, back_atm):>11} | "
            f"{amount(debit):>8} | {amount(sell_slip):>10} | {amount(buy_slip):>9}\n"
        )


def ask(prompt):
    try:
        return input(prompt).strip().lower()
    except EOFError:
        print()
        return "n"


def ask_yes_no(prompt):
    while True:
        answer = ask(prompt)
        if answer in ("y", "n"):
            return answer == "y"
        print("Please enter y or n.")


def check_strikes(symbol, chains):
    # A row needs both of its expiries, so only offer strikes that some adjacent pair shares.
    available = set()
    for front, back in zip(chains, chains[1:]):
        available |= set(front["puts"]) & set(back["puts"])

    while ask_yes_no(f"\nDo you want to check {symbol}? (y/n): "):
        answer = ask(f"Enter {symbol} strike price: ")
        try:
            strike = float(answer)
        except ValueError:
            print(f"'{answer}' is not a number.")
            continue
        if strike not in available:
            nearest = sorted(available, key=lambda item: abs(item - strike))[:4]
            listed = ", ".join(f"{item:g}" for item in sorted(nearest))
            print(f"No {symbol} table for strike {answer}. Nearest strikes: {listed}")
            continue
        print_table(symbol, chains, strike)


with httpx.Client(headers=headers, timeout=20, follow_redirects=True, verify=ctx) as session:
    session.get("https://www.nseindia.in/option-chain")
    results = [(symbol, fetch_chains(session, symbol)) for symbol in SYMBOLS]

for symbol, chains in results:
    print_table(symbol, chains)

for symbol, chains in results:
    check_strikes(symbol, chains)
