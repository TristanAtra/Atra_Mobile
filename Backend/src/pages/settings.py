"""
src/pages/settings.py
Configuration Page.
"""

import dash
import dash_bootstrap_components as dbc
from dash import html

from config import settings

dash.register_page(__name__, path="/settings")

layout = dbc.Container(
    [
        html.H3("System Settings", className="mt-4 mb-3 text-white"),
        dbc.Card(
            [
                dbc.CardHeader("Connection Status"),
                dbc.CardBody(
                    [
                        html.P([html.Strong("IBKR Host: "), f"{settings.IBKR_HOST}"]),
                        html.P([html.Strong("IBKR Port: "), f"{settings.IBKR_PORT}"]),
                        html.P([html.Strong("Historical data (OHLCV store): "), str(settings.HISTORICAL_DATA_DIR)]),
                        html.P(
                            [html.Strong("Legacy cache directory: "), str(settings.CACHE_DIR)],
                            className="text-muted small",
                        ),
                        dbc.Alert("System is running in Local Mode", color="info", className="mt-3"),
                    ]
                ),
            ],
            className="border-secondary mb-3",
        ),
    ],
    fluid=True,
)
