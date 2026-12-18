import logging
import os
from datetime import date, timedelta
import requests

# Log klasörünü oluştur ve logging ayarlarını yap
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.FileHandler("logs/etl.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("extract")

BASE_URL = "https://api.frankfurter.app"
SEMOLLER = ["USD", "EUR", "GBP", "CHF"]


def kur_verisi_cek(gun_sayisi: int = 60) -> list[dict]:
    """
    Frankfurter API'den belirtilen gün sayısı kadar geçmiş döviz kurlarını (TRY bazında) çeker.
    Her kayıt ham (raw) sözlük formatında döner.
    """
    bitis = date.today()
    baslangic = bitis - timedelta(days=gun_sayisi)
    ham_kayitlar = []

    logger.info(f"Veri çekme başladı: {baslangic} -> {bitis}")

    for baz_doviz in SEMOLLER:
        url = f"{BASE_URL}/{baslangic}..{bitis}"
        params = {"from": baz_doviz, "to": "TRY"}

        try:
            yanit = requests.get(url, params=params, timeout=15)
            yanit.raise_for_status()
            veri = yanit.json()

            rates = veri.get("rates", {})
            for tarih_str, kur_sozlugu in rates.items():
                ham_kayitlar.append({
                    "sembol": f"{baz_doviz}/TRY",
                    "tarih": tarih_str,
                    "kapanis": kur_sozlugu.get("TRY")
                })

            logger.info(f"{baz_doviz}/TRY için {len(rates)} günlük kayıt çekildi.")

        except requests.RequestException as hata:
            logger.error(f"{baz_doviz}/TRY çekilirken API hatası oluştu: {hata}")

    logger.info(f"Toplam {len(ham_kayitlar)} ham kayıt toplandı.")
    return ham_kayitlar


if __name__ == "__main__":
    ornek = kur_verisi_cek(gun_sayisi=5)
    print("\nİlk 3 ham kayıt:", ornek[:3])