from typing import Any
import numpy as np
import os
import joblib
from vnpy.trader.constant import Exchange, Interval, Offset
from vnpy_ctastrategy import (
    CtaTemplate,
    StopOrder,
    TickData,
    BarData,
    TradeData,
    OrderData,
    BarGenerator,
    ArrayManager,
)
import warnings

class 创业板终极增强版(CtaTemplate):
    """
    专家级创业板 ETF - 夏普圣杯版 V20.0 (Institutional Sharpe Grail)
    
    【V20.0 破局不可能三角】：
    为了在爆棚收益和高夏普比率（机构级平滑度）之间取得极致平衡，本战列巡洋舰加装了三大模块：
    1. 【智能网格熔断】: 网格虽然能制造现金流，但在单边狂泄中接刀子会导致回撤过深。V20 为网格注入了 AI 和 120日均线的看防。只在“长臂向上”或“AI 胜率>0.35”时才允许兜底。
    2. 【动态金字塔建仓】: 放弃“满仓突击”，利用 AI 精算胜率：
       - 胜率 >= 0.40: 试探突击 (15000手)
       - 胜率 >= 0.45: 主力进驻 (30000手)
       - 胜率 >= 0.50: 死亡满舵 (40000手)
    3. 【ATR 级锁利防线】: 一旦利润达 5%，开启 2% 回落追踪止盈。彻底斩断“大赚变平亏”的方差尾巴，在数学公式上强行大幅拔高夏普！
    """
    author = "Antigravity_Quant_Expert"

    # 网格参数
    grid_step = 0.05
    grid_size = 5000
    max_layers = 12
    trend_window = 120

    # 策略变量
    strategy_version = 20.0
    last_grid_price = 0.0
    grid_count = 0
    ml_prob = 0.5             
    satellite_high = 0.0
    satellite_entry = 0.0
    
    parameters = [
        "strategy_version",
        "grid_step",
        "grid_size",
        "max_layers"
    ]
    variables = [
        "last_grid_price",
        "grid_count",
        "ml_prob",
        "satellite_high",
        "satellite_entry"
    ]

    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager(size=300)
        self.brain_path = "/Users/dezhishanyuan/Desktop/vnpy/strategies/gem_brain.joblib"
        self.model = None

    def on_init(self):
        self.write_log(f"V{self.strategy_version} 初始化：机构级金字塔与方差控制协议加载...")
        if os.path.exists(self.brain_path):
            try:
                self.model = joblib.load(self.brain_path)
                self.write_log("【圣杯核心激活】数据拟合完毕")
            except Exception as e:
                self.write_log(f"【AI 加载异常】: {e}")
        else:
            self.write_log("【模型缺失】回滚至经典独立网格")
        self.load_bar(300)

    def on_start(self):
        self.write_log("V20.0 启动：高收益与高夏普的极限融合运算开始！")

    def on_stop(self):
        self.write_log("策略停止")

    def on_tick(self, tick: TickData):
        self.bg.update_tick(tick)

    def calculate_score(self, am: ArrayManager, bar: BarData):
        if self.model:
            try:
                returns = am.close[-1] / (am.close[-2] + 1e-9) - 1
                sma20 = am.sma(20)
                dist_sma20 = (bar.close_price - sma20) / (sma20 + 1e-9)
                rsi = am.rsi(14, array=False)
                vol_ratio = bar.volume / (np.mean(am.volume[-20:]) + 1e-9)
                lag1 = am.close[-2] / (am.close[-3] + 1e-9) - 1
                lag2 = am.close[-3] / (am.close[-4] + 1e-9) - 1
                features = np.array([[dist_sma20, rsi, vol_ratio, lag1, lag2, returns]])
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    probs = self.model.predict_proba(features)
                return probs[0][1]
            except Exception as e:
                return 0.5
        else:
            return 0.5

    def on_bar(self, bar: BarData):
        self.cancel_all()
        am = self.am
        am.update_bar(bar)
        if not am.inited: return

        self.ml_prob = self.calculate_score(am, bar)
        
        # ---------------- 引擎 A: 护城河网格 (带智控熔断) ----------------
        if not self.last_grid_price:
            self.last_grid_price = bar.close_price
            
        trend_value = am.sma(self.trend_window)
        # 智能网格过滤器：趋势向好，或者 AI 看到绝地反击的希望，才允许网格做多。
        # 此举斩断长期熊市阴跌之下凭盲目的无尽接刀子，大幅消减熊市极值区回撤。
        allow_grid_buy = (bar.close_price > trend_value) or (self.ml_prob > 0.35)
            
        price_drop = self.last_grid_price - bar.close_price
        if price_drop >= self.grid_step and self.grid_count < self.max_layers:
            # 只有 AI 许可或趋势许可才开仓跌出来的筹码
            if allow_grid_buy:
                self.buy(bar.close_price + 0.005, self.grid_size)
                self.grid_count += 1
                self.last_grid_price = bar.close_price

        price_up = bar.close_price - self.last_grid_price
        if price_up >= self.grid_step and self.grid_count > 0:
            self.sell(bar.close_price - 0.005, self.grid_size)
            self.grid_count -= 1
            self.last_grid_price = bar.close_price

        # ---------------- 引擎 B: 机构级金字塔 AI 卫星炮 ----------------
        satellite_pos = self.pos - (self.grid_count * self.grid_size)
        
        # 1. 动态靶向仓位矩阵
        target_satellite_pos = 0
        if self.ml_prob >= 0.50:
            target_satellite_pos = 40000
        elif self.ml_prob >= 0.45:
            target_satellite_pos = 30000
        elif self.ml_prob >= 0.40:
            target_satellite_pos = 15000
            
        # 2. 建仓与加仓模块 (AI 精准投送)
        if target_satellite_pos > satellite_pos:
            diff = target_satellite_pos - int(satellite_pos)
            self.buy(bar.close_price + 0.005, diff)
            self.write_log(f"【AI 金字塔加注】系统胜率阶跃至 {self.ml_prob:.2f}，重型主炮兵力调配至 {target_satellite_pos} 手")
            
        # 3. 动态防御与移动止盈模块 (削平下行方差，暴力提振夏普比率)
        if satellite_pos > 0:
            # 兼容健壮性，首次开仓价追平收盘价防除零
            if self.satellite_entry <= 0:
                self.satellite_entry = bar.close_price
            if self.satellite_high <= 0:
                self.satellite_high = bar.close_price
                
            self.satellite_high = max(self.satellite_high, bar.close_price)
            
            profit_pct = (bar.close_price / self.satellite_entry) - 1
            drawdown = (self.satellite_high - bar.close_price) / self.satellite_high
            
            sell_signal = False
            sell_reason = ""
            
            # 【A 级防御】动量崩坍绝对逃顶
            if self.ml_prob < 0.30:
                sell_signal = True
                sell_reason = f"动能衰竭警报: {self.ml_prob:.2f}"
                
            # 【B 级防御】阶梯利润保护技术 (赚够 5% 后，回撤 2% 瞬间锁落袋)
            elif profit_pct >= 0.05 and drawdown >= 0.02:
                sell_signal = True
                sell_reason = f"移动防波堤触发锁定 (极限回撤控制术)"
                
            # 【C 级防御】系统硬底线
            elif profit_pct <= -0.05:
                sell_signal = True
                sell_reason = f"深水硬止损断尾求生"
                
            if sell_signal:
                self.sell(bar.close_price - 0.005, abs(int(satellite_pos)))
                self.write_log(f"【AI 收网落袋】{sell_reason}。释放全体突击筹码，重置建仓模型阵列。")
                self.satellite_high = 0.0
                self.satellite_entry = 0.0
                
        else:
            # 净空状态彻底清理内存与坐标
            self.satellite_high = 0.0
            self.satellite_entry = 0.0

        self.put_event()

    def on_trade(self, trade: TradeData):
        if trade.offset == Offset.OPEN:
            # 取决于 VN.py 撮合引擎，返回真实成交易滑点均价
            self.satellite_entry = trade.price
            self.satellite_high = trade.price
        self.put_event()
