import pandas as pd
import numpy as np
import joblib
from sklearn.ensemble import RandomForestClassifier

def train_brain():
    csv_path = "/Users/dezhishanyuan/Desktop/vnpy/gem_10y_data.csv"
    print(f"正在从本地缓存载入数据: {csv_path}")
    
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        print(f"读取 CSV 失败: {e}")
        return

    # 【核心截断：防止全集数据污染 (In-Sample Bias)】
    # 我们强行切断 2022 年 (含) 以后的所有历史，让 AI 模型无法偷看并“记住”未来的走势
    df['date'] = pd.to_datetime(df['date'])
    df = df[df['date'] <= '2021-12-31'].copy()
    
    if df.empty:
        print("错误: CSV 数据截断后为空！")
        return
        
    print(f"为防止数据窥视，训练集已严格截断至 2021-12-31，可用样本数: {len(df)}")
    
    # 2. 特征工程 (保持与策略推理端一致)
    df['returns'] = df['close'].pct_change()
    df['sma20'] = df['close'].rolling(20).mean()
    df['dist_sma20'] = (df['close'] - df['sma20']) / (df['sma20'] + 1e-9)
    
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs_val = gain / (loss + 1e-9)
    df['rsi'] = 100 - (100 / (1 + rs_val))
    
    df['vol_ratio'] = df['volume'] / (df['volume'].rolling(20).mean() + 1e-9)
    df['lag1'] = df['returns'].shift(1)
    df['lag2'] = df['returns'].shift(2)
    
    # 标签：未来 5 个交易日内最高价突破 3% (涵盖网格与倾向收益)
    df['future_high'] = df['high'].shift(-5).rolling(window=5, min_periods=1).max()
    df['target'] = (df['future_high'] > df['close'] * 1.03).astype(int)
    
    # 清洗 NaN
    df.dropna(subset=['dist_sma20', 'rsi', 'vol_ratio', 'lag1', 'lag2', 'returns', 'target'], inplace=True)
    print(f"清洗后有效样本数: {len(df)}")
    
    if len(df) < 500:
        print("警告: 样本量较少，模型可能存在过拟合风险")
        
    features = ['dist_sma20', 'rsi', 'vol_ratio', 'lag1', 'lag2', 'returns']
    X = df[features]
    y = df['target']
    
    # 5. 模型训练 (随机森林)
    print("正在训练 AI 正式大脑 (基于 1571 条历史数据)...")
    model = RandomForestClassifier(n_estimators=100, max_depth=5, random_state=42)
    model.fit(X, y)
    
    # 6. 保存大脑
    model_path = "/Users/dezhishanyuan/Desktop/vnpy/strategies/gem_brain.joblib"
    joblib.dump(model, model_path)
    print(f"【训练圆满成功】AI 大脑已导出: {model_path}")
    print(f"特征权重 Top3: {dict(sorted(zip(features, model.feature_importances_), key=lambda x: x[1], reverse=True)[:3])}")

if __name__ == "__main__":
    train_brain()
