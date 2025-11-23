"""
LIVE TRADING DASHBOARD
Real-time monitoring of trading bot
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
import time
import sqlite3
from delta_trading_bot import start_bot, get_bot

# Page config
st.set_page_config(
    page_title="Delta Trading Bot",
    page_icon="🤖",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .big-metric {
        font-size: 48px;
        font-weight: bold;
        padding: 20px;
        border-radius: 10px;
        text-align: center;
    }
    .positive { color: #00ff00; }
    .negative { color: #ff0000; }
</style>
""", unsafe_allow_html=True)

# Session state
if 'bot_started' not in st.session_state:
    st.session_state.bot_started = False

# Sidebar
with st.sidebar:
    st.title("🤖 Bot Control")

    if not st.session_state.bot_started:
        api_key = st.text_input("API Key", value="demo_key")
        api_secret = st.text_input("API Secret", value="demo_secret", type="password")

        if st.button("🚀 Start Bot"):
            with st.spinner("Starting bot..."):
                start_bot(api_key, api_secret, testnet=True)
                st.session_state.bot_started = True
                st.success("✅ Bot started!")
                time.sleep(2)
                st.rerun()
    else:
        st.success("✅ Bot Running")
        if st.button("🛑 Stop Bot"):
            st.session_state.bot_started = False
            st.rerun()

    st.divider()
    refresh_interval = st.slider("Refresh (sec)", 1, 30, 5)

# Main Dashboard
st.title("🤖 Delta Exchange Trading Bot")

if not st.session_state.bot_started:
    st.warning("⚠️ Start the bot from sidebar")
    st.stop()

bot = get_bot()
if not bot:
    st.error("Bot not found")
    st.stop()

# Connect to database
conn = sqlite3.connect('trading_data.db')

# Auto-refresh
placeholder = st.empty()

while True:
    with placeholder.container():

        # Top Metrics
        col1, col2, col3, col4, col5 = st.columns(5)

        with col1:
            st.markdown(f"""
            <div class="big-metric positive">
                ${bot.account_balance:,.2f}
            </div>
            <p style="text-align: center;">Balance</p>
            """, unsafe_allow_html=True)

        with col2:
            pnl_color = "positive" if bot.total_pnl >= 0 else "negative"
            st.markdown(f"""
            <div class="big-metric {pnl_color}">
                ${bot.total_pnl:,.2f}
            </div>
            <p style="text-align: center;">Total PnL</p>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown(f"""
            <div class="big-metric">
                {len(bot.active_positions)}
            </div>
            <p style="text-align: center;">Positions</p>
            """, unsafe_allow_html=True)

        with col4:
            st.markdown(f"""
            <div class="big-metric">
                {bot.metrics['win_rate']:.1f}%
            </div>
            <p style="text-align: center;">Win Rate</p>
            """, unsafe_allow_html=True)

        with col5:
            st.markdown(f"""
            <div class="big-metric">
                {bot.metrics['total_trades']}
            </div>
            <p style="text-align: center;">Trades</p>
            """, unsafe_allow_html=True)

        st.divider()

        # PnL Chart
        st.subheader("📈 PnL Performance")

        pnl_df = pd.read_sql_query(
            "SELECT * FROM pnl_history ORDER BY timestamp DESC LIMIT 100",
            conn
        )

        if not pnl_df.empty:
            pnl_df['timestamp'] = pd.to_datetime(pnl_df['timestamp'])

            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=pnl_df['timestamp'],
                y=pnl_df['total_pnl'],
                mode='lines',
                name='Total PnL',
                line=dict(color='#00ff00', width=3),
                fill='tozeroy'
            ))

            fig.update_layout(
                template='plotly_dark',
                height=400,
                xaxis_title='Time',
                yaxis_title='PnL ($)'
            )

            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Waiting for data...")

        st.divider()

        # Open Positions
        st.subheader("📊 Open Positions")

        if bot.active_positions:
            for i, pos in enumerate(bot.active_positions):
                bot.update_position_pnl(pos)

                pnl = pos.get('pnl', 0)
                pnl_pct = pos.get('pnl_percent', 0)
                pnl_icon = "🟢" if pnl >= 0 else "🔴"

                with st.expander(f"Position #{i + 1} {pnl_icon} ${pnl:.2f} ({pnl_pct * 100:.1f}%)"):
                    col1, col2 = st.columns(2)

                    with col1:
                        st.write("**Put Spread:**")
                        st.write(f"SELL ${pos['strikes']['put_sell']:,.0f} Put")
                        st.write(f"BUY ${pos['strikes']['put_buy']:,.0f} Put")

                    with col2:
                        st.write("**Call Spread:**")
                        st.write(f"SELL ${pos['strikes']['call_sell']:,.0f} Call")
                        st.write(f"BUY ${pos['strikes']['call_buy']:,.0f} Call")

                    st.write("---")
                    col1, col2, col3 = st.columns(3)
                    col1.metric("Entry Credit", f"${pos['entry_credit']:.2f}")
                    col2.metric("Size", f"{pos['size']} BTC")
                    col3.metric("Strategy", pos['strategy'])
        else:
            st.info("No open positions")

        st.divider()

        # Performance
        st.subheader("📊 Performance")

        col1, col2, col3 = st.columns(3)
        col1.metric("Total Trades", bot.metrics['total_trades'])
        col2.metric("Wins", bot.metrics['winning_trades'])
        col3.metric("Losses", bot.metrics['losing_trades'])

        st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

    time.sleep(refresh_interval)
    st.rerun()
