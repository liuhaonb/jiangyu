import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import io
import base64

from data_generator import (
    RainfallDataGenerator, 
    REGIONS, 
    RAIN_INTENSITY, 
    EXTREME_THRESHOLDS
)

st.set_page_config(
    page_title="降雨量气象数据可视化分析系统",
    page_icon="🌧️",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1E88E5;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .warning-orange {
        background-color: #FFA726;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 5px;
        font-weight: bold;
    }
    .warning-red {
        background-color: #EF5350;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 5px;
        font-weight: bold;
    }
    .normal-status {
        background-color: #66BB6A;
        color: white;
        padding: 0.5rem 1rem;
        border-radius: 5px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def get_data_generator():
    return RainfallDataGenerator(seed=42)


def get_download_link(df, filename, text):
    csv = df.to_csv(index=False, encoding='utf-8-sig')
    b64 = base64.b64encode(csv.encode('utf-8-sig')).decode()
    href = f'<a href="data:file/csv;base64,{b64}" download="{filename}">{text}</a>'
    return href


def get_excel_download_link(df_dict, filename, text):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for sheet_name, df in df_dict.items():
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    output.seek(0)
    b64 = base64.b64encode(output.read()).decode()
    href = f'<a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64}" download="{filename}">{text}</a>'
    return href


def sidebar_config():
    st.sidebar.title("🌧️ 系统配置")
    
    monitor_mode = st.sidebar.radio(
        "监测模式",
        ["单区域监测", "多区域对比"],
        index=0
    )
    
    available_regions = list(REGIONS.keys())
    
    if monitor_mode == "单区域监测":
        selected_regions = [st.sidebar.selectbox(
            "选择监测区域",
            available_regions,
            index=0
        )]
    else:
        selected_regions = st.sidebar.multiselect(
            "选择监测区域 (可多选)",
            available_regions,
            default=available_regions[:3]
        )
    
    date_range = st.sidebar.date_input(
        "数据时间范围",
        value=(
            datetime(2025, 1, 1),
            datetime(2025, 12, 31)
        )
    )
    
    forecast_days = st.sidebar.slider(
        "预测天数",
        min_value=3,
        max_value=30,
        value=7
    )
    
    auto_refresh = st.sidebar.checkbox("实时数据自动刷新", value=False)
    
    return {
        "monitor_mode": monitor_mode,
        "selected_regions": selected_regions,
        "date_range": date_range,
        "forecast_days": forecast_days,
        "auto_refresh": auto_refresh
    }


def render_real_time_monitoring(config, data_gen):
    st.markdown("## 📊 实时降雨量监测")
    
    if not config["selected_regions"]:
        st.warning("请在左侧侧边栏选择至少一个监测区域")
        return
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        hours = st.slider("监测时长 (小时)", 6, 72, 24)
        refresh_btn = st.button("🔄 刷新数据")
    
    with col2:
        st.metric(
            "最后更新时间",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    
    real_time_data = data_gen.generate_real_time_data(
        regions=config["selected_regions"],
        hours=hours
    )
    
    if real_time_data.empty:
        st.info("暂无实时数据")
        return
    
    total_rainfall = real_time_data.groupby("region")["rainfall_mm"].sum().reset_index()
    avg_rainfall = real_time_data.groupby("region")["rainfall_mm"].mean().reset_index()
    max_rainfall = real_time_data.groupby("region")["rainfall_mm"].max().reset_index()
    
    metric_cols = st.columns(len(config["selected_regions"]))
    for idx, region in enumerate(config["selected_regions"]):
        region_total = total_rainfall[total_rainfall["region"] == region]["rainfall_mm"].iloc[0]
        region_avg = avg_rainfall[avg_rainfall["region"] == region]["rainfall_mm"].iloc[0]
        region_max = max_rainfall[max_rainfall["region"] == region]["rainfall_mm"].iloc[0]
        
        with metric_cols[idx]:
            st.metric(
                label=f"🌧️ {region} - {hours}小时累计",
                value=f"{region_total:.2f} mm",
                delta=f"最大: {region_max:.2f} mm/h"
            )
    
    tab1, tab2, tab3 = st.tabs(["📈 时间序列图", "🗺️ 区域分布", "📋 数据详情"])
    
    with tab1:
        fig = px.line(
            real_time_data,
            x="timestamp",
            y="rainfall_mm",
            color="region",
            title=f"实时降雨量监测 (最近{hours}小时)",
            labels={"timestamp": "时间", "rainfall_mm": "降雨量 (mm/h)", "region": "区域"},
            markers=True
        )
        fig.update_layout(
            xaxis_title="时间",
            yaxis_title="降雨量 (mm/h)",
            hovermode="x unified"
        )
        st.plotly_chart(fig, use_container_width=True)
        
        fig_area = px.area(
            real_time_data,
            x="timestamp",
            y="rainfall_mm",
            color="region",
            title="降雨量累计分布",
            labels={"timestamp": "时间", "rainfall_mm": "降雨量 (mm)", "region": "区域"}
        )
        st.plotly_chart(fig_area, use_container_width=True)
    
    with tab2:
        region_summary = real_time_data.groupby("region").agg({
            "rainfall_mm": ["sum", "mean", "max"],
            "latitude": "first",
            "longitude": "first"
        }).reset_index()
        
        region_summary.columns = ["region", "total_rainfall", "avg_rainfall", "max_rainfall", "latitude", "longitude"]
        
        col_map, col_stats = st.columns([2, 1])
        
        with col_map:
            fig_map = px.scatter_mapbox(
                region_summary,
                lat="latitude",
                lon="longitude",
                size="total_rainfall",
                color="total_rainfall",
                color_continuous_scale=px.colors.sequential.Blues,
                hover_name="region",
                hover_data={
                    "total_rainfall": ":,.2f",
                    "avg_rainfall": ":,.2f",
                    "max_rainfall": ":,.2f"
                },
                zoom=3,
                center={"lat": 35, "lon": 105},
                title="各区域降雨量分布地图"
            )
            fig_map.update_layout(mapbox_style="carto-positron")
            st.plotly_chart(fig_map, use_container_width=True)
        
        with col_stats:
            st.subheader("区域降雨量排名")
            ranked = region_summary.sort_values("total_rainfall", ascending=False)
            ranked["排名"] = range(1, len(ranked) + 1)
            st.dataframe(
                ranked[["排名", "region", "total_rainfall", "avg_rainfall", "max_rainfall"]],
                hide_index=True,
                column_config={
                    "total_rainfall": st.column_config.NumberColumn("总降雨量 (mm)", format="%.2f"),
                    "avg_rainfall": st.column_config.NumberColumn("平均降雨量 (mm/h)", format="%.2f"),
                    "max_rainfall": st.column_config.NumberColumn("最大降雨量 (mm/h)", format="%.2f")
                }
            )
    
    with tab3:
        st.subheader("详细数据")
        display_data = real_time_data.copy()
        display_data["timestamp"] = display_data["timestamp"].dt.strftime("%Y-%m-%d %H:%M")
        
        intensity_filter = st.multiselect(
            "按降雨强度筛选",
            list(RAIN_INTENSITY.keys()),
            default=list(RAIN_INTENSITY.keys())
        )
        
        if intensity_filter:
            display_data = display_data[display_data["intensity"].isin(intensity_filter)]
        
        st.dataframe(
            display_data[["timestamp", "region", "rainfall_mm", "intensity"]],
            hide_index=True,
            use_container_width=True
        )
        
        st.markdown(
            get_download_link(display_data, "real_time_rainfall.csv", "📥 下载CSV格式数据"),
            unsafe_allow_html=True
        )


def render_historical_statistics(config, data_gen):
    st.markdown("## 📈 历史降雨量统计")
    
    if not config["selected_regions"]:
        st.warning("请在左侧侧边栏选择至少一个监测区域")
        return
    
    start_date, end_date = config["date_range"]
    
    historical_data = data_gen.generate_historical_data(
        regions=config["selected_regions"],
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        freq="D"
    )
    
    if historical_data.empty:
        st.info("暂无历史数据")
        return
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 统计概览", 
        "📈 趋势分析", 
        "📅 月度汇总", 
        "🌧️ 强度分布"
    ])
    
    with tab1:
        st.subheader("关键统计指标")
        
        for region in config["selected_regions"]:
            region_data = historical_data[historical_data["region"] == region]
            stats = data_gen.calculate_statistics(region_data)
            
            with st.expander(f"📊 {region} - 详细统计", expanded=True):
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("总降雨量", f"{stats['total_rainfall_mm']:.2f} mm")
                    st.metric("统计天数", f"{stats['total_days']} 天")
                
                with col2:
                    st.metric("日均降雨量", f"{stats['avg_daily_rainfall_mm']:.2f} mm")
                    st.metric("降雨天数", f"{stats['rain_days']} 天")
                
                with col3:
                    st.metric("最大日降雨量", f"{stats['max_rainfall_mm']:.2f} mm")
                    st.metric("无雨天数", f"{stats['dry_days']} 天")
                
                with col4:
                    st.metric("最小日降雨量", f"{stats['min_rainfall_mm']:.2f} mm")
                    st.metric("降雨占比", f"{stats['rain_ratio']:.1f}%")
                
                st.subheader("降雨强度分布")
                intensity_dist = stats.get("intensity_distribution", {})
                if intensity_dist:
                    intensity_df = pd.DataFrame({
                        "强度等级": list(intensity_dist.keys()),
                        "天数": list(intensity_dist.values())
                    })
                    fig_pie = px.pie(
                        intensity_df,
                        values="天数",
                        names="强度等级",
                        title=f"{region} 降雨强度分布",
                        color_discrete_map={
                            "小雨": "#90EE90",
                            "中雨": "#87CEEB",
                            "大雨": "#4169E1",
                            "暴雨": "#FF6347",
                            "大暴雨": "#FF4500",
                            "特大暴雨": "#8B0000"
                        }
                    )
                    st.plotly_chart(fig_pie, use_container_width=True)
    
    with tab2:
        st.subheader("降雨量趋势分析")
        
        time_agg = st.radio(
            "时间聚合粒度",
            ["日", "周", "月"],
            index=2,
            horizontal=True
        )
        
        trend_data = historical_data.copy()
        trend_data["date"] = pd.to_datetime(trend_data["date"])
        
        if time_agg == "周":
            trend_data["period"] = trend_data["date"].dt.to_period("W")
            period_label = "周"
        elif time_agg == "月":
            trend_data["period"] = trend_data["date"].dt.to_period("M")
            period_label = "月"
        else:
            trend_data["period"] = trend_data["date"].dt.to_period("D")
            period_label = "日"
        
        trend_agg = trend_data.groupby(["region", "period"])["rainfall_mm"].sum().reset_index()
        trend_agg["period"] = trend_agg["period"].astype(str)
        
        fig_trend = px.line(
            trend_agg,
            x="period",
            y="rainfall_mm",
            color="region",
            markers=True,
            title=f"降雨量{period_label}度趋势",
            labels={"period": f"{period_label}份", "rainfall_mm": f"降雨量 (mm/{period_label})", "region": "区域"}
        )
        st.plotly_chart(fig_trend, use_container_width=True)
        
        st.subheader("移动平均趋势")
        window_size = st.slider("移动窗口大小", 3, 30, 7)
        
        for region in config["selected_regions"]:
            region_trend = trend_data[trend_data["region"] == region].copy()
            region_trend = region_trend.sort_values("date")
            region_trend["moving_avg"] = region_trend["rainfall_mm"].rolling(window=window_size).mean()
            
            fig_ma = go.Figure()
            fig_ma.add_trace(go.Scatter(
                x=region_trend["date"],
                y=region_trend["rainfall_mm"],
                mode="lines",
                name="日降雨量",
                opacity=0.5
            ))
            fig_ma.add_trace(go.Scatter(
                x=region_trend["date"],
                y=region_trend["moving_avg"],
                mode="lines",
                name=f"{window_size}日移动平均",
                line=dict(width=3, color="red")
            ))
            fig_ma.update_layout(
                title=f"{region} - 降雨量移动平均",
                xaxis_title="日期",
                yaxis_title="降雨量 (mm)",
                hovermode="x unified"
            )
            st.plotly_chart(fig_ma, use_container_width=True)
    
    with tab3:
        st.subheader("月度降雨量汇总")
        
        selected_year = st.selectbox("选择年份", [2023, 2024, 2025], index=2)
        
        monthly_data = data_gen.generate_monthly_summary(
            regions=config["selected_regions"],
            year=selected_year
        )
        
        if not monthly_data.empty:
            fig_monthly = px.bar(
                monthly_data,
                x="month",
                y="total_rainfall_mm",
                color="region",
                barmode="group",
                title=f"{selected_year}年各区域月度降雨量",
                labels={"month": "月份", "total_rainfall_mm": "总降雨量 (mm)", "region": "区域"},
                category_orders={"month": list(range(1, 13))}
            )
            st.plotly_chart(fig_monthly, use_container_width=True)
            
            monthly_pivot = monthly_data.pivot_table(
                index="month",
                columns="region",
                values="total_rainfall_mm",
                aggfunc="sum"
            ).reset_index()
            monthly_pivot["month"] = monthly_pivot["month"].apply(lambda x: f"{x}月")
            
            st.subheader("月度数据表格")
            st.dataframe(
                monthly_pivot,
                hide_index=True,
                use_container_width=True
            )
            
            st.subheader("降雨天数统计")
            fig_rain_days = px.line(
                monthly_data,
                x="month",
                y="rain_days",
                color="region",
                markers=True,
                title=f"{selected_year}年各区域月度降雨天数",
                labels={"month": "月份", "rain_days": "降雨天数", "region": "区域"}
            )
            st.plotly_chart(fig_rain_days, use_container_width=True)
    
    with tab4:
        st.subheader("降雨强度分布分析")
        
        intensity_order = ["小雨", "中雨", "大雨", "暴雨", "大暴雨", "特大暴雨"]
        
        for region in config["selected_regions"]:
            region_data = historical_data[historical_data["region"] == region]
            
            intensity_counts = region_data["intensity"].value_counts().reindex(intensity_order).fillna(0)
            
            fig_intensity = go.Figure()
            fig_intensity.add_trace(go.Bar(
                x=intensity_counts.index,
                y=intensity_counts.values,
                marker_color=[
                    RAIN_INTENSITY.get(intensity, {"color": "#808080"})["color"]
                    for intensity in intensity_counts.index
                ],
                text=intensity_counts.values,
                textposition="auto"
            ))
            fig_intensity.update_layout(
                title=f"{region} - 降雨强度天数分布",
                xaxis_title="降雨强度等级",
                yaxis_title="天数"
            )
            st.plotly_chart(fig_intensity, use_container_width=True)
        
        st.subheader("强度等级说明")
        intensity_df = pd.DataFrame([
            {"等级": k, "范围 (mm)": f"{v['min']} - {v['max']}", "颜色": v['color']}
            for k, v in RAIN_INTENSITY.items()
        ])
        
        def color_row(row):
            return [f'background-color: {row["颜色"]}; color: white' for _ in row]
        
        st.dataframe(
            intensity_df.drop(columns=["颜色"]),
            hide_index=True,
            use_container_width=True
        )


def render_region_comparison(config, data_gen):
    st.markdown("## 🌍 区域降雨量对比")
    
    if len(config["selected_regions"]) < 2:
        st.warning("请在左侧侧边栏选择至少两个区域进行对比")
        return
    
    start_date, end_date = config["date_range"]
    
    historical_data = data_gen.generate_historical_data(
        regions=config["selected_regions"],
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        freq="D"
    )
    
    if historical_data.empty:
        st.info("暂无数据")
        return
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "🏆 综合排名", 
        "📊 指标对比", 
        "📈 趋势对比", 
        "🗺️ 地理分布"
    ])
    
    with tab1:
        st.subheader("区域综合排名")
        
        region_summary = historical_data.groupby("region").agg({
            "rainfall_mm": ["sum", "mean", "max", "min", "std"],
            "latitude": "first",
            "longitude": "first"
        }).reset_index()
        
        region_summary.columns = [
            "region", "total_rainfall", "avg_rainfall", "max_rainfall", 
            "min_rainfall", "std_rainfall", "latitude", "longitude"
        ]
        
        rain_days = historical_data[historical_data["rainfall_mm"] > 0].groupby("region").size()
        total_days = historical_data.groupby("region").size()
        region_summary["rain_ratio"] = (rain_days / total_days * 100).values
        
        region_summary["rank_total"] = region_summary["total_rainfall"].rank(ascending=False, method="min")
        region_summary["rank_avg"] = region_summary["avg_rainfall"].rank(ascending=False, method="min")
        region_summary["rank_max"] = region_summary["max_rainfall"].rank(ascending=False, method="min")
        
        region_summary["综合排名"] = (
            region_summary["rank_total"] * 0.4 + 
            region_summary["rank_avg"] * 0.3 + 
            region_summary["rank_max"] * 0.3
        ).rank(method="min")
        
        ranked = region_summary.sort_values("综合排名")
        
        col1, col2 = st.columns([3, 2])
        
        with col1:
            st.subheader("排名详情")
            
            display_rank = ranked[[
                "综合排名", "region", "total_rainfall", "avg_rainfall", 
                "max_rainfall", "rain_ratio"
            ]].copy()
            display_rank["综合排名"] = display_rank["综合排名"].astype(int)
            
            st.dataframe(
                display_rank,
                hide_index=True,
                column_config={
                    "region": "区域",
                    "total_rainfall": st.column_config.NumberColumn("总降雨量 (mm)", format="%.2f"),
                    "avg_rainfall": st.column_config.NumberColumn("日均降雨量 (mm)", format="%.2f"),
                    "max_rainfall": st.column_config.NumberColumn("最大日降雨量 (mm)", format="%.2f"),
                    "rain_ratio": st.column_config.NumberColumn("降雨占比 (%)", format="%.1f")
                },
                use_container_width=True
            )
        
        with col2:
            st.subheader("冠军区域")
            champion = ranked.iloc[0]
            st.metric("🏆 综合排名第一", champion["region"])
            st.metric("总降雨量", f"{champion['total_rainfall']:.2f} mm")
            st.metric("日均降雨量", f"{champion['avg_rainfall']:.2f} mm")
            st.metric("降雨占比", f"{champion['rain_ratio']:.1f}%")
            
            if len(ranked) >= 2:
                runner_up = ranked.iloc[1]
                st.subheader("亚军区域")
                st.metric("🥈 综合排名第二", runner_up["region"])
        
        st.subheader("总降雨量对比")
        fig_total = px.bar(
            ranked,
            x="region",
            y="total_rainfall",
            color="total_rainfall",
            color_continuous_scale=px.colors.sequential.Blues,
            text="total_rainfall",
            title="各区域总降雨量排名",
            labels={"region": "区域", "total_rainfall": "总降雨量 (mm)"}
        )
        fig_total.update_traces(texttemplate='%{text:.1f}', textposition='outside')
        st.plotly_chart(fig_total, use_container_width=True)
    
    with tab2:
        st.subheader("多维度指标对比")
        
        comparison_metrics = st.multiselect(
            "选择对比指标",
            ["总降雨量", "日均降雨量", "最大日降雨量", "最小日降雨量", "降雨占比"],
            default=["总降雨量", "日均降雨量", "最大日降雨量"]
        )
        
        metric_mapping = {
            "总降雨量": "total_rainfall",
            "日均降雨量": "avg_rainfall",
            "最大日降雨量": "max_rainfall",
            "最小日降雨量": "min_rainfall",
            "降雨占比": "rain_ratio"
        }
        
        for metric_name in comparison_metrics:
            metric_col = metric_mapping[metric_name]
            
            sorted_data = region_summary.sort_values(metric_col, ascending=False)
            
            fig = px.bar(
                sorted_data,
                x="region",
                y=metric_col,
                color="region",
                title=f"各区域{metric_name}对比",
                labels={"region": "区域", metric_col: metric_name},
                text=metric_col
            )
            fig.update_traces(texttemplate='%{text:.1f}', textposition='outside')
            st.plotly_chart(fig, use_container_width=True)
        
        st.subheader("雷达图对比")
        
        radar_data = region_summary.copy()
        
        radar_data["norm_total"] = radar_data["total_rainfall"] / radar_data["total_rainfall"].max() * 100
        radar_data["norm_avg"] = radar_data["avg_rainfall"] / radar_data["avg_rainfall"].max() * 100
        radar_data["norm_max"] = radar_data["max_rainfall"] / radar_data["max_rainfall"].max() * 100
        radar_data["norm_ratio"] = radar_data["rain_ratio"] / radar_data["rain_ratio"].max() * 100
        
        fig_radar = go.Figure()
        
        for _, row in radar_data.iterrows():
            fig_radar.add_trace(go.Scatterpolar(
                r=[row["norm_total"], row["norm_avg"], row["norm_max"], row["norm_ratio"]],
                theta=["总降雨量", "日均降雨量", "最大降雨量", "降雨占比"],
                fill="toself",
                name=row["region"]
            ))
        
        fig_radar.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100]
                )
            ),
            showlegend=True,
            title="区域综合实力雷达图 (标准化后)"
        )
        st.plotly_chart(fig_radar, use_container_width=True)
    
    with tab3:
        st.subheader("时间趋势对比")
        
        trend_data = historical_data.copy()
        trend_data["date"] = pd.to_datetime(trend_data["date"])
        trend_data["month"] = trend_data["date"].dt.to_period("M")
        
        monthly_trend = trend_data.groupby(["region", "month"])["rainfall_mm"].sum().reset_index()
        monthly_trend["month"] = monthly_trend["month"].astype(str)
        
        fig_trend = px.line(
            monthly_trend,
            x="month",
            y="rainfall_mm",
            color="region",
            markers=True,
            title="各区域月度降雨量趋势对比",
            labels={"month": "月份", "rainfall_mm": "降雨量 (mm)", "region": "区域"}
        )
        st.plotly_chart(fig_trend, use_container_width=True)
        
        st.subheader("累积降雨量对比")
        for region in config["selected_regions"]:
            region_data = trend_data[trend_data["region"] == region].copy()
            region_data = region_data.sort_values("date")
            region_data["cumulative"] = region_data["rainfall_mm"].cumsum()
            
            fig_cum = px.line(
                region_data,
                x="date",
                y="cumulative",
                title=f"{region} - 累积降雨量",
                labels={"date": "日期", "cumulative": "累积降雨量 (mm)"}
            )
            st.plotly_chart(fig_cum, use_container_width=True)
        
        fig_cum_all = go.Figure()
        for region in config["selected_regions"]:
            region_data = trend_data[trend_data["region"] == region].copy()
            region_data = region_data.sort_values("date")
            region_data["cumulative"] = region_data["rainfall_mm"].cumsum()
            
            fig_cum_all.add_trace(go.Scatter(
                x=region_data["date"],
                y=region_data["cumulative"],
                mode="lines",
                name=region
            ))
        
        fig_cum_all.update_layout(
            title="所有区域累积降雨量对比",
            xaxis_title="日期",
            yaxis_title="累积降雨量 (mm)",
            hovermode="x unified"
        )
        st.plotly_chart(fig_cum_all, use_container_width=True)
    
    with tab4:
        st.subheader("地理分布视图")
        
        region_summary = historical_data.groupby("region").agg({
            "rainfall_mm": "sum",
            "latitude": "first",
            "longitude": "first"
        }).reset_index()
        
        fig_map = px.scatter_mapbox(
            region_summary,
            lat="latitude",
            lon="longitude",
            size="rainfall_mm",
            color="rainfall_mm",
            color_continuous_scale=px.colors.sequential.Blues,
            hover_name="region",
            hover_data={"rainfall_mm": ":,.2f"},
            zoom=3,
            center={"lat": 35, "lon": 105},
            title="各区域降雨量地理分布"
        )
        fig_map.update_layout(mapbox_style="carto-positron")
        st.plotly_chart(fig_map, use_container_width=True)
        
        st.subheader("区域基本信息")
        region_info = pd.DataFrame([
            {
                "区域": k,
                "基准月降雨量 (mm)": v["base_rainfall"],
                "季节系数": v["seasonal_factor"],
                "纬度": v["latitude"],
                "经度": v["longitude"]
            }
            for k, v in REGIONS.items()
            if k in config["selected_regions"]
        ])
        st.dataframe(region_info, hide_index=True, use_container_width=True)


