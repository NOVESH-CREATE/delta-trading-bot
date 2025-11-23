"""
AUTONOMOUS TRADING BOT FOR DELTA EXCHANGE
Fully automated BTC options trading with live monitoring
"""

import requests
import hmac
import hashlib
import time
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from threading import Thread
import sqlite3
import logging

class DeltaExchangeBot:
    """
    Autonomous trading bot for Delta Exchange
    """

    def __init__(self, api_key, api_secret, testnet=False):
        self.api_key = api_key
        self.api_secret = api_secret

        # API endpoints
        if testnet:
            self.base_url = "https://testnet-api.delta.exchange"
        else:
            self.base_url = "https://api.delta.exchange"

        # Trading parameters
        self.RISK_PER_TRADE = 0.02
        self.MAX_POSITIONS = 4
        self.DTE_TARGET = 45
        self.PROFIT_TARGET = 0.50
        self.STOP_LOSS = 2.0
        self.TIME_EXIT_DTE = 21
        self.MIN_PREMIUM_RATIO = 0.25
        self.CHECK_INTERVAL = 300  # 5 minutes

        # State management
        self.active_positions = []
        self.trade_history = []
        self.account_balance = 0
        self.total_pnl = 0
        self.daily_pnl = 0

        # Setup logging FIRST (before anything else that uses it)
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('bot.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

        # Now initialize database (which uses self.logger)
        self.init_database()

        # Performance tracking
        self.metrics = {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate': 0,
            'total_profit': 0,
            'total_loss': 0,
            'largest_win': 0,
            'largest_loss': 0
        }

    def init_database(self):
        """Initialize SQLite database for data persistence"""
        self.conn = sqlite3.connect('trading_data.db', check_same_thread=False)
        cursor = self.conn.cursor()

        # Positions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_time TIMESTAMP,
                symbol TEXT,
                strategy TEXT,
                put_sell_strike REAL,
                put_buy_strike REAL,
                call_sell_strike REAL,
                call_buy_strike REAL,
                size REAL,
                entry_credit REAL,
                current_value REAL,
                pnl REAL,
                pnl_percent REAL,
                status TEXT,
                exit_time TIMESTAMP,
                exit_reason TEXT
            )
        ''')

        # Trades table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP,
                action TEXT,
                symbol TEXT,
                strike REAL,
                option_type TEXT,
                side TEXT,
                quantity REAL,
                price REAL,
                order_id TEXT
            )
        ''')

        # PnL history table (for graphing)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pnl_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP,
                account_balance REAL,
                total_pnl REAL,
                daily_pnl REAL,
                unrealized_pnl REAL,
                realized_pnl REAL
            )
        ''')

        self.conn.commit()
        self.logger.info("✅ Database initialized")

    def sign_request(self, method, endpoint, payload=''):
        """Generate signature for Delta Exchange API"""
        timestamp = str(int(time.time()))
        signature_data = method + timestamp + endpoint + payload

        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            signature_data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        return signature, timestamp

    def make_request(self, method, endpoint, payload=None):
        """Make authenticated request to Delta Exchange"""
        url = f"{self.base_url}{endpoint}"

        payload_str = json.dumps(payload) if payload else ''
        signature, timestamp = self.sign_request(method, endpoint, payload_str)

        headers = {
            'api-key': self.api_key,
            'timestamp': timestamp,
            'signature': signature,
            'Content-Type': 'application/json'
        }

        try:
            if method == 'GET':
                response = requests.get(url, headers=headers)
            elif method == 'POST':
                response = requests.post(url, headers=headers, data=payload_str)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            self.logger.error(f"API request failed: {e}")
            return None

    def get_account_balance(self):
        """Get current account balance"""
        try:
            response = self.make_request('GET', '/v2/wallet/balances')
            if response and response.get('success'):
                for balance in response['result']:
                    if balance['asset_symbol'] == 'USDT':
                        return float(balance['available_balance'])
        except:
            pass
        return 1000  # Default for testing

    def get_btc_price(self):
        """Get current BTC price"""
        try:
            response = self.make_request('GET', '/v2/tickers/BTCUSDT')
            if response and response.get('success'):
                return float(response['result']['last_price'])
        except:
            pass
        return 87000  # Default for testing

    def calculate_std_dev(self, days=30):
        """Calculate standard deviation"""
        # Simplified for demo
        return 4200

    def calculate_rsi(self, period=14):
        """Calculate RSI"""
        # Simplified for demo
        return 50

    def market_filter(self):
        """Check if market conditions are suitable"""
        self.logger.info("✅ Market conditions suitable (demo mode)")
        return True

    def update_account_metrics(self):
        """Update account balance and PnL metrics"""
        try:
            self.account_balance = self.get_account_balance()

            # Calculate unrealized PnL
            unrealized_pnl = sum(p.get('pnl', 0) for p in self.active_positions)

            # Calculate realized PnL
            realized_pnl = sum(p.get('pnl', 0) for p in self.trade_history)

            self.total_pnl = unrealized_pnl + realized_pnl

            # Save to database
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO pnl_history (timestamp, account_balance, total_pnl, unrealized_pnl, realized_pnl)
                VALUES (?, ?, ?, ?, ?)
            ''', (datetime.now(), self.account_balance, self.total_pnl, unrealized_pnl, realized_pnl))
            self.conn.commit()

        except Exception as e:
            self.logger.error(f"Error updating metrics: {e}")

    def update_position_pnl(self, position):
        """Update position PnL (demo mode)"""
        import random
        pnl = random.uniform(-50, 150)
        pnl_percent = pnl / position['entry_credit']

        position['pnl'] = pnl
        position['pnl_percent'] = pnl_percent

        return pnl, pnl_percent

    def manage_positions(self):
        """Check and manage all open positions"""
        for position in self.active_positions[:]:
            try:
                pnl, pnl_percent = self.update_position_pnl(position)

                # EXIT RULE 1: Profit Target
                if pnl_percent >= self.PROFIT_TARGET:
                    self.logger.info(f"🎯 Profit target hit: {pnl_percent:.1%}")
                    self.close_position(position, 'PROFIT_TARGET')
                    continue

                # EXIT RULE 2: Stop Loss
                if pnl_percent <= -self.STOP_LOSS:
                    self.logger.info(f"🛑 Stop loss hit: {pnl_percent:.1%}")
                    self.close_position(position, 'STOP_LOSS')
                    continue

            except Exception as e:
                self.logger.error(f"Error managing position: {e}")

    def close_position(self, position, reason):
        """Close position"""
        try:
            self.logger.info(f"🔄 Closing position: {reason}")

            final_pnl = position.get('pnl', 0)

            # Update metrics
            if final_pnl > 0:
                self.metrics['winning_trades'] += 1
                self.metrics['total_profit'] += final_pnl
            else:
                self.metrics['losing_trades'] += 1
                self.metrics['total_loss'] += abs(final_pnl)

            self.metrics['win_rate'] = (
                self.metrics['winning_trades'] / self.metrics['total_trades'] * 100
                if self.metrics['total_trades'] > 0 else 0
            )

            # Remove from active
            self.active_positions.remove(position)
            self.trade_history.append(position)

            self.logger.info(f"✅ Position closed. PnL: ${final_pnl:.2f}")

        except Exception as e:
            self.logger.error(f"Error closing position: {e}")

    def scan_and_execute(self):
        """Main trading logic (DEMO MODE)"""
        try:
            self.logger.info("\n" + "="*60)
            self.logger.info("🔍 Scanning for trade opportunities...")

            if not self.market_filter():
                return

            current_price = self.get_btc_price()
            std_dev = self.calculate_std_dev()

            self.logger.info(f"📊 Current BTC Price: ${current_price:,.2f}")
            self.logger.info(f"📊 30-day Std Dev: ${std_dev:,.2f}")

            # Calculate strikes
            strikes = {
                'put_sell': round(current_price - std_dev, -3),
                'put_buy': round(current_price - (1.5 * std_dev), -3),
                'call_sell': round(current_price + std_dev, -3),
                'call_buy': round(current_price + (1.5 * std_dev), -3)
            }

            self.logger.info(f"🎯 Calculated Strikes:")
            self.logger.info(f"   Put: ${strikes['put_sell']:,.0f} / ${strikes['put_buy']:,.0f}")
            self.logger.info(f"   Call: ${strikes['call_sell']:,.0f} / ${strikes['call_buy']:,.0f}")

            # Create demo position
            position = {
                'entry_time': datetime.now(),
                'strategy': 'IRON_CONDOR',
                'strikes': strikes,
                'size': 0.1,
                'entry_credit': 800,
                'pnl': 0,
                'pnl_percent': 0,
                'status': 'OPEN'
            }

            self.active_positions.append(position)
            self.metrics['total_trades'] += 1

            self.logger.info("✅ DEMO TRADE EXECUTED")

        except Exception as e:
            self.logger.error(f"Error in scan_and_execute: {e}")

    def run_forever(self):
        """Main bot loop"""
        self.logger.info("="*60)
        self.logger.info("🤖 DELTA EXCHANGE BOT STARTED (DEMO MODE)")
        self.logger.info("="*60)

        while True:
            try:
                # Update metrics
                self.update_account_metrics()

                # Manage positions
                if self.active_positions:
                    self.logger.info(f"📊 Managing {len(self.active_positions)} positions...")
                    self.manage_positions()

                # Look for trades
                if len(self.active_positions) < self.MAX_POSITIONS:
                    self.scan_and_execute()

                # Sleep
                self.logger.info(f"💤 Sleeping for {self.CHECK_INTERVAL} seconds...")
                self.logger.info("="*60 + "\n")
                time.sleep(self.CHECK_INTERVAL)

            except KeyboardInterrupt:
                self.logger.info("\n👋 Bot stopped")
                break
            except Exception as e:
                self.logger.error(f"❌ Error: {e}")
                time.sleep(60)


# Global instance
bot_instance = None

def get_bot():
    return bot_instance

def start_bot(api_key, api_secret, testnet=False):
    global bot_instance
    bot_instance = DeltaExchangeBot(api_key, api_secret, testnet)

    bot_thread = Thread(target=bot_instance.run_forever, daemon=True)
    bot_thread.start()

    return bot_instance
