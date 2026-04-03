"""
src/pages/home.py
The Unified Dashboard (TradingView Engine Edition).
UPDATED: Swapped Plotly for dash_tvlwc.
"""

import logging

import dash
import dash_bootstrap_components as dbc
import pandas as pd

logger = logging.getLogger(__name__)
from dash import Input, Output, State, callback, dash_table, dcc, html

from src.components import charts
from src.core.data_provider import DataProvider
from src.core.engine import StrategyEngine
from src.strategies.breakout import SwingZoneDetector, generate_breakout_signals
from src.strategies.ma_cross import generate_ma_signals

dash.register_page(__name__, path="/")

# --- SETTINGS DRAWER ---
settings_content = html.Div(
    [
        html.H5("Configuration", className="mb-3"),
        dbc.Card(
            [
                dbc.CardHeader("Data Feed", className="small fw-bold"),
                dbc.CardBody(
                    [
                        dbc.Label("Symbol", className="small"),
                        dbc.Input(id="home-symbol", value="USDJPY", size="sm", className="mb-2"),
                        dbc.Select(
                            id="home-tf",
                            value="1 hour",
                            size="sm",
                            className="mb-2",
                            options=[
                                {"label": "5 Mins", "value": "5 mins"},
                                {"label": "15 Mins", "value": "15 mins"},
                                {"label": "1 Hour", "value": "1 hour"},
                                {"label": "4 Hours", "value": "4 hours"},
                            ],
                        ),
                        dbc.Button("FETCH DATA", id="home-fetch-btn", color="primary", size="sm", className="w-100"),
                    ]
                ),
            ],
            className="mb-3 border-secondary",
        ),
        dbc.Card(
            [
                dbc.CardHeader("Overlays", className="small fw-bold"),
                dbc.CardBody(
                    [
                        dbc.Checklist(
                            id="show-ma", options=[{"label": "SMA", "value": "ON"}], value=["ON"], switch=True
                        ),
                        dbc.Row(
                            [
                                dbc.Col(dbc.Input(id="ma1", type="number", value=20, size="sm"), width=4),
                                dbc.Col(dbc.Input(id="ma2", type="number", value=50, size="sm"), width=4),
                                dbc.Col(dbc.Input(id="ma3", type="number", value=200, size="sm"), width=4),
                            ],
                            className="g-1 mb-2",
                        ),
                        dbc.Checklist(
                            id="show-zones", options=[{"label": "Swing Zones", "value": "ON"}], value=[], switch=True
                        ),
                        dcc.Slider(id="zone-sensitivity", min=0.1, max=1.0, step=0.1, value=0.5, className="p-0 mb-2"),
                        dbc.Label("Sup/Res Offset %", className="small"),
                        dcc.Slider(id="sup-offset", min=-0.5, max=0.5, step=0.05, value=0.0, className="p-0"),
                        dcc.Slider(id="res-offset", min=-0.5, max=0.5, step=0.05, value=0.0, className="p-0"),
                    ]
                ),
            ],
            className="border-secondary",
        ),
    ]
)

# --- STRATEGY LAB ---
strategy_lab_content = dbc.Card(
    [
        dbc.CardHeader("Strategy Lab", className="fw-bold small bg-dark border-secondary"),
        dbc.CardBody(
            [
                dbc.Row(
                    [
                        dbc.Col(
                            [
                                dbc.Select(
                                    id="bt-strat",
                                    value="MA",
                                    options=[
                                        {"label": "MA Crossover", "value": "MA"},
                                        {"label": "Breakout", "value": "BREAKOUT"},
                                    ],
                                    size="sm",
                                    className="mb-2",
                                ),
                                dbc.Row(
                                    [
                                        dbc.Col(
                                            [
                                                dbc.Label("TP %", className="small"),
                                                dbc.Input(id="bt-tp", value=1.0, type="number", step=0.1, size="sm"),
                                            ],
                                            width=6,
                                        ),
                                        dbc.Col(
                                            [
                                                dbc.Label("SL %", className="small"),
                                                dbc.Input(id="bt-sl", value=0.5, type="number", step=0.1, size="sm"),
                                            ],
                                            width=6,
                                        ),
                                    ],
                                    className="mb-2",
                                ),
                                dbc.Button(
                                    "RUN BACKTEST", id="bt-run-btn", color="success", size="sm", className="w-100"
                                ),
                            ],
                            width=2,
                            className="border-end border-secondary",
                        ),
                        dbc.Col(
                            [html.Div(id="bt-metrics", children=[html.H4("-", className="text-muted")])],
                            width=3,
                            className="border-end border-secondary text-center",
                        ),
                        dbc.Col(
                            [html.Div(id="bt-table-container", style={"height": "150px", "overflowY": "auto"})], width=7
                        ),
                    ]
                )
            ],
            className="p-2",
        ),
    ],
    className="border-secondary mt-3",
)