def render_trend_prediction(config, data_gen):
    st.markdown("## 🔮 降雨趋势预测")
    
    if not config["selected_regions"]:
        st.warning("请在左侧侧边栏选择至少一个监测区域")
        return
    
    forecast_days = config["forecast_days"]
    
    tab1, tab2, tab3 = st.tabs([
        "📈 预测结果", 
        "📊 预测详情", 
        "🔍 模型说明"
    ])
    
    with tab1:
        st.subheader(f"未来{forecast_days}天降雨预测")
        
        all_predictions = []
        
        for region in config["selected_regions"]:
            historical_data = data_gen.generate_historical_data(
                regions=[region],
                start_date="2025-01-01",
                end_date="2025-12-31",
                freq="D"
            )
            
            if not historical_data.empty:
                prediction = data_gen.predict_rainfall_trend(
                    historical_data,
                    forecast_days=forecast_days
                )
                all_predictions.append(prediction)
        
        if not all_predictions:
            st.info("无法生成预测数据")
            return
        
        combined_predictions = pd.concat(all_predictions, ignore_index=True)
        
        fig_pred = px.line(
            combined_predictions,
            x="date",
            y="predicted_rainfall_mm",
            color="region",
            error_y="upper_bound_mm",
            error_y_minus="lower_bound_mm",
            markers=True,
            title=f"未来{forecast_days}天降雨量预测",
            labels={"date": "日期", "predicted_rainfall_mm": "预测降雨量 (mm)", "region": "区域"}
        )
        st.plotly_chart(fig_pred, use_container_width=True)
        
        for region in config["selected_regions"]:
            region_pred = combined_predictions[combined_predictions["region"] == region]
            
            if not region_pred.empty:
                with st.expander(f"📊 {region} - 详细预测区间", expanded=True):
                    fig_region = go.Figure()
                    
                    fig_region.add_trace(go.Scatter(
                        x=region_pred["date"],
                        y=region_pred["upper_bound_mm"],
                        mode="lines",
                        line=dict(width=0),
                        showlegend=False
                    ))
                    fig_region.add_trace(go.Scatter(
                        x=region_pred["date"],
                        y=region_pred["lower_bound_mm"],
                        mode="lines",
                        fill="tonexty",
                        fillcolor="rgba(0,100,255,0.2)",
                        line=dict(width=0),
                        name="预测区间 (95%)"
                    ))
                    fig_region.add_trace(go.Scatter(
                        x=region_pred["date"],
                        y=region_pred["predicted_rainfall_mm"],
                        mode="lines+markers",
                        line=dict(color="blue", width=2),
                        name="预测值"
                    ))
                    
                    fig_region.update_layout(
                        title=f"{region} - 预测区间展示",
                        xaxis_title="日期",
                        yaxis_title="降雨量 (mm)",
                        hovermode="x unified"
                    )
                    st.plotly_chart(fig_region, use_container_width=True)
        
        st.subheader("预测结果汇总")
        pred_summary = combined_predictions.groupby("region").agg({
            "predicted_rainfall_mm": ["sum", "mean", "max", "min"],
            "confidence": "mean"
        }).reset_index()
        
        pred_summary.columns = [
            "region", "total_predicted", "avg_predicted", 
            "max_predicted", "min_predicted", "avg_confidence"
        ]
        
        st.dataframe(
            pred_summary,
            hide_index=True,
            column_config={
                "region": "区域",
                "total_predicted": st.column_config.NumberColumn("预测总降雨量 (mm)", format="%.2f"),
                "avg_predicted": st.column_config.NumberColumn("预测日均降雨量 (mm)", format="%.2f"),
                "max_predicted": st.column_config.NumberColumn("预测最大日降雨量 (mm)", format="%.2f"),
                "min_predicted": st.column_config.NumberColumn("预测最小日降雨量 (mm)", format="%.2f"),
                "avg_confidence": st.column_config.NumberColumn("平均置信度", format="%.2f")
            },
            use_container_width=True
        )
    
    with tab2:
        st.subheader("预测详情表格")
        
        for region in config["selected_regions"]:
            region_pred = combined_predictions[combined_predictions["region"] == region].copy()
            
            if not region_pred.empty:
                st.subheader(f"{region} - 预测详情")
                
                region_pred["date"] = region_pred["date"].dt.strftime("%Y-%m-%d")
                
                display_df = region_pred[[
                    "date", "predicted_rainfall_mm", "lower_bound_mm", 
                    "upper_bound_mm", "confidence", "intensity"
                ]]
                
                st.dataframe(
                    display_df,
                    hide_index=True,
                    column_config={
                        "date": "日期",
                        "predicted_rainfall_mm": st.column_config.NumberColumn("预测降雨量 (mm)", format="%.2f"),
                        "lower_bound_mm": st.column_config.NumberColumn("下限 (mm)", format="%.2f"),
                        "upper_bound_mm": st.column_config.NumberColumn("上限 (mm)", format="%.2f"),
                        "confidence": st.column_config.NumberColumn("置信度", format="%.2f"),
                        "intensity": "降雨强度"
                    },
                    use_container_width=True
                )
        
        st.subheader("降雨强度预测分布")
        intensity_dist = combined_predictions.groupby(["region", "intensity"]).size().reset_index(name="days")
        
        fig_intensity = px.bar(
            intensity_dist,
            x="intensity",
            y="days",
            color="region",
            barmode="group",
            title="预测期内各强度降雨天数",
            labels={"intensity": "降雨强度", "days": "天数", "region": "区域"},
            category_orders={"intensity": ["小雨", "中雨", "大雨", "暴雨", "大暴雨", "特大暴雨"]}
        )
        st.plotly_chart(fig_intensity, use_container_width=True)
    
    with tab3:
        st.subheader("预测模型说明")
        
        st.markdown("""
        ### 预测方法简介
        
        本系统采用**时间序列统计模型**结合**季节性因子分析**进行降雨量预测。
        
        #### 核心算法：
        
        1. **历史数据学习**：
           - 分析过去30天的降雨量统计特征
           - 计算平均值、标准差等统计指标
           - 识别降雨模式和周期性
        
        2. **季节性调整**：
           - 不同月份具有不同的降雨特征
           - 夏季（6-8月）通常降雨量较大
           - 冬季（12-2月）通常降雨量较小
        
        3. **置信区间计算**：
           - 基于历史数据的波动范围
           - 预测值 ± 标准差 × 置信系数
           - 置信区间反映预测的不确定性
        """)
        
        st.info("""
        💡 **预测说明**：
        - 预测结果基于历史数据模式和季节性规律
        - 实际降雨量可能因突发天气系统而有所不同
        - 置信区间越宽，表示预测不确定性越高
        - 建议结合专业气象预报进行决策
        """)
        
        st.subheader("季节性因子参考")
        
        seasonal_factors = pd.DataFrame({
            "月份": ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"],
            "季节系数": [0.5, 0.6, 0.8, 1.0, 1.2, 1.5, 1.8, 1.6, 1.2, 0.9, 0.7, 0.5]
        })
        
        fig_seasonal = px.line(
            seasonal_factors,
            x="月份",
            y="季节系数",
            markers=True,
            title="全年降雨季节性系数分布",
            labels={"月份": "月份", "季节系数": "季节系数"}
        )
        st.plotly_chart(fig_seasonal, use_container_width=True)


