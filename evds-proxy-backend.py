"""
EVDS API Backend Proxy
Handles legacy SSL/TLS connections that browsers cannot support
Deploy to: Railway, Render, or Heroku
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import json
import ssl
import urllib3
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)  # Allow requests from any origin

class CustomHttpAdapter(requests.adapters.HTTPAdapter):
    """Transport adapter for legacy SSL support"""
    def __init__(self, ssl_context=None, **kwargs):
        self.ssl_context = ssl_context
        super().__init__(**kwargs)

    def init_poolmanager(self, connections, maxsize, block=False):
        self.poolmanager = urllib3.poolmanager.PoolManager(
            num_pools=connections, 
            maxsize=maxsize,
            block=block, 
            ssl_context=self.ssl_context
        )

class EVDSProxy:
    """EVDS API Proxy with Legacy SSL Support"""
    
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = 'https://evds2.tcmb.gov.tr/service/evds/'
        self._create_session()
    
    def _create_session(self):
        """Create session with legacy SSL support"""
        self.session = requests.Session()
        
        # Enable legacy SSL/TLS protocols
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        ctx.options |= 0x4  # OP_LEGACY_SERVER_CONNECT
        self.session.mount('https://', CustomHttpAdapter(ctx))
    
    def get_data(self, series_codes, start_date, end_date, formulas='', frequency='', aggregation=''):
        """Fetch data from EVDS API"""
        
        params = {
            'key': self.api_key,
            'type': 'json',
            'series': series_codes,
            'startDate': start_date,
            'endDate': end_date
        }
        
        if formulas:
            params['formulas'] = formulas
        if frequency:
            params['frequency'] = frequency
        if aggregation:
            params['aggregationTypes'] = aggregation
        
        try:
            response = self.session.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            return {
                'success': True,
                'data': data,
                'timestamp': datetime.now().isoformat()
            }
            
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
        finally:
            self.session.close()

# Initialize proxy (API key will come from environment variable in production)
evds_proxy = None

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'EVDS API Proxy',
        'version': '2.0',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/evds', methods=['GET'])
def get_evds_data():
    """
    Main endpoint for EVDS data
    
    Query Parameters:
    - api_key: EVDS API key
    - series: Series codes (comma or dash separated)
    - start_date: Start date (DD-MM-YYYY)
    - end_date: End date (DD-MM-YYYY)
    - formulas: Optional formulas
    - frequency: Optional frequency
    - aggregation: Optional aggregation types
    
    Example:
    /api/evds?api_key=XXX&series=TP.DK.USD.A-TP.DK.EUR.A&start_date=01-01-2025&end_date=08-02-2025
    """
    
    # Get parameters
    api_key = request.args.get('api_key')
    series = request.args.get('series')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    formulas = request.args.get('formulas', '')
    frequency = request.args.get('frequency', '')
    aggregation = request.args.get('aggregation', '')
    
    # Validate required parameters
    if not api_key:
        return jsonify({
            'success': False,
            'error': 'api_key parameter required'
        }), 400
    
    if not series:
        return jsonify({
            'success': False,
            'error': 'series parameter required'
        }), 400
    
    if not start_date:
        return jsonify({
            'success': False,
            'error': 'start_date parameter required (format: DD-MM-YYYY)'
        }), 400
    
    # Default end_date to today if not provided
    if not end_date:
        end_date = datetime.now().strftime('%d-%m-%Y')
    
    # Create proxy instance with provided API key
    proxy = EVDSProxy(api_key)
    
    # Fetch data
    result = proxy.get_data(
        series_codes=series,
        start_date=start_date,
        end_date=end_date,
        formulas=formulas,
        frequency=frequency,
        aggregation=aggregation
    )
    
    if result['success']:
        return jsonify(result), 200
    else:
        return jsonify(result), 500

@app.route('/api/evds/latest', methods=['GET'])
def get_latest_data():
    """
    Get latest data (last 30 days)
    
    Query Parameters:
    - api_key: EVDS API key
    - series: Series codes
    """
    
    api_key = request.args.get('api_key')
    series = request.args.get('series')
    
    if not api_key or not series:
        return jsonify({
            'success': False,
            'error': 'api_key and series parameters required'
        }), 400
    
    # Calculate dates
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    proxy = EVDSProxy(api_key)
    result = proxy.get_data(
        series_codes=series,
        start_date=start_date.strftime('%d-%m-%Y'),
        end_date=end_date.strftime('%d-%m-%Y')
    )
    
    if result['success']:
        return jsonify(result), 200
    else:
        return jsonify(result), 500

@app.route('/', methods=['GET'])
def index():
    """API documentation"""
    return jsonify({
        'service': 'EVDS API Proxy',
        'version': '2.0',
        'description': 'Backend proxy for EVDS API with legacy SSL support',
        'endpoints': {
            '/health': 'Health check',
            '/api/evds': 'Get EVDS data (requires api_key, series, start_date, end_date)',
            '/api/evds/latest': 'Get latest 30 days data (requires api_key, series)'
        },
        'example': '/api/evds?api_key=YOUR_KEY&series=TP.DK.USD.A&start_date=01-01-2025&end_date=08-02-2025',
        'github': 'https://github.com/yourusername/evds-proxy',
        'note': 'This proxy handles legacy SSL/TLS connections that browsers cannot support'
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