# --- MAIN LAYOUT ---
layout = dbc.Container(
    [
        dcc.Store(id="backtest-results-store"),
        dbc.Offcanvas(settings_content, id="settings-drawer", title="Settings", is_open=False),
        dbc.Row(
            [
                dbc.Col(
                    [
                        dbc.Row(
                            [
                                dbc.Col(
                                    dbc.Button(
                                        "⚙️ Config", id="open-settings", color="secondary", outline=True, size="sm"
                                    ),
                                    width="auto",
                                ),
                                dbc.Col(
                                    html.H5("ATRA TERMINAL (Pro Engine)", className="text-white ms-2 mb-0"),
                                    width="auto",
                                ),
                            ],
                            className="mb-2 align-items-center",
                        ),
                        # --- THE NEW TRADINGVIEW CHART CONTAINER ---
                        dbc.Card(
                            [
                                dbc.CardBody(
                                    # This Div will be populated by the callback with a Tvlwc component
                                    html.Div(id="chart-container", style={"height": "70vh"}),
                                    className="p-0",
                                )
                            ],
                            className="border-secondary",
                        ),
                        strategy_lab_content,
                    ]
                )
            ]
        ),
    ],
    fluid=True,
    className="py-3",
)

# --- CALLBACKS ---


@callback(Output("settings-drawer", "is_open"), Input("open-settings", "n_clicks"), State("settings-drawer", "is_open"))
def toggle_settings(n1, is_open):
    return not is_open if n1 else is_open


# 1. RUN BACKTEST
@callback(
    [
        Output("backtest-results-store", "data"),
        Output("bt-metrics", "children"),
        Output("bt-table-container", "children"),
    ],
    Input("bt-run-btn", "n_clicks"),
    [State("session-data-store", "data"), State("bt-strat", "value"), State("bt-tp", "value"), State("bt-sl", "value")],
)
def run_backtest(n, session_data, strat_mode, tp, sl):
    if not n or not session_data:
        return dash.no_update, dash.no_update, dash.no_update

    df = pd.read_json(session_data, orient="split")
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)

    strat_func = generate_ma_signals if strat_mode == "MA" else generate_breakout_signals
    params = {"tp": [float(tp)], "sl": [float(sl)], "fast_ma": 20, "slow_ma": 50, "lookback": 20}

    res, _ = StrategyEngine(df).run_optimization(strat_func, params)

    metrics = [
        html.H3(f"{res['total_return']:.2f}%", className="text-success" if res["total_return"] > 0 else "text-danger"),
        html.Small(f"Profit: ${res['total_profit_usd']:.2f} | Trades: {res['total_trades']}"),
    ]

    t_df = pd.DataFrame(res["trades"])
    table = (
        dash_table.DataTable(
            data=t_df.to_dict("records"),
            columns=[{"name": i, "id": i} for i in ["Entry Time", "Type", "Entry Price", "Exit Price", "PnL"]],
            style_header={"backgroundColor": "#303030", "color": "white"},
            style_data={"backgroundColor": "#222", "color": "white"},
            style_cell={"fontSize": "12px"},
            page_size=5,
        )
        if not t_df.empty
        else "No trades."
    )
    return res["trades"], metrics, table


# 2. UPDATE CHART (Generates TVLWC Component)
@callback(
    [Output("chart-container", "children"), Output("session-data-store", "data")],
    [
        Input("home-fetch-btn", "n_clicks"),
        Input("show-ma", "value"),
        Input("ma1", "value"),
        Input("ma2", "value"),
        Input("ma3", "value"),
        Input("show-zones", "value"),
        Input("zone-sensitivity", "value"),
        Input("sup-offset", "value"),
        Input("res-offset", "value"),
        Input("backtest-results-store", "data"),
    ],
    [State("home-symbol", "value"), State("home-tf", "value"), State("session-data-store", "data")],
)
def update_chart(n, show_ma, m1, m2, m3, show_zones, sens, sup_off, res_off, bt_trades, sym, tf, session_data):
    ctx = dash.callback_context
    if not ctx.triggered:
        return dash.no_update, dash.no_update
    trigger = ctx.triggered[0]["prop_id"].split(".")[0]

    df = None
    if trigger == "home-fetch-btn":
        df = DataProvider().fetch_data(sym, tf)
    elif session_data:
        try:
            df = pd.read_json(session_data, orient="split")
            df.index = pd.to_datetime(df.index)
        except (ValueError, TypeError, KeyError) as e:
            logger.warning("Failed to parse session data: %s", e)

    if df is None:
        return charts.create_main_chart(None, "No Data", ""), dash.no_update

    # Overlays
    ma_list = [int(x) for x in [m1, m2, m3] if x and str(x).isdigit()] if "ON" in show_ma else []
    sr_levels = []
    if "ON" in show_zones:
        win = int(33 - (sens * 30))
        sr_levels = SwingZoneDetector(df, min_swing_size=win).get_chart_lines()

    # Generate the PRO Chart Component
    tv_chart = charts.create_main_chart(
        df, sym, tf, ma_periods=ma_list, sr_levels=sr_levels, trades=bt_trades, sup_offset=sup_off, res_offset=res_off
    )

    return tv_chart, df.to_json(date_format="iso", orient="split")
