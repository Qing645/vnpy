"""
vnpy_akbao — AkShare 优先、BaoStock 托底的组合数据源

优先使用 AkShare 拉取A股行情数据；
若 AkShare 调用异常或返回空数据，自动回退至 BaoStock。
"""

from datetime import datetime
from typing import Callable, List, Optional

import baostock as bs
import akshare as ak
import efinance as ef
import pandas as pd
import time

from vnpy.trader.constant import Exchange, Interval
from vnpy.trader.datafeed import BaseDatafeed
from vnpy.trader.object import BarData, HistoryRequest
from vnpy.trader.utility import round_to


# ──────────────────────────────────────────────
# 周期映射
# ──────────────────────────────────────────────

# AkShare 的 period 参数
INTERVAL_AK = {
    Interval.DAILY: "daily",
    Interval.WEEKLY: "weekly",
    Interval.MINUTE: "5",   # AkShare 最小分钟粒度为 1min，此处用5min对齐
    Interval.HOUR: "60",
}

# BaoStock 的 frequency 参数
INTERVAL_BS = {
    Interval.DAILY: "d",
    Interval.WEEKLY: "w",
    Interval.MINUTE: "5",
    Interval.HOUR: "60",
}

# efinance 的 period 映射
INTERVAL_EF = {
    Interval.DAILY: 101,    # 日线
    Interval.WEEKLY: 102,   # 周线
    Interval.MINUTE: 5,     # 5分钟
    Interval.HOUR: 60,      # 60分钟
}

# 支持A股的交易所
STOCK_EXCHANGES = {Exchange.SSE, Exchange.SZSE}


# ──────────────────────────────────────────────
# AkShare 封装
# ──────────────────────────────────────────────

def _query_akshare(req: HistoryRequest, output: Callable) -> Optional[List[BarData]]:
    """
    通过 AkShare 查询历史K线，返回 BarData 列表；
    失败时返回 None，让调用方决定是否回退。
    """
    symbol = req.symbol
    exchange = req.exchange
    interval = req.interval

    if exchange not in STOCK_EXCHANGES:
        output(f"[AkShare] 暂不支持交易所 {exchange.value}，跳过")
        return None

    period = INTERVAL_AK.get(interval)
    if not period:
        output(f"[AkShare] 暂不支持周期 {interval.value}，跳过")
        return None

    start_str = req.start.strftime("%Y%m%d")
    end_str = req.end.strftime("%Y%m%d")

    df: Optional[pd.DataFrame] = None
    max_retries = 3
    for i in range(max_retries):
        try:
            # 日线/周线使用 stock_zh_a_hist（后复权）
            if interval in (Interval.DAILY, Interval.WEEKLY):
                df = ak.stock_zh_a_hist(
                    symbol=symbol,
                    period=period,
                    start_date=start_str,
                    end_date=end_str,
                    adjust="qfq",
                )
            else:
                # 分钟/小时线
                df = ak.stock_zh_a_hist_min_em(
                    symbol=symbol,
                    start_date=req.start.strftime("%Y-%m-%d %H:%M:%S"),
                    end_date=req.end.strftime("%Y-%m-%d %H:%M:%S"),
                    period=period,
                    adjust="qfq",
                )
            
            # 如果成功获取到非空数据，直接跳出循环
            if df is not None and not df.empty:
                break
                
        except Exception as e:
            if i < max_retries - 1:
                # 对于连接类异常，静默等待后重试
                time.sleep(1)
                continue
            else:
                # 最后一次尝试失败，输出错误并返回 None 触发回退
                output(f"[AkShare] 请求最终异常: {e}")
                return None


    if df is None or df.empty:
        output(f"[AkShare] 返回数据为空")
        return None

    bars: List[BarData] = []
    try:
        if interval in (Interval.DAILY, Interval.WEEKLY):
            # 列名：日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, ...
            for _, row in df.iterrows():
                dt = datetime.strptime(str(row["日期"]), "%Y-%m-%d")
                bar = BarData(
                    symbol=symbol,
                    exchange=exchange,
                    interval=interval,
                    datetime=dt,
                    open_price=round_to(float(row["开盘"]), 0.000001),
                    high_price=round_to(float(row["最高"]), 0.000001),
                    low_price=round_to(float(row["最低"]), 0.000001),
                    close_price=round_to(float(row["收盘"]), 0.000001),
                    volume=float(row["成交量"]),
                    turnover=float(row["成交额"]),
                    open_interest=0,
                    gateway_name="AK",
                )
                bars.append(bar)
        else:
            # 分钟线列名：时间, 开盘, 收盘, 最高, 最低, 成交量, 成交额, ...
            for _, row in df.iterrows():
                dt = datetime.strptime(str(row["时间"]), "%Y-%m-%d %H:%M:%S")
                bar = BarData(
                    symbol=symbol,
                    exchange=exchange,
                    interval=interval,
                    datetime=dt,
                    open_price=round_to(float(row["开盘"]), 0.000001),
                    high_price=round_to(float(row["最高"]), 0.000001),
                    low_price=round_to(float(row["最低"]), 0.000001),
                    close_price=round_to(float(row["收盘"]), 0.000001),
                    volume=float(row["成交量"]),
                    turnover=float(row["成交额"]),
                    open_interest=0,
                    gateway_name="AK",
                )
                bars.append(bar)
    except Exception as e:
        output(f"[AkShare] 数据解析异常: {e}")
        return None