def render_extreme_warning(config, data_gen):
    st.markdown("## ⚠️ 极端降雨预警")
    
    if not config["selected_regions"]:
        st.warning("请在左侧侧边栏选择至少一个监测区域")
        return
    
    start_date, end_date = config["date_range"]
    
    extreme_events = data_gen.generate_extreme_events(
        regions=config["selected_regions"],
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d")
    )
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "🚨 当前预警", 
        "📋 历史事件", 
        "📊 统计分析", 
        "📖 预警标准"
    ])
    
    with tab1:
        st.subheader("实时预警状态")
        
        warning_threshold = st.slider(
            "预警阈值 (mm/h)",
            min_value=20,
            max_value=200,
            value=50
        )
        
        real_time_data = data_gen.generate_real_time_data(
            regions=config["selected_regions"],
            hours=24
        )
        
        recent_max = real_time_data.groupby("region")["rainfall_mm"].max().reset_index()
        recent_max.columns = ["region", "max_rainfall_24h"]
        
        warning_levels = []
        for _, row in recent_max.iterrows():
            rainfall = row["max_rainfall_24h"]
            if rainfall >= EXTREME_THRESHOLDS["红色预警"]:
                warning_levels.append({
                    "region": row["region"],
                    "max_rainfall": rainfall,
                    "level": "红色预警",
                    "status": "严重"
                })
            elif rainfall >= EXTREME_THRESHOLDS["橙色预警"]:
                warning_levels.append({
                    "region": row["region"],
                    "max_rainfall": rainfall,
                    "level": "橙色预警",
                    "status": "较重"
                })
            elif rainfall >= warning_threshold:
                warning_levels.append({
                    "region": row["region"],
                    "max_rainfall": rainfall,
                    "level": "关注",
                    "status": "一般"
                })
            else:
                warning_levels.append({
                    "region": row["region"],
                    "max_rainfall": rainfall,
                    "level": "正常",
                    "status": "正常"
                })
        
        warning_df = pd.DataFrame(warning_levels)
        
        cols = st.columns(len(config["selected_regions"]))
        for idx, (_, row) in enumerate(warning_df.iterrows()):
            with cols[idx]:
                if row["level"] == "红色预警":
                    st.markdown(f"""
                    <div style="background-color: #EF5350; padding: 20px; border-radius: 10px; text-align: center;">
                        <h3 style="color: white; margin: 0;">🚨 {row["region"]}</h3>
                        <h1 style="color: white; margin: 10px 0;">{row["level"]}</h1>
                        <p style="color: white; margin: 0;">最大降雨量: {row["max_rainfall"]:.2f} mm/h</p>
                    </div>
                    """, unsafe_allow_html=True)
                elif row["level"] == "橙色预警":
                    st.markdown(f"""
                    <div style="background-color: #FFA726; padding: 20px; border-radius: 10px; text-align: center;">
                        <h3 style="color: white; margin: 0;">⚠️ {row["region"]}</h3>
                        <h1 style="color: white; margin: 10px 0;">{row["level"]}</h1>
                        <p style="color: white; margin: 0;">最大降雨量: {row["max_rainfall"]:.2f} mm/h</p>
                    </div>
                    """, unsafe_allow_html=True)
                elif row["level"] == "关注":
                    st.markdown(f"""
                    <div style="background-color: #FFEB3B; padding: 20px; border-radius: 10px; text-align: center;">
                        <h3 style="color: #333; margin: 0;">👁️ {row["region"]}</h3>
                        <h1 style="color: #333; margin: 10px 0;">{row["level"]}</h1>
                        <p style="color: #333; margin: 0;">最大降雨量: {row["max_rainfall"]:.2f} mm/h</p>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div style="background-color: #66BB6A; padding: 20px; border-radius: 10px; text-align: center;">
                        <h3 style="color: white; margin: 0;">✅ {row["region"]}</h3>
                        <h1 style="color: white; margin: 10px 0;">{row["level"]}</h1>
                        <p style="color: white; margin: 0;">最大降雨量: {row["max_rainfall"]:.2f} mm/h</p>
                    </div>
                    """, unsafe_allow_html=True)
        
        has_warning = any(warning_df["level"] != "正常")
        if has_warning:
            st.warning("""
            ⚠️ **预警提示**：
            - 部分区域降雨量已达到预警阈值
            - 请密切关注天气变化
            - 建议做好防汛准备工作
            """)
        else:
            st.success("✅ 所有区域降雨情况正常，无预警")
    
    with tab2:
        st.subheader("历史极端降雨事件")
        
        if extreme_events.empty:
            st.info("该时间段内无极端降雨事件记录")
        else:
            event_filter = st.multiselect(
                "按预警级别筛选",
                ["红色预警", "橙色预警"],
                default=["红色预警", "橙色预警"]
            )
            
            filtered_events = extreme_events[extreme_events["warning_level"].isin(event_filter)]
            
            if not filtered_events.empty:
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("极端事件总数", len(filtered_events))
                with col2:
                    red_events = len(filtered_events[filtered_events["warning_level"] == "红色预警"])
                    st.metric("红色预警事件", red_events)
                
                filtered_events["date"] = filtered_events["date"].dt.strftime("%Y-%m-%d")
                
                display_events = filtered_events[[
                    "event_id", "date", "region", "rainfall_mm", 
                    "intensity", "warning_level", "duration_hours", "impact_level"
                ]]
                
                st.dataframe(
                    display_events,
                    hide_index=True,
                    column_config={
                        "event_id": "事件ID",
                        "date": "日期",
                        "region": "区域",
                        "rainfall_mm": st.column_config.NumberColumn("降雨量 (mm)", format="%.2f"),
                        "intensity": "降雨强度",
                        "warning_level": "预警级别",
                        "duration_hours": "持续时长 (小时)",
                        "impact_level": "影响等级"
                    },
                    use_container_width=True
                )
                
                selected_event = st.selectbox(
                    "查看事件详情",
                    display_events["event_id"].tolist()
                )
                
                if selected_event:
                    event_detail = filtered_events[filtered_events["event_id"] == selected_event].iloc[0]
                    
                    st.subheader(f"事件 {selected_event} 详情")
                    
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("发生日期", event_detail["date"])
                        st.metric("影响区域", event_detail["region"])
                    with col2:
                        st.metric("降雨量", f"{event_detail['rainfall_mm']:.2f} mm")
                        st.metric("降雨强度", event_detail["intensity"])
                    with col3:
                        st.metric("预警级别", event_detail["warning_level"])
                        st.metric("持续时长", f"{event_detail['duration_hours']} 小时")
                    with col4:
                        st.metric("影响等级", event_detail["impact_level"])
            else:
                st.info("筛选条件下无事件记录")
    
    with tab3:
        st.subheader("极端事件统计分析")
        
        if extreme_events.empty:
            st.info("暂无极端事件数据")
        else:
            col1, col2 = st.columns(2)
            
            with col1:
                region_count = extreme_events.groupby("region").size().reset_index(name="event_count")
                region_count = region_count.sort_values("event_count", ascending=False)
                
                fig_region = px.bar(
                    region_count,
                    x="region",
                    y="event_count",
                    color="event_count",
                    color_continuous_scale=px.colors.sequential.Reds,
                    title="各区域极端事件数量",
                    labels={"region": "区域", "event_count": "事件数量"},
                    text="event_count"
                )
                st.plotly_chart(fig_region, use_container_width=True)
            
            with col2:
                warning_count = extreme_events.groupby("warning_level").size().reset_index(name="count")
                
                fig_warning = px.pie(
                    warning_count,
                    values="count",
                    names="warning_level",
                    title="预警级别分布",
                    color_discrete_map={"红色预警": "#EF5350", "橙色预警": "#FFA726"}
                )
                st.plotly_chart(fig_warning, use_container_width=True)
            
            st.subheader("降雨量分布")
            fig_hist = px.histogram(
                extreme_events,
                x="rainfall_mm",
                color="warning_level",
                title="极端事件降雨量分布",
                labels={"rainfall_mm": "降雨量 (mm)", "warning_level": "预警级别"},
                marginal="box",
                color_discrete_map={"红色预警": "#EF5350", "橙色预警": "#FFA726"}
            )
            st.plotly_chart(fig_hist, use_container_width=True)
            
            st.subheader("极端事件统计指标")
            extreme_stats = extreme_events.groupby("region").agg({
                "rainfall_mm": ["count", "sum", "mean", "max", "min"],
                "duration_hours": ["mean", "max"]
            }).reset_index()
            
            extreme_stats.columns = [
                "region", "event_count", "total_rainfall", 
                "avg_rainfall", "max_rainfall", "min_rainfall",
                "avg_duration", "max_duration"
            ]
            
            st.dataframe(
                extreme_stats,
                hide_index=True,
                column_config={
                    "region": "区域",
                    "event_count": "事件数量",
                    "total_rainfall": st.column_config.NumberColumn("总降雨量 (mm)", format="%.2f"),
                    "avg_rainfall": st.column_config.NumberColumn("平均降雨量 (mm)", format="%.2f"),
                    "max_rainfall": st.column_config.NumberColumn("最大降雨量 (mm)", format="%.2f"),
                    "min_rainfall": st.column_config.NumberColumn("最小降雨量 (mm)", format="%.2f"),
                    "avg_duration": st.column_config.NumberColumn("平均持续时长 (小时)", format="%.1f"),
                    "max_duration": "最大持续时长 (小时)"
                },
                use_container_width=True
            )
    
    with tab4:
        st.subheader("降雨预警标准说明")
        
        st.markdown("""
        ### 中国气象局降雨等级标准
        
        #### 降雨强度划分：
        
        | 等级 | 24小时降雨量 (mm) | 1小时降雨量 (mm) | 描述 |
        |------|------------------|-----------------|------|
        | 小雨 | 0.1 - 9.9 | ≤ 2.5 | 雨点清晰可见，无漂浮现象 |
        | 中雨 | 10.0 - 24.9 | 2.6 - 8.0 | 雨落如线，雨滴不易分辨 |
        | 大雨 | 25.0 - 49.9 | 8.1 - 15.9 | 雨降如倾盆，模糊成片 |
        | 暴雨 | 50.0 - 99.9 | 16.0 - 31.9 | 倾盆大雨，易造成积水 |
        | 大暴雨 | 100.0 - 249.9 | 32.0 - 69.9 | 严重暴雨，可能引发洪涝 |
        | 特大暴雨 | ≥ 250.0 | ≥ 70.0 | 极端暴雨，严重灾害风险 |
        
        #### 预警信号等级：
        
        1. **蓝色预警**：12小时内降雨量将达50毫米以上，或者已达50毫米以上且降雨可能持续
        
        2. **黄色预警**：6小时内降雨量将达50毫米以上，或者已达50毫米以上且降雨可能持续
        
        3. **橙色预警**：3小时内降雨量将达50毫米以上，或者已达50毫米以上且降雨可能持续
        
        4. **红色预警**：3小时内降雨量将达100毫米以上，或者已达100毫米以上且降雨可能持续
        """)
        
        st.warning("""
        ⚠️ **注意事项**：
        - 本系统预警基于虚拟数据生成，仅供演示使用
        - 实际气象预警请以官方发布为准
        - 极端降雨可能引发城市内涝、山洪等灾害
        - 请密切关注天气变化，做好防灾准备
        """)


