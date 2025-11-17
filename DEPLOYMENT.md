# Version Monitor - Docker Compose Deployment

Monitors API for version updates and automatically deploys using Docker Compose.

## How It Works

1. **Template System**: Uses `docker-compose.dummy.yml` as a template with placeholders like `${api-service}`
2. **Version Fetching**: Every N minutes, fetches versions from API
3. **Version Comparison**: Compares with stored `versions.json`
4. **Auto-Deployment**: When updates detected:
   - Generates `docker-compose.yml` from dummy template, replacing `${image_name}` with `full_name`
   - Runs `docker-compose up -d`
   - Saves new versions

## Setup

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your API URL
```

3. **Configure docker-compose.dummy.yml:**
```yaml
services:
  myservice:
    image: ${api-service}  # Placeholder matching image_name
    networks:
      - app-network
```

## File Structure

- `monitor.py` - Main monitoring script
- `versions.json` - Stores current deployed versions
- `docker-compose.dummy.yml` - Template with `${image_name}` placeholders
- `docker-compose.yml` - Generated file (auto-created)
- `.env` - Configuration

## Data Format

API should return and `versions.json` stores:
```json
[
  {
    "image_name": "api-service",
    "version": "1.0.0",
    "full_name": "myregistry/api-service:1.0.0"
  }
]
```

## Deployment Flow

1. Monitor detects `api-service` updated from `1.0.0` to `1.1.0`
2. Reads `docker-compose.dummy.yml`
3. Replaces `${api-service}` with `myregistry/api-service:1.1.0`
4. Writes `docker-compose.yml`
5. Runs `docker-compose up -d`
6. All services run on `app-network`

## Run

```bash
python monitor.py
```

## Example docker-compose.dummy.yml

```yaml
version: '3.8'

networks:
  app-network:
    driver: bridge

services:
  api:
    image: ${api-service}
    networks:
      - app-network
  
  web:
    image: ${web-service}
    networks:
      - app-network
```

When deployed with versions, becomes:

```yaml
version: '3.8'

networks:
  app-network:
    driver: bridge

services:
  api:
    image: myregistry/api-service:1.1.0
    networks:
      - app-network
  
  web:
    image: myregistry/web-service:2.0.0
    networks:
      - app-network
```

## Key Points

- ✅ All services on single network (`app-network`)
- ✅ Template-based approach with `docker-compose.dummy.yml`
- ✅ Placeholders use `${image_name}` format
- ✅ Automatic generation of `docker-compose.yml`
- ✅ Semantic version comparison
- ✅ Continuous monitoring
