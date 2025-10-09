CREATE SCHEMA IF NOT EXISTS "market";

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables
                   WHERE table_schema='market' AND table_name='ticker') THEN
        RETURN;
    END IF;

    IF (SELECT COUNT(*) FROM market.ticker) = 0 THEN
        INSERT INTO market.ticker (symbol, name, sector) VALUES
        ('AAPL','Apple Inc.','Technology'),
        ('MSFT','Microsoft Corp.','Technology'),
        ('TSLA','Tesla Inc.','Automotive'),
        ('AMZN','Amazon.com, Inc.','Retail'),
        ('GOOGL','Alphabet Inc.','Communication Services'),
        ('META','Meta Platforms, Inc.','Communication Services'),
        ('NVDA','NVIDIA Corp.','Semiconductors'),
        ('NFLX','Netflix, Inc.','Entertainment'),
        ('ORCL','Oracle Corp.','Technology'),
        ('IBM','International Business Machines','Technology');
    END IF;
END $$;