def render_data_export(config, data_gen):
    st.markdown("## 📤 数据导出与报表生成")
    
    if not config["selected_regions"]:
        st.warning("请在左侧侧边栏选择至少一个监测区域")
        return
    
    start_date, end_date = config["date_range"]
    
    tab1, tab2, tab3 = st.tabs([
        "📋 数据导出", 
        "📊 报表生成", 
        "📁 导出历史"
    ])
    
    with tab1:
        st.subheader("数据导出设置")
        
        export_data_type = st.multiselect(
            "选择要导出的数据类型",
            ["实时监测数据", "历史日数据", "月度汇总数据", "极端事件数据", "预测数据"],
            default=["历史日数据", "月度汇总数据"]
        )
        
        export_format = st.radio(
            "导出格式",
            ["CSV", "Excel (.xlsx)"],
            horizontal=True
        )
        
        col1, col2 = st.columns(2)
        with col1:
            include_timestamp = st.checkbox("包含时间戳", value=True)
        with col2:
            include_geo = st.checkbox("包含地理坐标", value=False)
        
        st.subheader("数据预览")
        
        export_data_dict = {}
        
        if "实时监测数据" in export_data_type:
            real_time_data = data_gen.generate_real_time_data(
                regions=config["selected_regions"],
                hours=24
            )
            if not real_time_data.empty:
                real_time_data["timestamp"] = real_time_data["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
                export_data_dict["实时监测数据"] = real_time_data
                st.markdown("**实时监测数据:**")
                st.dataframe(real_time_data.head(), use_container_width=True)
        
        if "历史日数据" in export_data_type:
            historical_data = data_gen.generate_historical_data(
                regions=config["selected_regions"],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                freq="D"
            )
            if not historical_data.empty:
                historical_data["date"] = historical_data["date"].dt.strftime("%Y-%m-%d")
                export_data_dict["历史日数据"] = historical_data
                st.markdown("**历史日数据:**")
                st.dataframe(historical_data.head(), use_container_width=True)
        
        if "月度汇总数据" in export_data_type:
            monthly_data = data_gen.generate_monthly_summary(
                regions=config["selected_regions"],
                year=end_date.year
            )
            if not monthly_data.empty:
                export_data_dict["月度汇总数据"] = monthly_data
                st.markdown("**月度汇总数据:**")
                st.dataframe(monthly_data.head(), use_container_width=True)
        
        if "极端事件数据" in export_data_type:
            extreme_data = data_gen.generate_extreme_events(
                regions=config["selected_regions"],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )
            if not extreme_data.empty:
                extreme_data["date"] = extreme_data["date"].dt.strftime("%Y-%m-%d")
                export_data_dict["极端事件数据"] = extreme_data
                st.markdown("**极端事件数据:**")
                st.dataframe(extreme_data.head(), use_container_width=True)
        
        if "预测数据" in export_data_type:
            all_predictions = []
            for region in config["selected_regions"]:
                historical_data = data_gen.generate_historical_data(
                    regions=[region],
                    start_date="2025-01-01",
                    end_date="2025-12-31",
                    freq="D"
                )
                if not historical_data.empty:
                    prediction = data_gen.predict_rainfall_trend(
                        historical_data,
                        forecast_days=config["forecast_days"]
                    )
                    prediction["date"] = prediction["date"].dt.strftime("%Y-%m-%d")
                    all_predictions.append(prediction)
            
            if all_predictions:
                combined_predictions = pd.concat(all_predictions, ignore_index=True)
                export_data_dict["预测数据"] = combined_predictions
                st.markdown("**预测数据:**")
                st.dataframe(combined_predictions.head(), use_container_width=True)
        
        if export_data_dict:
            total_records = sum(len(df) for df in export_data_dict.values())
            st.metric("即将导出", f"{len(export_data_dict)} 个数据集，共 {total_records} 条记录")
            
            if st.button("📥 生成导出文件", type="primary"):
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                if export_format == "CSV":
                    for sheet_name, df in export_data_dict.items():
                        filename = f"rainfall_{sheet_name}_{timestamp}.csv"
                        st.markdown(
                            get_download_link(df, filename, f"📥 下载 {sheet_name} (CSV)"),
                            unsafe_allow_html=True
                        )
                else:
                    filename = f"rainfall_data_export_{timestamp}.xlsx"
                    st.markdown(
                        get_excel_download_link(export_data_dict, filename, "📥 下载全部数据 (Excel)"),
                        unsafe_allow_html=True
                    )
                    
                    st.success("✅ 导出文件已生成，点击上方链接下载")
        else:
            st.info("请选择至少一种数据类型进行导出")
    
    with tab2:
        st.subheader("自动生成分析报表")
        
        report_type = st.selectbox(
            "报表类型",
            ["综合分析报告", "月度报告", "极端事件报告", "趋势预测报告"]
        )
        
        report_format = st.radio(
            "报表格式",
            ["Markdown格式 (适合预览)", "HTML格式 (适合导出)"],
            horizontal=True
        )
        
        if st.button("📊 生成分析报告", type="primary"):
            st.subheader(f"📄 {report_type}")
            
            historical_data = data_gen.generate_historical_data(
                regions=config["selected_regions"],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                freq="D"
            )
            
            if historical_data.empty:
                st.info("暂无数据生成报告")
            else:
                total_rainfall = historical_data.groupby("region")["rainfall_mm"].sum().sort_values(ascending=False)
                region_stats = historical_data.groupby("region").apply(
                    lambda x: pd.Series({
                        "total": x["rainfall_mm"].sum(),
                        "avg": x["rainfall_mm"].mean(),
                        "max": x["rainfall_mm"].max(),
                        "rain_days": len(x[x["rainfall_mm"] > 0])
                    })
                ).reset_index()
                
                report_content = f"""
# 降雨量气象数据分析报告

## 报告信息
- **报告类型**: {report_type}
- **生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
- **数据范围**: {start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}
- **监测区域**: {', '.join(config['selected_regions'])}

---

## 一、总体概况

### 1.1 各区域降雨量统计

| 区域 | 总降雨量 (mm) | 日均降雨量 (mm) | 最大日降雨量 (mm) | 降雨天数 |
|------|--------------|----------------|------------------|----------|
"""
                
                for _, row in region_stats.iterrows():
                    report_content += f"| {row['region']} | {row['total']:.2f} | {row['avg']:.2f} | {row['max']:.2f} | {int(row['rain_days'])} |\n"
                
                report_content += f"""
### 1.2 关键指标摘要

- **监测区域总数**: {len(config['selected_regions'])} 个
- **统计周期**: {(end_date - start_date).days + 1} 天
- **降雨量最高区域**: {total_rainfall.index[0]} ({total_rainfall.iloc[0]:.2f} mm)
- **降雨量最低区域**: {total_rainfall.index[-1]} ({total_rainfall.iloc[-1]:.2f} mm)

---

## 二、详细分析

### 2.1 区域对比分析

根据统计数据，各区域降雨量表现如下：

"""
                
                for idx, (region, rainfall) in enumerate(total_rainfall.items(), 1):
                    report_content += f"{idx}. **{region}**: {rainfall:.2f} mm\n"
                
                report_content += """
### 2.2 降雨强度分布

各区域降雨强度分布情况反映了当地的气候特征。一般来说：
- 小雨和中雨占比最高，属于常态降雨
- 大雨和暴雨属于强降雨事件
- 大暴雨和特大暴雨属于极端天气事件

---

## 三、结论与建议

### 3.1 主要结论

1. 降雨量存在明显的区域差异，南方地区普遍高于北方地区
2. 降雨量存在明显的季节性特征，夏季降雨量较大
3. 极端降雨事件虽然发生频率较低，但影响较大

### 3.2 建议措施

1. **防汛准备**：降雨量较高的区域应提前做好防汛准备
2. **监测预警**：加强极端降雨事件的监测和预警
3. **排水系统**：城市地区应确保排水系统畅通
4. **应急响应**：建立完善的极端天气应急响应机制

---

*本报告基于虚拟数据生成，仅供演示和学习使用。*
"""
                
                if report_format == "Markdown格式 (适合预览)":
                    st.markdown(report_content)
                    
                    st.download_button(
                        "📥 下载 Markdown 报告",
                        report_content,
                        file_name=f"rainfall_report_{datetime.now().strftime('%Y%m%d')}.md",
                        mime="text/markdown"
                    )
                else:
                    html_body = report_content
                    html_body = html_body.replace('# ', '<h1>')
                    html_body = html_body.replace('## ', '</h1><h2>')
                    html_body = html_body.replace('### ', '</h2><h3>')
                    html_body = html_body.replace('\n---', '</h3><hr>')
                    html_body = html_body.replace('\n|', '</h3><table>')
                    html_body = html_body.replace('\n- ', '<li>')
                    html_body = html_body.replace('1. ', '<li>')
                    html_body = html_body.replace('2. ', '</li><li>')
                    html_body = html_body.replace('3. ', '</li><li>')
                    html_body = html_body.replace('4. ', '</li><li>')
                    
                    html_content = f"""
                    <!DOCTYPE html>
                    <html>
                    <head>
                        <meta charset="UTF-8">
                        <title>降雨量气象数据分析报告</title>
                        <style>
                            body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }}
                            h1 {{ color: #1E88E5; }}
                            h2 {{ color: #333; border-bottom: 2px solid #1E88E5; padding-bottom: 10px; }}
                            h3 {{ color: #555; }}
                            table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
                            th {{ background-color: #f5f5f5; font-weight: bold; }}
                            tr:hover {{ background-color: #f9f9f9; }}
                            hr {{ margin: 30px 0; }}
                        </style>
                    </head>
                    <body>
                        {html_body}
                    </body>
                    </html>
                    """
                    
                    st.download_button(
                        "📥 下载 HTML 报告",
                        html_content,
                        file_name=f"rainfall_report_{datetime.now().strftime('%Y%m%d')}.html",
                        mime="text/html"
                    )
                    
                    st.info("HTML 报告已准备好，点击上方按钮下载")
    
    with tab3:
        st.subheader("导出历史记录")
        
        st.info("""
        💡 **导出历史功能说明**：
        
        在实际应用中，系统会记录：
        - 每次导出的数据类型和时间
        - 导出文件的格式和大小
        - 导出操作的用户信息
        
        由于这是演示系统，导出历史功能暂不保存到数据库。
        """)
        
        sample_history = pd.DataFrame([
            {
                "导出时间": "2025-05-03 14:30:25",
                "数据类型": "历史日数据",
                "格式": "Excel",
                "记录数": 2190,
                "文件大小": "156 KB",
                "状态": "✅ 成功"
            },
            {
                "导出时间": "2025-05-03 10:15:33",
                "数据类型": "实时监测数据 + 极端事件",
                "格式": "CSV",
                "记录数": 168,
                "文件大小": "28 KB",
                "状态": "✅ 成功"
            },
            {
                "导出时间": "2025-05-02 16:45:10",
                "数据类型": "月度汇总数据",
                "格式": "Excel",
                "记录数": 72,
                "文件大小": "12 KB",
                "状态": "✅ 成功"
            }
        ])
        
        st.subheader("示例导出历史 (演示数据)")
        st.dataframe(sample_history, hide_index=True, use_container_width=True)


def main():
    st.markdown('<h1 class="main-header">🌧️ 降雨量气象数据可视化分析系统</h1>', unsafe_allow_html=True)
    
    config = sidebar_config()
    
    data_gen = get_data_generator()
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 📊 功能导航")
    
    page = st.sidebar.radio(
        "选择功能模块",
        [
            "📊 实时降雨量监测",
            "📈 历史降雨量统计",
            "🌍 区域降雨量对比",
            "🔮 降雨趋势预测",
            "⚠️ 极端降雨预警",
            "📤 数据导出与报表"
        ],
        index=0
    )
    
    if page == "📊 实时降雨量监测":
        render_real_time_monitoring(config, data_gen)
    elif page == "📈 历史降雨量统计":
        render_historical_statistics(config, data_gen)
    elif page == "🌍 区域降雨量对比":
        render_region_comparison(config, data_gen)
    elif page == "🔮 降雨趋势预测":
        render_trend_prediction(config, data_gen)
    elif page == "⚠️ 极端降雨预警":
        render_extreme_warning(config, data_gen)
    elif page == "📤 数据导出与报表":
        render_data_export(config, data_gen)
    
    st.sidebar.markdown("---")
    st.sidebar.markdown("### ℹ️ 关于系统")
    st.sidebar.info("""
    **降雨量气象数据可视化分析系统**
    
    版本: 1.0.0
    技术栈: Python + Streamlit + Plotly
    
    本系统为演示系统，所有数据均为虚拟生成。
    """)


if __name__ == "__main__":
    main()