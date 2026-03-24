import yfinance as yf
import pandas as pd
from datetime import datetime

def force_download_yahoo():
    symbol = "159977.SZ"
    print(f"开始使用 yfinance 跨网拉取: {symbol}")
    
    try:
        # 获取最大历史数据
        ticker = yf.Ticker(symbol)
        df = ticker.history(period="max")
    except Exception as e:
        print(f"yfinance 拉取失败: {e}")
        return

    if df is None or df.empty:
        print("错误: yfinance 未返回任何数据！")
        return
        
    print(f"成功获取数据，条数: {len(df)}")
    
    # 格式化
    df = df.reset_index()
    df['Date'] = df['Date'].dt.strftime('%Y-%m-%d')
    df = df.rename(columns={
        "Date": "date",
        "Open": "open",
        "Close": "close",
        "High": "high",
        "Low": "low",
        "Volume": "volume"
    })
    
    save_path = "/Users/dezhishanyuan/Desktop/vnpy/gem_10y_data.csv"
    df.to_csv(save_path, index=False)
    print(f"【全球数据已固化】保存至: {save_path}")

if __name__ == "__main__":
    force_download_yahoo()
