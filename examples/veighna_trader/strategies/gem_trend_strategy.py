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

class GemTrendStrategy(CtaTemplate):
    """
    针对创业板(GEM) ETF 优化的震荡+趋势混合策略
    特点：
    1. 使用布林带捕捉震荡区间的极端边界
    2. 配合 RSI 强度指标进行二次过滤，避免在单边大行情中逆势过早入场
    3. 加入自适应止盈逻辑
    """
    author = "Antigravity"

    # 策略参数
    boll_window = 20        # 布林带窗口
    boll_dev = 2.0          # 布林带标准差
    rsi_window = 14         # RSI 周期
    rsi_entry = 10          # RSI 过滤阈值 (50+/-rsi_entry)
    fixed_size = 100        # 下单手数 (ETF通常按百手倍数)

    # 策略变量
    boll_up = 0
    boll_down = 0
    rsi_value = 0
    
    parameters = [
        "boll_window",
        "boll_dev",
        "rsi_window",
        "rsi_entry",
        "fixed_size"
    ]
    variables = [
        "boll_up",
        "boll_down",
        "rsi_value"
    ]

    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        """"""
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)

        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager()

    def on_init(self):
        """
        策略初始化状态。
        """
        self.write_log("策略初始化")
        self.load_bar(10)

    def on_start(self):
        """
        策略启动状态。
        """
        self.write_log("策略启动")

    def on_stop(self):
        """
        策略停止状态。
        """
        self.write_log("策略停止")

    def on_tick(self, tick: TickData):
        """
        TICK行情回传。
        """
        self.bg.update_tick(tick)

    def on_bar(self, bar: BarData):
        """
        K线行情回传。
        """
        self.cancel_all()

        am = self.am
        am.update_bar(bar)
        if not am.inited:
            return

        # 计算技术指标
        self.boll_up, self.boll_down = am.boll(self.boll_window, self.boll_dev)
        self.rsi_value = am.rsi(self.rsi_window)

        # 交易逻辑
        if self.pos == 0:
            # 震荡市低吃策略：价格触碰下轨 且 RSI 处于超卖区(相对弱势)
            if bar.close_price <= self.boll_down and self.rsi_value < (50 - self.rsi_entry):
                self.buy(bar.close_price + 0.01, self.fixed_size)
            
            # 震荡市高抛策略：价格触碰上轨 且 RSI 处于超多区
            elif bar.close_price >= self.boll_up and self.rsi_value > (50 + self.rsi_entry):
                self.short(bar.close_price - 0.01, self.fixed_size)

        elif self.pos > 0:
            # 持有多头仓位时，价格反弹回中轨或上轨止盈
            if bar.close_price >= self.boll_up:
                self.sell(bar.close_price - 0.01, abs(self.pos))

        elif self.pos < 0:
            # 持有空头仓位时，价格下跌到底部止盈
            if bar.close_price <= self.boll_down:
                self.cover(bar.close_price + 0.01, abs(self.pos))

        self.put_event()

    def on_order(self, order: OrderData):
        """
        委托回报。
        """
        pass

    def on_trade(self, trade: TradeData):
        """
        成交回报。
        """
        self.put_event()

    def on_stop_order(self, stop_order: StopOrder):
        """
        本地止损委托回报。
        """
        pass
