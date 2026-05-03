import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple

REGIONS = {
    "华东区": {"base_rainfall": 120, "seasonal_factor": 1.3, "latitude": 31.23, "longitude": 121.47},
    "华北区": {"base_rainfall": 80, "seasonal_factor": 0.9, "latitude": 39.90, "longitude": 116.40},
    "华南区": {"base_rainfall": 180, "seasonal_factor": 1.5, "latitude": 23.13, "longitude": 113.26},
    "西南区": {"base_rainfall": 100, "seasonal_factor": 1.1, "latitude": 30.57, "longitude": 104.07},
    "西北区": {"base_rainfall": 40, "seasonal_factor": 0.6, "latitude": 34.34, "longitude": 108.94},
    "东北区": {"base_rainfall": 90, "seasonal_factor": 0.8, "latitude": 41.80, "longitude": 123.43},
}

RAIN_INTENSITY = {
    "小雨": {"min": 0, "max": 10, "color": "#90EE90"},
    "中雨": {"min": 10, "max": 25, "color": "#87CEEB"},
    "大雨": {"min": 25, "max": 50, "color": "#4169E1"},
    "暴雨": {"min": 50, "max": 100, "color": "#FF6347"},
    "大暴雨": {"min": 100, "max": 250, "color": "#FF4500"},
    "特大暴雨": {"min": 250, "max": 1000, "color": "#8B0000"},
}

EXTREME_THRESHOLDS = {
    "橙色预警": 50,
    "红色预警": 100,
}


