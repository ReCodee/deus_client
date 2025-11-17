# Version Monitor

A forever-running Python script that monitors version updates via API and triggers deployments when new versions are detected.

## Features

- 🔄 **Forever Running**: Continuous monitoring with configurable intervals
- 🌐 **API Integration**: Fetches versions from `/get-versions` endpoint
- 📊 **Version Comparison**: Intelligent semantic version comparison
- 🚀 **Auto Deployment**: Triggers deployment when higher versions detected
- 💾 **State Persistence**: Stores versions in `versions.json`
- 📝 **Logging**: Comprehensive logging to file and console

## Setup

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your settings
```

3. **Set environment variables:**
```bash
# Required
BASE_URL=https://your-api-server.com

# Optional (default: 10 minutes)
CHECK_INTERVAL_MINUTES=10
```

## Usage

**Run the monitor:**
```bash
python monitor.py
```

**Run in background:**
```bash
nohup python monitor.py &
```

**Stop the monitor:**
Press `Ctrl+C` for graceful shutdown

## How It Works

1. **Every N minutes** (configured via `CHECK_INTERVAL_MINUTES`):
   - Fetches current versions from `{BASE_URL}/get-versions`
   - Loads stored versions from `versions.json`
   - Compares each image by `image_name`
   - Checks if new version number is higher

2. **When updates detected:**
   - Logs all version changes
   - Calls `trigger_deployment()` function with new versions array
   - Saves new versions to `versions.json`

3. **Version comparison:**
   - Semantic versioning: `2.1.5` > `2.1.4`
   - Handles different length versions: `1.0` vs `1.0.0`

## Data Format

Both API response and `versions.json` use the same format:

```json
[
  {
    "image_name": "api-service",
    "version": "1.0.0",
    "full_name": "myregistry/api-service:1.0.0"
  },
  {
    "image_name": "web-service",
    "version": "2.1.5",
    "full_name": "myregistry/web-service:2.1.5"
  }
]
```

## Deployment Function

The `trigger_deployment()` function is called when updates are detected. Customize it for your needs:

```python
def trigger_deployment(self, new_versions: List[Dict[str, str]]):
    # Option 1: Run shell script
    os.system('./deploy.sh')
    
    # Option 2: Kubernetes
    for version in new_versions:
        os.system(f"kubectl set image deployment/{version['image_name']} "
                  f"{version['image_name']}={version['full_name']}")
    
    # Option 3: Docker Compose
    for version in new_versions:
        os.system(f"docker pull {version['full_name']}")
        os.system(f"docker-compose up -d {version['image_name']}")
    
    # Option 4: Call deployment API
    requests.post(f"{self.base_url}/deploy", json=new_versions)
```

## Example Scenarios

### Scenario 1: New Version Available

**Stored (`versions.json`):**
```json
[{"image_name": "api-service", "version": "1.0.0", "full_name": "registry/api:1.0.0"}]
```

**API Returns:**
```json
[{"image_name": "api-service", "version": "1.1.0", "full_name": "registry/api:1.1.0"}]
```

**Result:** ✅ Deployment triggered with version `1.1.0`

### Scenario 2: No Changes

**Stored and API both return:**
```json
[{"image_name": "api-service", "version": "1.0.0", "full_name": "registry/api:1.0.0"}]
```

**Result:** ⏭️ No deployment, continues monitoring

### Scenario 3: Multiple Updates

**Stored:**
```json
[
  {"image_name": "api", "version": "1.0.0", "full_name": "registry/api:1.0.0"},
  {"image_name": "web", "version": "2.0.0", "full_name": "registry/web:2.0.0"}
]
```

**API Returns:**
```json
[
  {"image_name": "api", "version": "1.2.0", "full_name": "registry/api:1.2.0"},
  {"image_name": "web", "version": "2.1.0", "full_name": "registry/web:2.1.0"}
]
```

**Result:** ✅ Deployment triggered with both new versions

## Logging

Logs are written to:
- **Console** (stdout)
- **`monitor.log`** file

Log levels: INFO, WARNING, ERROR

## Troubleshooting

**Script not starting:**
- Check Python version (3.7+)
- Verify dependencies installed: `pip install -r requirements.txt`
- Check `.env` file exists and has `BASE_URL`

**No deployments triggering:**
- Check API endpoint is accessible
- Verify `versions.json` format matches API format
- Check logs in `monitor.log`
- Ensure version numbers are actually higher

**Deployment not working:**
- Implement your logic in `trigger_deployment()` function
- Check permissions for executing deployment commands
- Test deployment commands manually first

## Files

- `monitor.py` - Main monitoring script
- `versions.json` - Stores current deployed versions
- `.env` - Environment configuration (create from `.env.example`)
- `monitor.log` - Application logs
- `requirements.txt` - Python dependencies

## License

MIT
