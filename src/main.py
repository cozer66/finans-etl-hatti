import logging
from datetime import datetime
from extract import kur_verisi_cek
from transform import veriyi_donustur
from load import veritabanina_yukle

logger = logging.getLogger("main")


def etl_hattini_calistir(gun_sayisi: int = 60) -> None:
    baslangic = datetime.now()
    logger.info("=== ETL HATTI BAŞLADI ===")

    # 1. EXTRACT
    ham_kayitlar = kur_verisi_cek(gun_sayisi=gun_sayisi)

    # 2. TRANSFORM
    temiz_df, karantina_listesi = veriyi_donustur(ham_kayitlar)

    # 3. LOAD
    islenen, karantina = veritabanina_yukle(temiz_df, karantina_listesi, baslangic)

    logger.info(
        f"=== ETL HATTI TAMAMLANDI | İşlenen: {islenen}, Karantina: {karantina} ==="
    )


if __name__ == "__main__":
    etl_hattini_calistir(gun_sayisi=60)