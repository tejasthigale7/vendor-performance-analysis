import pandas as pd
import os
import logging
import sqlite3
from ingestion_db import ingest_db

os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    filename = "logs/get_vendor_summary.log",
    level = logging.DEBUG,
    format = "%(asctime)s - %(levelname  )s - %(message)s",
    filemode = "a"
)

def create_vendor_summary(conn):
    """
    This function will merge different tables to get overall vendor summary and adding new columns in the result data
    """
    vendor_sales_summary = pd.read_sql_query("""WITH FreightSummary AS (
    SELECT 
        VendorNumber, 
        SUM(Freight) as FreightCost 
    FROM vendor_invoice 
    GROUP BY VendorNumber
    ),
    
    PurshaseSummary AS (
        SELECT 
            p.VendorNumber, 
            p.VendorName, 
            p.Brand, 
            p.Description,
            p.PurchasePrice, 
            pp.Price as ActualPrice,
            pp.Volume,
            SUM(p.Quantity) as TotalPurchaseQuantity, 
            SUM(p.Dollars) as TotalPurchaseDollars
        FROM purchases p
        JOIN purchase_prices pp
            ON p.Brand = pp.Brand
        where p.PurchasePrice > 0
        GROUP BY 
            p.VendorNumber, 
            p.VendorName, 
            p.Brand,
            p.Description,
            p.PurchasePrice, 
            pp.Price,
            pp.Volume
    ),
    
    salesSummary AS (
        SELECT 
            VendorNo, 
            Brand, 
            SUM(SalesQuantity) as TotalSalesQuantity,
            SUM(SalesDollars) as TotalSalesDollars,
            SUM(SalesPrice) as TotalSalesPrice,
            SUM(ExciseTax) as TotalExciseTax
        FROM sales
        GROUP BY 
            VendorNo, 
            Brand 
    )
    
    SELECT
        ps.VendorNumber, 
        ps.VendorName, 
        ps.Brand, 
        ps.Description,
        ps.PurchasePrice, 
        ps.ActualPrice,
        ps.Volume,
        ps.TotalPurchaseQuantity, 
        ps.TotalPurchaseDollars,
        ss.TotalSalesQuantity,
        ss.TotalSalesDollars,
        ss.TotalSalesPrice,
        ss.TotalExciseTax,
        fs.FreightCost
    FROM PurshaseSummary ps
    LEFT JOIN salesSummary ss
        ON ps.VendorNumber = ss.VendorNo
        AND ps.Brand = ss.Brand
    LEFT JOIN FreightSummary fs
        ON ps.VendorNumber = fs.VendorNumber
    ORDER BY
        ps.TotalPurchaseDollars DESC    
    """,conn)

    return vendor_sales_summary

def clean_data(df):
    """
    This function will clean data
    """
    df['Volume'] = df['Volume'].astype('float64')

    df.fillna(0, inplace = True)

    df['VendorName'] = df['VendorName'].str.strip()
    df['Description'] = df['Description'].str.strip()

    df['GrossProfit'] = df['TotalSalesDollars'] - df['TotalPurchaseDollars']
    df['ProfitMargin'] = (df['GrossProfit'] / df['TotalSalesDollars'])*100
    df['StockTurnover'] = df['TotalSalesQuantity'] - df['TotalPurchaseQuantity']
    df['SalesPurchaseRatio'] = df['TotalSalesDollars']/df['TotalPurchaseDollars']

    return df

if __name__ == '__main__':
    # creating dtabase connection
    conn = sqlite3.connect('inventory.db')

    logging.info('Creating Vendor Summary Table.....')
    summary_df = create_vendor_summary(conn)
    logging.info(summary_df.head())

    logging.info('Cleaning Data.....')
    clean_df = clean_data(summary_df)
    logging.info(clean_df.head())

    logging.info('Ingesting data.....')
    ingest_db(clean_df,'vendor_sales_summary',conn)
    logging.info('Completed')