# ──────────────────────────────────────────────
# efinance 封装 (擅长实时/近期)
# ──────────────────────────────────────────────

def _query_efinance(req: HistoryRequest, output: Callable) -> Optional[List[BarData]]:
    """
    通过 efinance 查询K线数据 (主要用于实时补全或近期查询)
    """
    symbol = req.symbol
    exchange = req.exchange
    interval = req.interval

    ef_period = INTERVAL_EF.get(interval)
    if not ef_period:
        output(f"[efinance] 暂不支持周期 {interval.value}，跳过")
        return None

    # efinance 特性：获取最近 N 天的数据比较稳健
    try:
        df = ef.stock.get_quote_history(
            stock_codes=symbol,
            beg=req.start.strftime("%Y%m%d"),
            end=req.end.strftime("%Y%m%d"),
            klt=ef_period,
            fqt=1  # 前复权
        )
    except Exception as e:
        output(f"[efinance] 请求异常: {e}")
        return None

    if df is None or df.empty:
        output("[efinance] 返回数据为空")
        return None

    bars: List[BarData] = []
    try:
        # efinance 返回列名：股票名称, 股票代码, 日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率
        # 注意：不同周期的列名可能略有差异，通常日线有“日期”
        time_col = "日期"
        for _, row in df.iterrows():
            dt_str = str(row[time_col])
            if "-" in dt_str:
                if len(dt_str) > 10:
                    dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
                else:
                    dt = datetime.strptime(dt_str, "%Y-%m-%d")
            else:
                dt = datetime.strptime(dt_str, "%Y%m%d")

            bar = BarData(
                symbol=symbol,
                exchange=exchange,
                interval=interval,
                datetime=dt,
                open_price=round_to(float(row["开盘"]), 0.000001),
                high_price=round_to(float(row["最高"]), 0.000001),
                low_price=round_to(float(row["最低"]), 0.000001),
                close_price=round_to(float(row["收盘"]), 0.000001),
                volume=float(row["成交量"]),
                turnover=float(row["成交额"]),
                open_interest=0,
                gateway_name="EF",
            )
            bars.append(bar)
    except Exception as e:
        output(f"[efinance] 数据解析异常: {e}")
        return None

    output(f"[efinance] 成功获取 {len(bars)} 根K线")
    return bars


# ──────────────────────────────────────────────
# BaoStock 封装
# ──────────────────────────────────────────────

