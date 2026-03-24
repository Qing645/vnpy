from typing import Any
import numpy as np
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

class 创业板终极增强版(CtaTemplate):
    """
    专家级创业板 ETF - 遗传算法神级固化版 (上帝配置 V47.0)
    
    【人脑的终点，机器进化的起点】
    这组参数（donchian=70, sma=60, vol=30, atr=3.5, rsi=80）是由人类直觉与遗传算法碰撞出的最高杰作！
    
    1. 【70 天海龟法则】：为什么 70 天比人脑直觉的 60 天好？因为 70 天过滤掉了太多 A股 长达两个月的牛皮箱体，只抓最致命的主升浪。
    2. 【30 天短均量聚变】：用过去短短一个月的成交量做对比基数，极大地缩短了响应时间。如果资金异动，它比 60天 反应得更加残暴。
    3. 【3.5 倍的极宽 ATR】：这是极其反人性的！原来我们只舍得回撤 8% 或者 3倍 ATR。但遗传算法告诉我们：A股创业板的洗盘太血腥，容忍 3.5倍真实振幅，才能保住筹码，坐穿整条大牛背！
    
    这一版的面世，宣告着我们对于 159977.SZSE 这个标的底层量价逻辑的长征，已彻底全线告捷！
    """
    author = "Antigravity_Quant_Expert"
    
    # 基础固定参数
    fixed_size = 40000
    
    # ==================================
    # 【遗传算法进化出来的“神之数值”】
    # ==================================
    donchian_window = 70      # 海龟通道突破天数 (遗传算法最优解: 70天)
    sma_window = 60           # 趋势过滤均线天数 (遗传算法最优解: 60天)
    vol_macro_window = 30     # 宏观死水均量天数 (遗传算法最优解: 短期30天比长期敏感)
    atr_multiplier = 3.5      # ATR 宽容度倍数 (遗传算法最优解: 高达3.5倍，无惧洗盘)
    rsi_threshold = 80.0      # RSI 极热逃顶极限 (稳定80)
    
    strategy_version = 47.0
    
    entry_price = 0.0
    highest_price = 0.0
    
    # 彻底暴露接管网线
    parameters = [
        "fixed_size",
        "donchian_window", 
        "sma_window", 
        "vol_macro_window", 
        "atr_multiplier", 
        "rsi_threshold",
        "strategy_version"
    ]
    variables = ["entry_price", "highest_price"]

    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager(size=max(120, self.sma_window + 10, self.donchian_window + 10))

    def on_init(self):
        self.write_log(f"V{self.strategy_version} 【遗传算法终极进化版】载入完毕！所有参数均由计算机跨过几万次尸林血海穷举而来。向绝对理性致敬！")
        self.load_bar(120)

    def on_start(self):
        self.write_log(f"V47.0 进化天选之子开火。(信标: 突破70 / 量能底座30 / ATR追踪3.5)")

    def on_stop(self):
        self.write_log("全核潜舰进入量子休眠。")

    def on_tick(self, tick: TickData):
        self.bg.update_tick(tick)

    def on_bar(self, bar: BarData):
        self.cancel_all()
        am = self.am
        am.update_bar(bar)
        if not am.inited: return
        
        sma20 = am.sma(20, array=True)
        sma_filter = am.sma(self.sma_window, array=True)
        macd, sig, hist = am.macd(12, 26, 9, array=True)
        
        atr20 = am.atr(20, array=True)[-1]
        rsi14 = am.rsi(14, array=True)[-1]
        
        if self.pos == 0:
            trend_active = bar.close_price > sma_filter[-1]
            macd_bullish = hist[-1] > 0
            
            # 【双擎 A：宏观量能聚变雷达】
            vol_sma5 = am.volume[-5:].mean()
            vol_sma_macro = am.volume[-int(self.vol_macro_window):].mean()
            macro_vol_expansion = vol_sma5 > (vol_sma_macro * 1.25)
            
            # 【双擎 B：海龟纯价新高极权】
            start_idx = -int(self.donchian_window + 1)
            highest_n_days = am.high[start_idx:-1].max()
            is_new_high = bar.close_price > highest_n_days
            
            if trend_active and macd_bullish:
                if macro_vol_expansion or is_new_high:
                    self.buy(bar.close_price + 0.005, self.fixed_size)
                    self.entry_price = bar.close_price
                    self.highest_price = bar.close_price
                    
                    if macro_vol_expansion:
                        self.write_log(f"【爆量确认】短均量碾压由机器优化的 {self.vol_macro_window}天 基座，启动杀跌深潜截获 {self.fixed_size} 手！")
                    else:
                        self.write_log(f"【纯价突破】势如破竹刺头机器优化的 {self.donchian_window}天 远古新高封印 (¥{highest_n_days:.3f})！豁免量能，强起爆冲！")
                
        elif self.pos > 0:
            if self.entry_price <= 0:
                return
                
            if self.highest_price <= 0:
                self.highest_price = bar.close_price
            self.highest_price = max(self.highest_price, bar.close_price)
            
            sell_all = False
            
            # 【A字杀极炎逃顶器】
            if rsi14 > self.rsi_threshold and bar.close_price < am.close[-2]:
                sell_all = True
                self.write_log(f"🔥【高热游资崩溃】RSI 爆燃超越 {self.rsi_threshold} 绝对临界并收阴！确认抛物线炸裂点，全部断尾！")
            
            # 【自适应上帝视角追踪止盈】
            chandelier_stop = self.highest_price - (atr20 * self.atr_multiplier)
            if bar.close_price < chandelier_stop:
                sell_all = True
                self.write_log(f"💰【神经元落闸】战神 {self.atr_multiplier} 倍 ATR 上帝视角防线被击穿！确认牛市终章，一锅端尽利润池！")

            # 【底座基石脱落】
            if bar.close_price < sma20[-1]:
                sell_all = True
                self.write_log(f"💸【右侧地层下陷】底座中枢 20日线破损，不再纠缠横盘泥沼，全部下车。")
                
            # 【出厂熔断极限阀】
            initial_stop = self.entry_price - (atr20 * 2.5)
            if bar.close_price < initial_stop:
                 sell_all = True
                 self.write_log(f"🩸【抗系统崩溃底限】首开不利跌至 2.5ATR 护体极界，断腕抛弃！")

            if sell_all:
                self.sell(bar.close_price - 0.005, abs(int(self.pos)))

        self.put_event()

    def on_trade(self, trade: TradeData):
        if trade.offset == Offset.OPEN:
            self.entry_price = trade.price
            self.highest_price = trade.price
        self.put_event()
