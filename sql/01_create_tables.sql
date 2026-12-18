IF NOT EXISTS (SELECT name FROM sys.databases where name = 'FinansETL')
BEGIN 
CREATE DATABASE FinansETL;
END;
GO
USE FinansETL;
GO 
IF OBJECT_ID('dbo.varliklar','u') IS NULL
BEGIN
CREATE TABLE dbo.varliklar (
    varlik_id INT IDENTITY(1,1) PRIMARY KEY,
    sembol VARCHAR(20) NOT NULL UNIQUE,
    ad NVARCHAR(100) NOT NULL,
    kategori VARCHAR(30) NOT NULL,
    aktif_mi BIT NOT NULL DEFAULT 1
);
END;
GO
IF OBJECT_ID('dbo.fiyat_gecmisi', 'U') IS NULL 
BEGIN 
CREATE TABLE dbo.fiyat_gecmisi (
    kayit_id INT IDENTITY(1,1) PRIMARY KEY,
    varlik_id INT NOT NULL,
    tarih DATE NOT NULL,
    acilis DECIMAL(18,6) NULL,
    kapanis DECIMAL(18,6) NOT NULL,
    hacim DECIMAL(18,2) NULL,
    guncelleme_zamani DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT FK_fiyat_gecmisi_varliklar 
    FOREIGN KEY (varlik_id) REFERENCES dbo.varliklar(varlik_id),
    CONSTRAINT UQ_fiyat_gecmisi_varlik_tarih
    UNIQUE (varlik_id, tarih),
    CONSTRAINT CK_fiyat_gecmisi_kapanis_pozitif
    CHECK(kapanis>0),
    CONSTRAINT CK_fiyat_gecmisi_acilis_pozitif 
    CHECK (acilis IS NULL OR acilis>0),
    CONSTRAINT CK_fiyat_gecmisi_hacim_negatif_olamaz
    CHECK(hacim IS NULL OR hacim>=0)
    );
    END;
    GO
    IF OBJECT_ID('dbo.karantina_kayitlar','U') IS NULL 
    BEGIN 
    CREATE TABLE dbo.karantina_kayitlar (
        karantina_id INT IDENTITY(1,1) PRIMARY KEY,
        sembol VARCHAR(50) NULL,
        tarih_ham VARCHAR(50) NULL,
        ham_veri NVARCHAR(MAX) NOT NULL,
        hata_nedeni NVARCHAR(255) NOT NULL,
        yakalanma_zamani DATETIME2 NOT NULL DEFAULT SYSDATETIME()
    );
    END;
    GO

    IF OBJECT_ID('dbo.etl_loglari','U') IS NULL
    BEGIN
    CREATE TABLE dbo.etl_loglari (
        log_id INT IDENTITY(1,1) PRIMARY KEY,
        calisma_baslangic DATETIME2 NOT NULL,
        calisma_bitis DATETIME2 NULL,
        islenen_satir INT NOT NULL DEFAULT 0,
        karantina_satir INT NOT NULL DEFAULT 0,
        durum VARCHAR(20) NOT NULL,
        hata_mesaji NVARCHAR(MAX) NULL,
        CONSTRAINT CK_etl_loglari_durum 
        CHECK (durum IN ('BASARILI', 'HATALI'))
    );
    END;
    GO

    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes 
        WHERE name ='IX_fiyat_gecmisi_varlik_tarih_kapanis'
        AND object_id = OBJECT_ID('dbo.fiyat_gecmisi')   
    )
    BEGIN
    CREATE NONCLUSTERED INDEX IX_fiyat_gecmisi_varlik_tarih_kapanis
    ON dbo.fiyat_gecmisi (varlik_id,tarih)
    INCLUDE (kapanis);
    END;
    GO

    INSERT INTO dbo.varliklar (sembol,ad,kategori)
    SELECT v.sembol, v.ad, v.kategori
    FROM (VALUES
    ('USD/TRY', N'Amerikan Doları / Türk Lirası', 'Doviz'),
    ('EUR/TRY', N'Euro / Türk Lirası',            'Doviz'),
    ('GBP/TRY', N'İngiliz Sterlini / Türk Lirası','Doviz'),
    ('CHF/TRY', N'İsviçre Frangı / Türk Lirası',  'Doviz')
    ) AS v(sembol,ad, kategori)
    WHERE NOT EXISTS (
        SELECT 1 FROM dbo.varliklar t WHERE t.sembol=v.sembol
    );
    GO
    USE FinansETL;
    select * from dbo.varliklar;
    
