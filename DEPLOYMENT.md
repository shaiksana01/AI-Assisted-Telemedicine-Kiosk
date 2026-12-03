# AWS Cloud Deployment Architecture & Runbook
## AI-Assisted Telemedicine Kiosk (PRJ_281)

> [!IMPORTANT]
> **Deployment Status**: Academic prototype architecture. This guide provides the complete, exact production blueprint for deployment to Amazon Web Services (AWS). This architecture is ready to deploy, but has not yet been executed in your AWS account. Do not claim cloud deployment in project documentation until you run these steps.

---

## 1. High-Level AWS Architecture

```
                       [ Rural Kiosk / Web Browser ]
                                     │
                                     │ HTTPS (Port 443) / WSS (WebSockets)
                                     ▼
                      [ AWS Application Load Balancer ]
                        ├── TLS Certificate (AWS ACM)
                        └── HTTP to HTTPS Redirection
                                     │
                     ┌───────────────┴───────────────┐
                     ▼                               ▼
       [ EC2 Instance 1 (Target Group) ]   [ EC2 Instance 2 (HA Optional) ]
       ├── Docker: Flask App (:5000)       └── Docker: Flask App (:5000)
       ├── Local coturn (STUN/TURN)
       └── Faster-Whisper CPU Fallback
                     │                               │
                     └───────────────┬───────────────┘
                                     │ SQLAlchemy (Port 3306)
                                     ▼
                     [ Amazon RDS: MySQL 8.0 Multi-AZ ]
                        ├── Automated Daily Snapshots
                        └── KMS Encryption at Rest
                                     ▲
                                     │ Secrets / Credentials
                     [ AWS Secrets Manager / Parameter Store ]
                        ├── OPENAI_API_KEY
                        ├── SECRET_KEY
                        └── DATABASE_URL
```

---

## 2. Infrastructure Prerequisites

1. **AWS Account** with administrative permissions.
2. **Domain Name** (e.g., `telemed.example.org`) with Route 53 or external DNS.
3. **AWS CLI** configured locally (`aws configure`).

---

## 3. Step-by-Step Deployment Procedure

### Step 3.1: Provision Amazon RDS for MySQL
1. Open the Amazon RDS console and click **Create database**.
2. Select **MySQL** (version 8.0.35 or newer).
3. Under **Templates**, select **Free tier** (or **Production** with Multi-AZ).
4. Configure DB details:
   - **DB instance identifier**: `telemed-db-prod`
   - **Master username**: `telemed_admin`
   - **Master password**: Use a strong 24-character random password.
   - **Instance class**: `db.t3.micro` (or `db.t3.small`).
   - **Storage**: 20 GiB General Purpose SSD (gp3).
5. In **Connectivity**:
   - Associate with your VPC.
   - Set **Public access** to **No**.
   - Create a new VPC Security Group named `rds-telemed-sg`.
   - Add inbound rule: **MySQL/Aurora (Port 3306)** allowing traffic *only* from the EC2 web security group (`ec2-telemed-sg`).
6. In **Additional configuration**:
   - **Initial database name**: `telemedicine_db`
   - Enable **Automated backups** (7 days retention).
   - Enable **Encryption** with AWS KMS.
7. Click **Create database** and note the RDS endpoint:
   ```
   telemed-db-prod.cxxxxxx.ap-south-1.rds.amazonaws.com
   ```

---

### Step 3.2: Store Secrets in AWS Secrets Manager
1. In the AWS Secrets Manager console, select **Store a new secret**.
2. Choose **Other type of secret** and add key-value pairs:
   - `DATABASE_URL`: `mysql+pymysql://telemed_admin:<YOUR_PASSWORD>@telemed-db-prod.cxxxxxx.ap-south-1.rds.amazonaws.com:3306/telemedicine_db`
   - `OPENAI_API_KEY`: `sk-proj-...`
   - `SECRET_KEY`: `<RANDOM_64_CHAR_HEX>`
   - `STUN_SERVER`: `stun:stun.l.google.com:19302`
3. Name the secret: `prod/telemedicine/kiosk`.

---

