import logging
from datetime import datetime
import pandas as pd
import pyodbc

logger = logging.getLogger("load")

SERVER = r"DESKTOP-CEREN\SQLEXPRESS"
DATABASE = "FinansETL"


def _odbc_surucu_bul() -> str:
    """Bilgisayarda kurulu en uygun SQL Server ODBC sürücüsünü seçer."""
    kurulu = pyodbc.drivers()
    tercihler = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    ]
    for surucu in tercihler:
        if surucu in kurulu:
            return surucu
    raise RuntimeError(f"Uygun SQL Server ODBC sürücüsü bulunamadı. Kurulu sürücüler: {kurulu}")


def baglanti_kur() -> pyodbc.Connection:
    """Windows Authentication ile yerel SQL Server'a bağlanır."""
    surucu = _odbc_surucu_bul()
    ekstra = "TrustServerCertificate=yes;" if "ODBC Driver" in surucu else ""
    conn_str = (
        f"DRIVER={{{surucu}}};"
        f"SERVER={SERVER};"
        f"DATABASE={DATABASE};"
        f"Trusted_Connection=yes;"
        f"{ekstra}"
    )
    return pyodbc.connect(conn_str)


def varlik_haritasi_getir(cursor: pyodbc.Cursor) -> dict[str, int]:
    """dbo.varliklar tablosundan {'USD/TRY': 1, ...} eşleştirme sözlüğünü çeker."""
    cursor.execute("SELECT sembol, varlik_id FROM dbo.varliklar WHERE aktif_mi = 1")
    return {satir.sembol: satir.varlik_id for satir in cursor.fetchall()}


def temiz_veriyi_yukle(cursor: pyodbc.Cursor, temiz_df: pd.DataFrame) -> int:
    """
    Temiz kayıtları dbo.fiyat_gecmisi tablosuna MERGE (UPSERT) ile yükler.
    Kayıt zaten varsa günceller, yoksa ekler.
    """
    if temiz_df.empty:
        logger.info("Yüklenecek temiz kayıt yok.")
        return 0

    varlik_map = varlik_haritasi_getir(cursor)

    merge_sql = """
    MERGE dbo.fiyat_gecmisi AS hedef
    USING (SELECT ? AS varlik_id, ? AS tarih, ? AS kapanis) AS kaynak
    ON (hedef.varlik_id = kaynak.varlik_id AND hedef.tarih = kaynak.tarih)
    WHEN MATCHED THEN
        UPDATE SET
            hedef.kapanis = kaynak.kapanis,
            hedef.guncelleme_zamani = SYSDATETIME()
    WHEN NOT MATCHED THEN
        INSERT (varlik_id, tarih, kapanis)
        VALUES (kaynak.varlik_id, kaynak.tarih, kaynak.kapanis);
    """

    islenen = 0
    for satir in temiz_df.itertuples(index=False):
        varlik_id = varlik_map.get(satir.sembol)
        if varlik_id is None:
            logger.warning(f"Tanımsız sembol atlandı: {satir.sembol}")
            continue
        cursor.execute(merge_sql, (varlik_id, satir.tarih, satir.kapanis))
        islenen += 1

    logger.info(f"dbo.fiyat_gecmisi tablosuna {islenen} satır MERGE edildi.")
    return islenen


def karantina_yukle(cursor: pyodbc.Cursor, karantina_listesi: list[dict]) -> int:
    """Bozuk kayıtları dbo.karantina_kayitlar tablosuna kaydeder."""
    if not karantina_listesi:
        return 0

    insert_sql = """
    INSERT INTO dbo.karantina_kayitlar (sembol, tarih_ham, ham_veri, hata_nedeni)
    VALUES (?, ?, ?, ?)
    """
    parametreler = [
        (k["sembol"], k["tarih_ham"], k["ham_veri"], k["hata_nedeni"])
        for k in karantina_listesi
    ]
    cursor.executemany(insert_sql, parametreler)
    logger.warning(f"dbo.karantina_kayitlar tablosuna {len(parametreler)} hatalı kayıt yazıldı.")
    return len(parametreler)


def etl_logu_yaz(
    cursor: pyodbc.Cursor,
    baslangic: datetime,
    bitis: datetime,
    islenen_satir: int,
    karantina_satir: int,
    durum: str,
    hata_mesaji: str | None = None,
) -> None:
    """ETL çalışma özetini dbo.etl_loglari tablosuna kaydeder."""
    cursor.execute(
        """
        INSERT INTO dbo.etl_loglari
            (calisma_baslangic, calisma_bitis, islenen_satir, karantina_satir, durum, hata_mesaji)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (baslangic, bitis, islenen_satir, karantina_satir, durum, hata_mesaji),
    )


def veritabanina_yukle(
    temiz_df: pd.DataFrame,
    karantina_listesi: list[dict],
    baslangic: datetime,
) -> tuple[int, int]:
    """
    Tüm yükleme adımlarını tek bir transaction içinde güvenli şekilde çalıştırır.
    Hata olursa değişiklikleri geri alır (rollback) ve hatayı etl_loglari tablosuna yazar.
    """
    conn = baglanti_kur()
    cursor = conn.cursor()
    islenen = 0
    karantina = 0

    try:
        islenen = temiz_veriyi_yukle(cursor, temiz_df)
        karantina = karantina_yukle(cursor, karantina_listesi)
        etl_logu_yaz(cursor, baslangic, datetime.now(), islenen, karantina, "BASARILI")
        conn.commit()
        logger.info("Veritabanı işlemi başarıyla commit edildi.")
        return islenen, karantina

    except Exception as hata:
        conn.rollback()
        logger.error(f"Yükleme sırasında hata oluştu, rollback yapıldı: {hata}")
        try:
            etl_logu_yaz(cursor, baslangic, datetime.now(), 0, 0, "HATALI", str(hata))
            conn.commit()
        except Exception:
            pass
        raise

    finally:
        cursor.close()
        conn.close()