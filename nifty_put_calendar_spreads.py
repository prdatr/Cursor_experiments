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


with httpx.Client(headers=headers, timeout=20, follow_redirects=True, verify=ctx) as session:
    session.get("https://www.nseindia.in/option-chain")
    info = session.get(
        "https://www.nseindia.in/api/option-chain-contract-info?symbol=NIFTY"
    ).json()

    labels = upcoming(info["expiryDates"])[:7]
    chains = []
    for index, (label, day) in enumerate(labels):
        if index:
            time.sleep(1.1)
        records = session.get(
            "https://www.nseindia.in/api/option-chain-v3"
            f"?type=Indices&symbol=NIFTY&expiry={quote(label)}"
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

today = date.today()
spot = chains[0]["spot"]
print(f"\n\n                            || Spot - {spot:.2f} ||\n\n")
print(
    f"{'Pair':<22} | {'DTE':>7} | {'Put IV':>11} | {'ATM IV':>11} | "
    f"{'Debit':>8} | {'Sell Slip':>10} | {'Buy Slip':>9}\n"
)
for front, back in zip(chains, chains[1:]):
    common = set(front["puts"]) & set(back["puts"])
    strike = min(common, key=lambda item: abs(item - spot))
    short, long = front["puts"][strike], back["puts"][strike]
    debit = float(long["lastPrice"]) - float(short["lastPrice"])
    sell_slip = float(short["lastPrice"]) - float(short["buyPrice1"])
    buy_slip = float(long["sellPrice1"]) - float(long["lastPrice"])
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
        f"{debit:8.2f} | {sell_slip:10.2f} | {buy_slip:9.2f}\n"
    )