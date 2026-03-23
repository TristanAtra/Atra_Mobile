"""
src/app.py
The Main Application Container.
Defines the global layout (Navbar) and loads pages dynamically.
"""

import dash
import dash_bootstrap_components as dbc
from dash import dcc, html

# Initialize the App with Multi-Page support
app = dash.Dash(__name__, use_pages=True, external_stylesheets=[dbc.themes.DARKLY], suppress_callback_exceptions=True)
server = app.server  # For future deployment (Gunicorn/AWS)

# --- GLOBAL NAVBAR ---
# This stays visible on every page
navbar = dbc.NavbarSimple(
    children=[
        dbc.NavItem(dbc.NavLink("Charts", href="/", active="exact")),
        dbc.NavItem(dbc.NavLink("Strategy Lab", href="/backtest", active="exact")),
        dbc.NavItem(dbc.NavLink("Settings", href="/settings", active="exact")),
    ],
    brand="ATRA TERMINAL",
    brand_href="/",
    color="dark",
    dark=True,
    className="border-bottom border-secondary mb-2",
)

# --- MAIN LAYOUT ---
app.layout = html.Div(
    [
        # 1. Global Store for User Data (Session-based)
        # This replaces "self.current_data" - data lives in the browser now!
        dcc.Store(id="session-data-store", storage_type="session"),
        dcc.Store(id="session-config-store", storage_type="session"),
        # 2. Navigation
        navbar,
        # 3. The Page Container
        # Dash automatically puts the content of home.py or backtest.py here
        dash.page_container,
    ],
    style={"minHeight": "100vh", "backgroundColor": "#121212"},
)

if __name__ == "__main__":
    app.run_server(debug=True, port=8050)
