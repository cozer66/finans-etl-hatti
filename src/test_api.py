from datetime import date, timedelta
import requests


def fetch_fx_rates(base: str = "USD", target: str = "TRY", days: int = 90) -> list[dict]:
    """Frankfurter API'den son N günün döviz kurlarını çeker."""
    end_date = date.today()
    start_date = end_date - timedelta(days=days)

    url = f"https://api.frankfurter.app/{start_date}..{end_date}"
    params = {"from": base, "to": target}

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()  # HTTP 4xx/5xx hatalarında exception fırlatır

    data = response.json()
    rates = data.get("rates", {})

    records = []
    for tarih, kur_dict in sorted(rates.items()):
        records.append({
            "sembol": f"{base}/{target}",
            "tarih": tarih,
            "kapanis": kur_dict.get(target),
        })

    return records


if __name__ == "__main__":
    semboller = ["USD", "EUR", "GBP"]

    for base in semboller:
        try:
            kayitlar = fetch_fx_rates(base=base, target="TRY", days=90)
            print(f"\n--- {base}/TRY ({len(kayitlar)} iş günü verisi çekildi) ---")
            print("İlk 3 kayıt:", kayitlar[:3])
            print("Son 3 kayıt:", kayitlar[-3:])
        except requests.RequestException as err:
            print(f"[HATA] {base}/TRY verisi çekilemedi: {err}")