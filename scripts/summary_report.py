#!/usr/bin/env python3
"""
生成坐標比較分析的簡短總結報告
"""

import pandas as pd

def main():
    df = pd.read_csv('outputs/crs_comparison_20260303_164049.csv')
    
    print('='*70)
    print('坐標系統比較分析總結報告')
    print('='*70)
    print(f'\n總測站數: {len(df)}')
    print(f'坐標系統: {df["crs_0_name"].iloc[0]} vs {df["crs_1_name"].iloc[0]}')
    
    print(f'\n距離差異描述統計 (公尺):')
    print('-'*70)
    stats = df['distance_diff_m'].describe()
    print(f'  平均值: {stats["mean"]:.2f}')
    print(f'  標準差: {stats["std"]:.2f}')
    print(f'  最小值: {stats["min"]:.2f}')
    print(f'  25%分位數: {stats["25%"]:.2f}')
    print(f'  中位數: {stats["50%"]:.2f}')
    print(f'  75%分位數: {stats["75%"]:.2f}')
    print(f'  最大值: {stats["max"]:.2f}')
    
    print(f'\n前10個差異最大的測站:')
    print('-'*70)
    top10 = df.nlargest(10, 'distance_diff_m')[['station_name', 'location', 'distance_diff_m']]
    for idx, row in top10.iterrows():
        print(f'  {row["station_name"]:10s} ({row["location"]:15s}): {row["distance_diff_m"]:7.2f} 公尺')
    
    print(f'\n前10個差異最小的測站:')
    print('-'*70)
    bottom10 = df.nsmallest(10, 'distance_diff_m')[['station_name', 'location', 'distance_diff_m']]
    for idx, row in bottom10.iterrows():
        print(f'  {row["station_name"]:10s} ({row["location"]:15s}): {row["distance_diff_m"]:7.2f} 公尺')
    
    print('\n' + '='*70)
    print('結論: TWD67 與 WGS84 坐標系統在台灣地區的差異約為 670-963 公尺')
    print('平均差異約為 850 公尺，這是由於兩個大地基準面使用不同的橢球體參數')
    print('='*70)

if __name__ == "__main__":
    main()
