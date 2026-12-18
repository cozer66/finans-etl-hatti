import json
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation
import pandas as pd

logger = logging.getLogger("transform")


def veriyi_donustur(ham_kayitlar: list[dict]) -> tuple[pd.DataFrame, list[dict]]:
    """
    Ham kayıtları doğrular ve ikiye ayırır:
    1. Temiz kayıtlar -> pandas DataFrame
    2. Karantina kayıtları -> list of dict (hata nedenleri ile birlikte)
    """
    temiz_satirlar = []
    karantina_listesi = []

    for kayit in ham_kayitlar:
        sembol = kayit.get("sembol")
        tarih_ham = kayit.get("tarih")
        kapanis_ham = kayit.get("kapanis")
        hatalar = []

        # 1. Sembol kontrolü
        if not sembol or not isinstance(sembol, str):
            hatalar.append("Sembol eksik veya geçersiz")

        # 2. Tarih kontrolü 
        tarih_gecerli = None
        try:
            tarih_gecerli = datetime.strptime(str(tarih_ham), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            hatalar.append(f"Geçersiz tarih formatı: {tarih_ham}")

        # 3. Kapanış fiyatı kontrolü 
        kapanis_gecerli = None
        try:
            if kapanis_ham is None or isinstance(kapanis_ham, bool):
                raise InvalidOperation("Boş veya boolean değer")
            fiyat = Decimal(str(kapanis_ham))
            if fiyat <= 0:
                hatalar.append(f"Kapanış fiyatı pozitif değil: {fiyat}")
            else:
                kapanis_gecerli = fiyat.quantize(Decimal("0.000001"))
        except (InvalidOperation, ValueError, TypeError):
            hatalar.append(f"Sayısal olmayan kapanış fiyatı: {kapanis_ham}")

        # Temiz mi, Karantina mı?
        if hatalar:
            karantina_listesi.append({
                "sembol": str(sembol) if sembol is not None else None,
                "tarih_ham": str(tarih_ham) if tarih_ham is not None else None,
                "ham_veri": json.dumps(kayit, ensure_ascii=False),
                "hata_nedeni": " | ".join(hatalar)
            })
        else:
            temiz_satirlar.append({
                "sembol": sembol.strip().upper(),
                "tarih": tarih_gecerli,
                "kapanis": kapanis_gecerli
            })

    temiz_df = pd.DataFrame(temiz_satirlar)

    # Aynı (sembol, tarih) kopyaları varsa sonuncuyu tut
    if not temiz_df.empty:
        onceki_sayi = len(temiz_df)
        temiz_df = temiz_df.drop_duplicates(subset=["sembol", "tarih"], keep="last")
        tekrar_sayisi = onceki_sayi - len(temiz_df)
        if tekrar_sayisi > 0:
            logger.warning(f"{tekrar_sayisi} adet tekrarlı (duplicate) satır temizlendi.")

    logger.info(
        f"Dönüştürme tamamlandı -> Temiz: {len(temiz_df)}, Karantina: {len(karantina_listesi)}"
    )
    return temiz_df, karantina_listesi


if __name__ == "__main__":
    test_verisi = [
        {"sembol": "USD/TRY", "tarih": "2026-12-15", "kapanis": 35.1234},
        {"sembol": "EUR/TRY", "tarih": "2026-12-15", "kapanis": -38.5},       # Negatif fiyat
        {"sembol": "GBP/TRY", "tarih": "2026-99-99", "kapanis": 44.2},        # Bozuk tarih
        {"sembol": "CHF/TRY", "tarih": "2026-12-15", "kapanis": None},        # Eksik fiyat
    ]

    temiz, karantina = veriyi_donustur(test_verisi)
    print("\n--- TEMİZ VERİ ---")
    print(temiz)
    print("\n--- KARANTİNA VERİSİ ---")
    for k in karantina:
        print(k)