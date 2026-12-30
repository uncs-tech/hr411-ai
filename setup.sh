#!/bin/bash
# hr411.ai Deploy Script
# Run on EC2: bash deploy.sh
set -e

echo "=== hr411.ai Deploy ==="

APP_DIR="/opt/hr411-ai"
REPO="https://github.com/uncs-tech/hr411-ai.git"

# 1. Clone or pull
if [ -d "$APP_DIR" ]; then
    echo "Updating existing install..."
    cd "$APP_DIR"
    git pull origin main
else
    echo "Cloning repo..."
    sudo git clone "$REPO" "$APP_DIR"
    sudo chown -R uncs:uncs "$APP_DIR"
    cd "$APP_DIR"
fi

# 2. Python venv
if [ ! -d ".venv" ]; then
    echo "Creating Python venv..."
    python3 -m venv .venv
fi

echo "Installing dependencies..."
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

# 3. .env file
if [ ! -f ".env" ]; then
    echo ""
    echo "=== Creating .env ==="
    echo "Pulling ANTHROPIC_API_KEY from AWS Secrets Manager..."

    ANTHROPIC_KEY=$(python3 -c "
import boto3, json
client = boto3.client('secretsmanager', region_name='us-east-2')
secret = json.loads(client.get_secret_value(SecretId='uncs-ai/config')['SecretString'])
print(secret.get('ANTHROPIC_API_KEY', ''))
" 2>/dev/null || echo "")

    cat > .env << ENVEOF
# hr411.ai Environment
ANTHROPIC_API_KEY=${ANTHROPIC_KEY}

# Supabase
SUPABASE_URL=https://dhbgqbnuaribmkwtwjru.supabase.co
SUPABASE_SERVICE_KEY=
SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImRoYmdxYm51YXJpYm1rd3R3anJ1Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTg2NDU2MzAsImV4cCI6MjExNDIyMTYzMH0.tXAqJ44UZEX2w2VKwUIaJ5ZbQk6YVGaJUVpjOdM45gw

# Microsoft Entra ID (Azure AD) — same as uncs.ai
AZURE_CLIENT_ID=
AZURE_TENANT_ID=

# Session
HR411_SECRET_KEY=$(openssl rand -hex 32)
ENVEOF

    chmod 600 .env

    echo ""
    echo "!! IMPORTANT: You need to fill in these values in $APP_DIR/.env:"
    echo "   - SUPABASE_SERVICE_KEY (from Supabase dashboard > Settings > API > service_role key)"
    echo "   - AZURE_CLIENT_ID (from uncs.ai .env or Azure portal)"
    echo "   - AZURE_TENANT_ID (from uncs.ai .env or Azure portal)"
    echo ""
    echo "   Quick copy from uncs.ai:"
    echo "   grep -E 'AZURE_CLIENT_ID|AZURE_TENANT_ID' /opt/uncs-ai/.env"
    echo ""
fi

# 4. nginx
if [ ! -f "/etc/nginx/sites-available/hr411.ai" ]; then
    echo "Setting up nginx..."
    sudo cp nginx/hr411.conf /etc/nginx/sites-available/hr411.ai
    sudo ln -sf /etc/nginx/sites-available/hr411.ai /etc/nginx/sites-enabled/

    # Check if SSL cert exists, if not use a temp HTTP-only config
    if [ ! -f "/etc/letsencrypt/live/hr411.ai/fullchain.pem" ]; then
        echo "SSL cert not found. Creating HTTP-only config for now..."
        sudo tee /etc/nginx/sites-available/hr411.ai > /dev/null << 'NGINXEOF'
server {
    listen 80;
    server_name hr411.ai;

    proxy_buffering off;
    proxy_cache off;

    location / {
        proxy_pass http://127.0.0.1:8411;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_http_version 1.1;
        proxy_set_header Connection '';
        proxy_read_timeout 120s;
    }
}
NGINXEOF
        echo "Run 'sudo certbot --nginx -d hr411.ai' after DNS is pointed to this server."
    fi

    sudo nginx -t && sudo systemctl reload nginx
    echo "nginx configured."
else
    echo "nginx already configured."
fi

# 5. systemd service
if [ ! -f "/etc/systemd/system/hr411.service" ]; then
    echo "Setting up systemd service..."
    sudo cp hr411.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable hr411
fi

# 6. Start/restart
echo "Starting hr411 service..."
sudo systemctl restart hr411
sleep 2
sudo systemctl status hr411 --no-pager -l

echo ""
echo "=== Deploy complete ==="
echo "Service: sudo systemctl status hr411"
echo "Logs:    sudo journalctl -u hr411 -f"
echo "URL:     http://$(hostname -I | awk '{print $1}'):8411/api/health"
echo ""
echo "Remaining steps:"
echo "  1. Fill in .env values (SUPABASE_SERVICE_KEY, AZURE_CLIENT_ID, AZURE_TENANT_ID)"
echo "  2. Point hr411.ai DNS to this server"
echo "  3. Run: sudo certbot --nginx -d hr411.ai"
echo "  4. Restart: sudo systemctl restart hr411"
