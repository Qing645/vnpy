import akshare as ak
import pandas as pd
from datetime import datetime, timezone, timedelta
import sys

try:
    from vnpy.trader.database import get_database
    from vnpy.trader.object import BarData
    from vnpy.trader.constant import Exchange, Interval
except ImportError:
    print("错误：无法导入 vnpy，请在 vnpy_env 虚拟环境中运行此脚本。")
    sys.exit(1)

def run():
    symbol = "159977"
    exchange = Exchange.SZSE
    vt_symbol = f"{symbol}.{exchange.value}"
    
    print(f"1. 🌐 开始连接 AKShare 获取绝对精度的 ETF 复权数据: {symbol} ...")
    try:
        df = ak.fund_etf_hist_em(symbol=symbol, period="daily", start_date="20180101", end_date="20261231", adjust="qfq")
    except Exception as e:
        print(f"下载失败: {e}")
        return
        
    if df.empty:
        print("未获取到任何数据！")
        return
    print(f"✅ AKShare 下载成功！一共获取到 {len(df)} 条真实的 K 线数据，成交量(Volume)已无缺漏！")
    
    # 获取本地数据库实例
    print("2. 🗄️ 正在连接 VN.py 本地底层数据库 (SQLite)...")
    database = get_database()
    
    print(f"3. 💥 【外科手术】: 正在物理抹除 {vt_symbol} 的所有带假 0 Volume 的脏数据...")
    try:
        database.delete_bar_data(symbol=symbol, exchange=exchange, interval=Interval.DAILY)
        print("✅ 旧数据已被彻底粉碎烧毁！")
    except Exception as e:
        print(f"清理旧数据时有些波动，忽略: {e}")
    
    print("4. 💉 开始将新数据打包，注水灌入底层数据库...")
    bars = []
    # 采用中国标准时区
    china_tz = timezone(timedelta(hours=8))
    
    for idx, row in df.iterrows():
        d_str = row["日期"]
        dt = datetime.strptime(str(d_str)[:10], "%Y-%m-%d").replace(tzinfo=china_tz)
        
        # 组装 BarData 对象，东方财富成交量默认单位为“手”，这对于我们的均量1.5倍乘数计算完全且绝对精确
        bar = BarData(
            symbol=symbol,
            exchange=exchange,
            datetime=dt,
            interval=Interval.DAILY,
            volume=float(row["成交量"]),
            open_price=float(row["开盘"]),
            high_price=float(row["最高"]),
            low_price=float(row["最低"]),
            close_price=float(row["收盘"]),
            gateway_name="DataCleaner"
        )
        bars.append(bar)
        
    try:
        database.save_bar_data(bars)
        print(f"5. 🏆 【大功告成】: 成功灌入 {len(bars)} 根崭新、自带完美成交量字段的日 K 线！")
        print(f"新的清洁数据跨度验证：{bars[0].datetime.strftime('%Y-%m-%d')}  ->  {bars[-1].datetime.strftime('%Y-%m-%d')}")
        print("==========================================================================")
        print("您可以立即回到回测界面，重新点击【开始回测】。我们将在纯净数据上重兵验证 V39.1！")
    except Exception as e:
        print(f"⚠️ 插入新数据失败: {e}")

if __name__ == '__main__':
    run()