### Step 3.3: Provision Amazon EC2 Instance
1. Launch an EC2 instance:
   - **Name**: `telemedicine-kiosk-app`
   - **AMI**: Ubuntu Server 24.04 LTS (HVM), SSD Volume Type (x86_64 or ARM Graviton)
   - **Instance type**: `t3.medium` (minimum 2 vCPUs, 4 GiB RAM recommended for local faster-whisper CPU inference)
   - **Storage**: 30 GiB gp3 root volume
   - **Key pair**: Select or create your `.pem` key
2. Configure **Security Group** (`ec2-telemed-sg`):
   - Inbound SSH (Port 22) from your IP only
   - Inbound HTTP (Port 80) from `0.0.0.0/0`
   - Inbound HTTPS (Port 443) from `0.0.0.0/0`
   - Inbound UDP (Port 3478, 49152-65535) for WebRTC media relay (if hosting coturn)

---

### Step 3.4: Server Setup and Docker Deployment
SSH into the EC2 server:
```bash
ssh -i your-key.pem ubuntu@<EC2_PUBLIC_IP>
```

Install Docker and Docker Compose on Ubuntu:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y docker.io docker-compose git curl nginx certbot python3-certbot-nginx
sudo usermod -aG docker ubuntu
newgrp docker
```

Clone the repository:
```bash
git clone https://github.com/shaiksana01/AI-Assisted-Telemedicine-Kiosk.git
cd AI-Assisted-Telemedicine-Kiosk
```

Create production `.env` (fetch from AWS Secrets Manager or populate manually):
```bash
cat << 'EOF' > .env
FLASK_ENV=production
SECRET_KEY=generate-a-strong-random-key-here
PORT=5000
DATABASE_URL=mysql+pymysql://telemed_admin:your_password@telemed-db-prod.cxxxxxx.ap-south-1.rds.amazonaws.com:3306/telemedicine_db
OPENAI_API_KEY=your-rotated-openai-key-here
STUN_SERVER=stun:stun.l.google.com:19302
CORS_ORIGINS=*
EOF
```

Build and start the application container:
```bash
docker build -t telemedicine-kiosk:latest .
docker run -d \
  --name telemedicine_app \
  --restart unless-stopped \
  --env-file .env \
  -p 127.0.0.1:5000:5000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/assets/audio_cache:/app/assets/audio_cache \
  telemedicine-kiosk:latest
```

Verify the container is healthy:
```bash
curl http://127.0.0.1:5000/api/health
```

---

### Step 3.5: Configure Nginx Reverse Proxy with SSL (HTTPS)
Configure Nginx at `/etc/nginx/sites-available/telemed`:
```nginx
server {
    server_name telemed.yourdomain.com;

    client_max_body_size 16M;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebRTC signaling streaming
    location /api/webrtc/ {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

Enable site and obtain Let's Encrypt certificate:
```bash
sudo ln -s /etc/nginx/sites-available/telemed /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d telemed.yourdomain.com --non-interactive --agree-tos -m your-email@domain.com
```

---

## 4. WebRTC STUN / TURN Relay Setup (Optional for Strict NATs)
For rural networks with restrictive symmetric NATs or mobile cellular kiosks, run a self-hosted coturn server:
```bash
sudo apt install -y coturn
sudo nano /etc/turnserver.conf
```
Configuration snippet:
```
listening-port=3478
fingerprint
lt-cred-mech
use-auth-secret
static-auth-secret=your_strong_turn_secret
realm=telemed.yourdomain.com
min-port=49152
max-port=65535
```
Update `.env`:
```
TURN_SERVER=turn:telemed.yourdomain.com:3478
TURN_USERNAME=telemed_turn
TURN_PASSWORD=your_strong_turn_secret
```

---

## 5. Production Health & Maintenance Checklist

| Check | Command / URL | Target Outcome |
|---|---|---|
| Web Health Check | `GET https://telemed.yourdomain.com/api/health` | `HTTP 200 {"status": "healthy"}` |
| Speech Engine Status | `GET https://telemed.yourdomain.com/api/speech/status` | `HTTP 200 {"configured": true}` |
| Database Connection | Verify logs: `docker logs telemedicine_app` | Zero DB connection errors |
| Timing Export | `python scripts/export_timing.py` | CSV generated without error |
| SSL Grade | [SSL Labs Test](https://www.ssllabs.com/ssltest/) | Grade A or A+ |