class RainfallDataGenerator:
    def __init__(self, seed: int = 42):
        np.random.seed(seed)
        self.current_seed = seed

    def _get_seasonal_factor(self, month: int) -> float:
        seasonal_pattern = [0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 1.6, 1.2, 0.9, 0.7, 0.5]
        return seasonal_pattern[month - 1]

    def _generate_rainfall_value(self, base: float, seasonal_factor: float, 
                                   month: int, add_noise: bool = True) -> float:
        month_factor = self._get_seasonal_factor(month)
        base_value = base * seasonal_factor * month_factor
        
        if add_noise:
            noise = np.random.normal(0, base_value * 0.3)
            extreme_chance = np.random.random()
            
            if extreme_chance < 0.02:
                base_value *= np.random.uniform(3, 8)
            elif extreme_chance < 0.05:
                base_value *= np.random.uniform(2, 3)
            
            value = max(0, base_value + noise)
        else:
            value = base_value
            
        return round(value, 2)

    def _classify_rain_intensity(self, rainfall: float) -> str:
        for intensity, bounds in RAIN_INTENSITY.items():
            if bounds["min"] <= rainfall < bounds["max"]:
                return intensity
        return "特大暴雨"

    def generate_real_time_data(self, regions: Optional[List[str]] = None, 
                                  hours: int = 24) -> pd.DataFrame:
        if regions is None:
            regions = list(REGIONS.keys())
        
        end_time = datetime.now().replace(minute=0, second=0, microsecond=0)
        data = []
        
        for region in regions:
            region_config = REGIONS[region]
            for hour_offset in range(hours):
                timestamp = end_time - timedelta(hours=hour_offset)
                rainfall = self._generate_rainfall_value(
                    base=region_config["base_rainfall"] / 24,
                    seasonal_factor=region_config["seasonal_factor"],
                    month=timestamp.month
                )
                intensity = self._classify_rain_intensity(rainfall)
                
                data.append({
                    "timestamp": timestamp,
                    "region": region,
                    "rainfall_mm": rainfall,
                    "intensity": intensity,
                    "latitude": region_config["latitude"],
                    "longitude": region_config["longitude"],
                })
        
        df = pd.DataFrame(data)
        return df.sort_values(["region", "timestamp"]).reset_index(drop=True)

    def generate_historical_data(self, regions: Optional[List[str]] = None,
                                   start_date: str = "2023-01-01",
                                   end_date: str = "2025-12-31",
                                   freq: str = "D") -> pd.DataFrame:
        if regions is None:
            regions = list(REGIONS.keys())
        
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        
        date_range = pd.date_range(start=start, end=end, freq=freq)
        data = []
        
        for region in regions:
            region_config = REGIONS[region]
            for date in date_range:
                if freq == "D":
                    base = region_config["base_rainfall"] / 30
                elif freq == "H":
                    base = region_config["base_rainfall"] / (30 * 24)
                else:
                    base = region_config["base_rainfall"]
                
                rainfall = self._generate_rainfall_value(
                    base=base,
                    seasonal_factor=region_config["seasonal_factor"],
                    month=date.month
                )
                intensity = self._classify_rain_intensity(rainfall)
                
                data.append({
                    "date": date,
                    "region": region,
                    "rainfall_mm": rainfall,
                    "intensity": intensity,
                    "latitude": region_config["latitude"],
                    "longitude": region_config["longitude"],
                })
        
        df = pd.DataFrame(data)
        return df.sort_values(["region", "date"]).reset_index(drop=True)

    def generate_monthly_summary(self, regions: Optional[List[str]] = None,
                                   year: int = 2025) -> pd.DataFrame:
        if regions is None:
            regions = list(REGIONS.keys())
        
        data = []
        for region in regions:
            region_config = REGIONS[region]
            for month in range(1, 13):
                month_factor = self._get_seasonal_factor(month)
                monthly_rainfall = region_config["base_rainfall"] * region_config["seasonal_factor"] * month_factor
                monthly_rainfall = monthly_rainfall * np.random.uniform(0.8, 1.2)
                
                max_daily = monthly_rainfall / 30 * np.random.uniform(3, 8)
                rain_days = int(10 + np.random.random() * 10)
                
                data.append({
                    "year": year,
                    "month": month,
                    "region": region,
                    "total_rainfall_mm": round(monthly_rainfall, 2),
                    "avg_daily_rainfall_mm": round(monthly_rainfall / 30, 2),
                    "max_daily_rainfall_mm": round(max_daily, 2),
                    "rain_days": rain_days,
                    "latitude": region_config["latitude"],
                    "longitude": region_config["longitude"],
                })
        
        return pd.DataFrame(data)

    def generate_extreme_events(self, regions: Optional[List[str]] = None,
                                 start_date: str = "2023-01-01",
                                 end_date: str = "2025-12-31") -> pd.DataFrame:
        if regions is None:
            regions = list(REGIONS.keys())
        
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        
        data = []
        event_id = 1
        
        for region in regions:
            num_events = np.random.randint(3, 10)
            
            for _ in range(num_events):
                event_days = pd.date_range(
                    start=start + timedelta(days=np.random.randint(0, (end - start).days)),
                    periods=np.random.randint(1, 5),
                    freq="D"
                )
                
                for event_date in event_days:
                    rainfall = np.random.uniform(50, 300)
                    intensity = self._classify_rain_intensity(rainfall)
                    
                    warning_level = "红色预警" if rainfall >= 100 else "橙色预警"
                    
                    data.append({
                        "event_id": f"EVT-{event_id:04d}",
                        "date": event_date,
                        "region": region,
                        "rainfall_mm": round(rainfall, 2),
                        "intensity": intensity,
                        "warning_level": warning_level,
                        "duration_hours": np.random.randint(6, 72),
                        "impact_level": "高" if rainfall >= 150 else "中",
                    })
            
            event_id += 1
        
        df = pd.DataFrame(data)
        return df.sort_values("date").reset_index(drop=True)

    def predict_rainfall_trend(self, historical_data: pd.DataFrame,
                                 forecast_days: int = 7) -> pd.DataFrame:
        region = historical_data["region"].iloc[0]
        region_config = REGIONS.get(region, REGIONS["华东区"])
        
        last_date = historical_data["date"].max()
        forecast_dates = pd.date_range(
            start=last_date + timedelta(days=1),
            periods=forecast_days,
            freq="D"
        )
        
        recent_avg = historical_data.tail(30)["rainfall_mm"].mean()
        recent_std = historical_data.tail(30)["rainfall_mm"].std()
        
        predictions = []
        for i, date in enumerate(forecast_dates):
            month_factor = self._get_seasonal_factor(date.month)
            
            trend = 1 + (i * 0.02 * np.random.choice([-1, 1]))
            base_prediction = recent_avg * month_factor * trend
            
            prediction = np.random.normal(base_prediction, recent_std * 0.5)
            prediction = max(0, prediction)
            
            lower_bound = max(0, prediction * 0.6)
            upper_bound = prediction * 1.4
            
            predictions.append({
                "date": date,
                "region": region,
                "predicted_rainfall_mm": round(prediction, 2),
                "lower_bound_mm": round(lower_bound, 2),
                "upper_bound_mm": round(upper_bound, 2),
                "confidence": round(np.random.uniform(0.6, 0.95), 2),
                "intensity": self._classify_rain_intensity(prediction),
            })
        
        return pd.DataFrame(predictions)

    def calculate_statistics(self, df: pd.DataFrame, date_col: str = "date") -> Dict:
        if df.empty:
            return {}
        
        total = df["rainfall_mm"].sum()
        avg = df["rainfall_mm"].mean()
        max_val = df["rainfall_mm"].max()
        min_val = df["rainfall_mm"].min()
        std = df["rainfall_mm"].std()
        
        rain_days = len(df[df["rainfall_mm"] > 0])
        dry_days = len(df[df["rainfall_mm"] == 0])
        
        intensity_counts = df["intensity"].value_counts().to_dict()
        
        return {
            "total_rainfall_mm": round(total, 2),
            "avg_daily_rainfall_mm": round(avg, 2),
            "max_rainfall_mm": round(max_val, 2),
            "min_rainfall_mm": round(min_val, 2),
            "std_dev_rainfall_mm": round(std, 2) if not np.isnan(std) else 0,
            "total_days": len(df),
            "rain_days": rain_days,
            "dry_days": dry_days,
            "rain_ratio": round(rain_days / len(df) * 100, 1),
            "intensity_distribution": intensity_counts,
        }
