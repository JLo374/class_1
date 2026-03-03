#!/usr/bin/env python3
"""
比較氣象站 API 中兩組不同坐標系統的資料
將兩組坐標都當作 WGS84 EPSG:4326 繪製在同一張圖上
並計算每個測站在兩組坐標下的距離差異
"""

import os
import requests
import json
import pandas as pd
import folium
from datetime import datetime
from dotenv import load_dotenv
from math import radians, cos, sin, asin, sqrt

# 載入環境變數
load_dotenv()

class CoordinateComparer:
    def __init__(self):
        self.api_key = os.getenv('CWA_API_KEY')
        self.base_url = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
        self.dataset_id = "O-A0003-001"
        
        if not self.api_key:
            raise ValueError("CWA_API_KEY not found in environment variables")
    
    def haversine_distance(self, lat1, lon1, lat2, lon2):
        """
        使用 Haversine 公式計算兩點間的距離（單位：公尺）
        假設兩組坐標都是 WGS84 EPSG:4326
        """
        # 將度數轉換為弧度
        lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
        
        # Haversine 公式
        dlon = lon2 - lon1
        dlat = lat2 - lat1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        
        # 地球平均半徑（公尺）
        r = 6371000
        
        return c * r
    
    def fetch_weather_data(self):
        """獲取氣象站資料"""
        url = f"{self.base_url}/{self.dataset_id}"
        params = {
            'Authorization': self.api_key,
            'format': 'JSON'
        }
        
        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"API 請求失敗: {e}")
            return None
    
    def parse_coordinate_data(self, data):
        """
        解析兩組坐標資料
        Coordinates[0]: 第一組坐標系統
        Coordinates[1]: 第二組坐標系統
        """
        if not data or 'records' not in data:
            return None
        
        stations = []
        records = data['records']['Station']
        
        for record in records:
            try:
                coordinates = record['GeoInfo']['Coordinates']
                
                # 檢查是否有兩組坐標
                if len(coordinates) < 2:
                    print(f"測站 {record['StationId']} 只有一組坐標，跳過")
                    continue
                
                # 第一組坐標
                coord_0 = coordinates[0]
                lat_0 = float(coord_0.get('StationLatitude', 0))
                lon_0 = float(coord_0.get('StationLongitude', 0))
                crs_0 = coord_0.get('CoordinateName', 'Unknown')
                
                # 第二組坐標
                coord_1 = coordinates[1]
                lat_1 = float(coord_1.get('StationLatitude', 0))
                lon_1 = float(coord_1.get('StationLongitude', 0))
                crs_1 = coord_1.get('CoordinateName', 'Unknown')
                
                # 計算兩組坐標間的距離
                distance = self.haversine_distance(lat_0, lon_0, lat_1, lon_1)
                
                station_info = {
                    'station_id': record['StationId'],
                    'station_name': record['StationName'],
                    'location': record['GeoInfo']['CountyName'] + record['GeoInfo']['TownName'],
                    
                    # 第一組坐標
                    'crs_0_name': crs_0,
                    'lat_0': lat_0,
                    'lon_0': lon_0,
                    
                    # 第二組坐標
                    'crs_1_name': crs_1,
                    'lat_1': lat_1,
                    'lon_1': lon_1,
                    
                    # 距離差異
                    'distance_diff_m': distance,
                    
                    # 氣溫資料（用於參考）
                    'temperature': float(record['WeatherElement']['AirTemperature']) if record['WeatherElement']['AirTemperature'] else None
                }
                
                stations.append(station_info)
                
            except (KeyError, ValueError, TypeError) as e:
                print(f"解析站點資料時發生錯誤 {record.get('StationId', 'Unknown')}: {e}")
                continue
        
        return stations
    
    def save_to_csv(self, stations_data, filename=None):
        """儲存比較結果為 CSV"""
        if not stations_data:
            print("沒有資料可儲存")
            return None
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"outputs/crs_comparison_{timestamp}.csv"
        
        # 確保 outputs 目錄存在
        os.makedirs("outputs", exist_ok=True)
        
        df = pd.DataFrame(stations_data)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"資料已儲存至: {filename}")
        return filename
    
    def create_comparison_map(self, stations_data, output_file=None):
        """
        建立比較地圖
        - 兩組坐標用不同顏色標示
        - 用線段連接同一測站的兩組坐標
        - 顯示距離差異
        """
        if not stations_data:
            print("沒有資料可繪製")
            return None
        
        # 計算地圖中心點（使用第二組坐標的平均值）
        center_lat = sum(s['lat_1'] for s in stations_data) / len(stations_data)
        center_lon = sum(s['lon_1'] for s in stations_data) / len(stations_data)
        
        # 建立地圖
        m = folium.Map(
            location=[center_lat, center_lon],
            zoom_start=7,
            tiles='OpenStreetMap'
        )
        
        # 統計資料
        total_distance = 0
        max_distance = 0
        max_distance_station = None
        
        # 為每個測站繪製兩組坐標和連線
        for station in stations_data:
            station_name = station['station_name']
            location = station['location']
            distance = station['distance_diff_m']
            
            total_distance += distance
            if distance > max_distance:
                max_distance = distance
                max_distance_station = station_name
            
            # 第一組坐標 - 紅色標記
            folium.CircleMarker(
                location=[station['lat_0'], station['lon_0']],
                radius=6,
                popup=folium.Popup(
                    f"""
                    <div style="font-family: Arial; width: 250px;">
                        <h4>{station_name}</h4>
                        <p><strong>地點:</strong> {location}</p>
                        <p><strong>坐標系統:</strong> {station['crs_0_name']}</p>
                        <p><strong>緯度:</strong> {station['lat_0']:.6f}</p>
                        <p><strong>經度:</strong> {station['lon_0']:.6f}</p>
                        <p><strong>與第二組坐標距離:</strong> {distance:.2f} 公尺</p>
                    </div>
                    """,
                    max_width=300
                ),
                tooltip=f"{station_name} - {station['crs_0_name']}",
                color='darkred',
                fill=True,
                fillColor='red',
                fillOpacity=0.7,
                weight=2
            ).add_to(m)
            
            # 第二組坐標 - 藍色標記
            folium.CircleMarker(
                location=[station['lat_1'], station['lon_1']],
                radius=6,
                popup=folium.Popup(
                    f"""
                    <div style="font-family: Arial; width: 250px;">
                        <h4>{station_name}</h4>
                        <p><strong>地點:</strong> {location}</p>
                        <p><strong>坐標系統:</strong> {station['crs_1_name']}</p>
                        <p><strong>緯度:</strong> {station['lat_1']:.6f}</p>
                        <p><strong>經度:</strong> {station['lon_1']:.6f}</p>
                        <p><strong>與第一組坐標距離:</strong> {distance:.2f} 公尺</p>
                    </div>
                    """,
                    max_width=300
                ),
                tooltip=f"{station_name} - {station['crs_1_name']}",
                color='darkblue',
                fill=True,
                fillColor='blue',
                fillOpacity=0.7,
                weight=2
            ).add_to(m)
            
            # 連線（虛線表示差異）
            folium.PolyLine(
                locations=[
                    [station['lat_0'], station['lon_0']],
                    [station['lat_1'], station['lon_1']]
                ],
                color='purple',
                weight=2,
                opacity=0.5,
                dash_array='5, 5',
                tooltip=f"{station_name}: {distance:.2f}m"
            ).add_to(m)
        
        # 計算平均距離
        avg_distance = total_distance / len(stations_data)
        
        # 加入圖例和統計資訊
        legend_html = f"""
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 280px; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 15px">
        <h4 style="margin: 0 0 10px 0;">坐標系統比較</h4>
        <p style="margin: 5px 0;">
            <span style="color: red; font-size: 20px;">●</span> 
            第一組坐標 (通常為 TWD97)
        </p>
        <p style="margin: 5px 0;">
            <span style="color: blue; font-size: 20px;">●</span> 
            第二組坐標 (通常為 WGS84)
        </p>
        <p style="margin: 5px 0;">
            <span style="color: purple;">━━━</span> 
            坐標差異連線
        </p>
        <hr style="margin: 10px 0;">
        <h4 style="margin: 10px 0;">統計資訊</h4>
        <p style="margin: 5px 0;"><strong>測站數量:</strong> {len(stations_data)}</p>
        <p style="margin: 5px 0;"><strong>平均距離差:</strong> {avg_distance:.2f} 公尺</p>
        <p style="margin: 5px 0;"><strong>最大距離差:</strong> {max_distance:.2f} 公尺</p>
        <p style="margin: 5px 0;"><strong>最大差異測站:</strong> {max_distance_station}</p>
        </div>
        """
        
        m.get_root().html.add_child(folium.Element(legend_html))
        
        # 儲存地圖
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"outputs/crs_comparison_map_{timestamp}.html"
        
        # 確保 outputs 目錄存在
        os.makedirs("outputs", exist_ok=True)
        
        m.save(output_file)
        print(f"比較地圖已儲存至: {output_file}")
        
        return output_file
    
    def print_statistics(self, stations_data):
        """顯示統計資訊"""
        if not stations_data:
            return
        
        distances = [s['distance_diff_m'] for s in stations_data]
        
        print("\n" + "="*60)
        print("坐標系統比較統計")
        print("="*60)
        print(f"總測站數: {len(stations_data)}")
        print(f"\n距離差異統計 (公尺):")
        print(f"  最小值: {min(distances):.2f}")
        print(f"  最大值: {max(distances):.2f}")
        print(f"  平均值: {sum(distances)/len(distances):.2f}")
        print(f"  中位數: {sorted(distances)[len(distances)//2]:.2f}")
        
        # 找出差異最大的前5個測站
        sorted_stations = sorted(stations_data, key=lambda x: x['distance_diff_m'], reverse=True)
        print(f"\n差異最大的前 5 個測站:")
        for i, station in enumerate(sorted_stations[:5], 1):
            print(f"  {i}. {station['station_name']} ({station['location']}): {station['distance_diff_m']:.2f} 公尺")
        
        # 顯示坐標系統名稱
        if stations_data:
            print(f"\n坐標系統資訊:")
            print(f"  第一組坐標系統: {stations_data[0]['crs_0_name']}")
            print(f"  第二組坐標系統: {stations_data[0]['crs_1_name']}")
        
        print("="*60 + "\n")

def main():
    """主程式"""
    print("開始比較氣象站的兩組坐標系統...")
    
    try:
        # 初始化比較器
        comparer = CoordinateComparer()
        
        # 獲取資料
        print("正在從 CWA API 獲取資料...")
        raw_data = comparer.fetch_weather_data()
        
        if raw_data:
            print("成功獲取資料，正在解析...")
            
            # 解析兩組坐標資料
            stations_data = comparer.parse_coordinate_data(raw_data)
            
            if stations_data:
                print(f"成功解析 {len(stations_data)} 個測站的坐標資料")
                
                # 顯示統計資訊
                comparer.print_statistics(stations_data)
                
                # 儲存 CSV
                csv_file = comparer.save_to_csv(stations_data)
                
                # 建立比較地圖
                print("正在建立比較地圖...")
                map_file = comparer.create_comparison_map(stations_data)
                
                print(f"\n完成！")
                print(f"CSV 檔案: {csv_file}")
                print(f"地圖檔案: {map_file}")
                
            else:
                print("解析資料失敗")
        else:
            print("獲取資料失敗")
            
    except Exception as e:
        print(f"程式執行發生錯誤: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