def _query_baostock(req: HistoryRequest, output: Callable) -> Optional[List[BarData]]:
    """
    通过 BaoStock 查询历史K线，返回 BarData 列表；
    失败时返回 None。
    """
    symbol = req.symbol
    exchange = req.exchange
    interval = req.interval

    if exchange not in STOCK_EXCHANGES:
        output(f"[BaoStock] 暂不支持交易所 {exchange.value}，跳过")
        return None

    bs_interval = INTERVAL_BS.get(interval)
    if not bs_interval:
        output(f"[BaoStock] 暂不支持周期 {interval.value}，跳过")
        return None

    bs_symbol = f"sz.{symbol}" if exchange == Exchange.SZSE else f"sh.{symbol}"
    start = req.start.strftime("%Y-%m-%d")
    end = req.end.strftime("%Y-%m-%d")

    if interval in (Interval.MINUTE, Interval.HOUR):
        fields = "time,code,open,high,low,close,volume,amount"
    else:
        fields = "date,code,open,high,low,close,volume,amount"

    try:
        rs = bs.query_history_k_data_plus(
            bs_symbol,
            fields,
            start_date=start,
            end_date=end,
            frequency=bs_interval,
            adjustflag="3",
        )
    except Exception as e:
        output(f"[BaoStock] 请求异常: {e}")
        return None

    bars: List[BarData] = []
    while (rs.error_code == "0") and rs.next():
        item = rs.get_row_data()
        str_format = "%Y-%m-%d"
        if interval in (Interval.MINUTE, Interval.HOUR):
            str_format = "%Y%m%d%H%M%S%f"
        try:
            dt = datetime.strptime(item[0], str_format)
            bar = BarData(
                symbol=symbol,
                exchange=exchange,
                interval=interval,
                datetime=dt,
                open_price=round_to(float(item[2]), 0.000001),
                high_price=round_to(float(item[3]), 0.000001),
                low_price=round_to(float(item[4]), 0.000001),
                close_price=round_to(float(item[5]), 0.000001),
                volume=float(item[6]),
                turnover=float(item[7]),
                open_interest=0,
                gateway_name="BS",
            )
            bars.append(bar)
        except Exception:
            continue

    if not bars:
        output("[BaoStock] 返回数据为空")
        return None

    output(f"[BaoStock] 成功获取 {len(bars)} 根K线")
    return bars


# ──────────────────────────────────────────────
# 组合数据源：AkShare 优先，BaoStock 托底
# ──────────────────────────────────────────────

import atexit

class AkBaoDatafeed(BaseDatafeed):
    """AkShare 优先、BaoStock 托底的组合数据源"""

    def __init__(self):
        self._bs_inited = False

    def init(self, output: Callable = print) -> bool:
        """初始化 BaoStock 连接（AkShare 无需登录）"""
        if not self._bs_inited:
            bs.login()
            self._bs_inited = True
            # 用 atexit 注册退出时 logout，避免 __del__ 在解释器关闭时的模块卸载问题
            atexit.register(bs.logout)
            output("[AkBao] BaoStock 连接已建立")
        return True

    def query_bar_history(
        self, req: HistoryRequest, output: Callable = print
    ) -> List[BarData]:
        """
        查询历史K线。
        逻辑策略：
        1. 优先使用 BaoStock 查询历史基础 (精准、稳定)。
        2. 如果 BaoStock 失败，或者需要最近实时行情，使用 efinance 补全。
        3. 如果均失败，尝试 AkShare 作为最后一道防线。
        """
        if not self._bs_inited:
            self.init(output)

        # ① 优先 BaoStock (历史深度极佳)
        bars = _query_baostock(req, output)
        if bars:
            # 如果请求包含今天，BaoStock 可能没数据，这时需要 efinance 补全当日
            today_str = datetime.now().strftime("%Y-%m-%d")
            if req.end.strftime("%Y-%m-%d") >= today_str:
                 output("[AkBao] 检测到包含今日查询，尝试用 efinance 补全最新 Bar ...")
                 recent_bars = _query_efinance(req, output)
                 if recent_bars:
                     # 合并去重逻辑 (按时间戳)
                     existing_dts = {b.datetime for b in bars}
                     for rb in recent_bars:
                         if rb.datetime not in existing_dts:
                             bars.append(rb)
                     bars.sort(key=lambda x: x.datetime)

            return bars

        # ② 回退 efinance (擅长获取当日/近期行情)
        output("[AkBao] BaoStock 查询失败或区间过近，尝试使用 efinance ...")
        bars = _query_efinance(req, output)
        if bars:
            return bars

        # ③ 最后的防线 AkShare
        output("[AkBao] 尝试使用 AkShare 最终兜底 ...")
        bars = _query_akshare(req, output)
        if bars:
            return bars

        output("[AkBao] 所有数据源均未能获取数据，返回空列表")
        return []

    def query_tick_history(
        self, req: HistoryRequest, output: Callable = print
    ) -> List:
        """Tick 数据暂不支持，返回空列表"""
        output("[AkBao] 暂不支持 Tick 数据查询")
        return []
