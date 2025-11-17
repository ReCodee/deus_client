#!/usr/bin/env python3
"""
Version Monitor - Continuously checks for version updates and triggers deployments.
"""

import os
import time
import json
import logging
import subprocess
import requests
from typing import List, Dict, Any
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class VersionMonitor:
    """Monitor version changes and trigger deployments."""
    
    def __init__(self):
        """Initialize the version monitor."""
        self.base_url = os.getenv('BASE_URL', 'http://localhost:8000')
        self.check_interval = int(os.getenv('CHECK_INTERVAL_MINUTES', '10')) * 60
        self.versions_file = 'versions.json'
        self.docker_compose_dummy = 'docker-compose.dummy.yml'
        self.docker_compose_output = 'docker-compose.yml'
        self.network_name = os.getenv('NETWORK_NAME', 'app-network')
        self.running = True
        
        logger.info(f"Initialized VersionMonitor")
        logger.info(f"Base URL: {self.base_url}")
        logger.info(f"Check interval: {self.check_interval} seconds")
        logger.info(f"Docker network: {self.network_name}")
    
    def load_stored_versions(self) -> List[Dict[str, str]]:
        """Load versions from the local JSON file."""
        try:
            if not os.path.exists(self.versions_file):
                logger.warning(f"{self.versions_file} not found, creating empty file")
                self.save_versions([])
                return []
            
            with open(self.versions_file, 'r') as f:
                versions = json.load(f)
            
            logger.info(f"Loaded {len(versions)} stored versions")
            return versions
        
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing {self.versions_file}: {e}")
            return []
        except Exception as e:
            logger.error(f"Error loading versions: {e}")
            return []
    
    def save_versions(self, versions: List[Dict[str, str]]):
        """Save versions to the local JSON file."""
        try:
            with open(self.versions_file, 'w') as f:
                json.dump(versions, f, indent=2)
            logger.info(f"Saved {len(versions)} versions to {self.versions_file}")
        except Exception as e:
            logger.error(f"Error saving versions: {e}")
    
    def fetch_versions_from_api(self) -> List[Dict[str, str]]:
        """Fetch current versions from the API."""
        url = f"{self.base_url}/get-latest-versions"
        
        try:
            logger.info(f"Fetching versions from {url}")
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            versions = response.json()
            logger.info(f"Fetched {len(versions)} versions from API")
            return versions
        
        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching versions from {url}")
            return []
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching versions: {e}")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing API response: {e}")
            return []
    
    def compare_version(self, version1: str, version2: str) -> int:
        """
        Compare two version strings.
        Returns: 1 if version1 > version2, -1 if version1 < version2, 0 if equal
        """
        try:
            # Remove 'v' prefix if present
            v1_clean = version1.lstrip('v').lstrip('V')
            v2_clean = version2.lstrip('v').lstrip('V')
            
            # Split versions by dots and compare each part
            v1_parts = [int(x) for x in v1_clean.split('.')]
            v2_parts = [int(x) for x in v2_clean.split('.')]
            
            # Pad shorter version with zeros
            max_len = max(len(v1_parts), len(v2_parts))
            v1_parts += [0] * (max_len - len(v1_parts))
            v2_parts += [0] * (max_len - len(v2_parts))
            
            # Compare each part
            for v1, v2 in zip(v1_parts, v2_parts):
                if v1 > v2:
                    return 1
                elif v1 < v2:
                    return -1
            
            return 0
        
        except (ValueError, AttributeError) as e:
            logger.warning(f"Error comparing versions '{version1}' and '{version2}': {e}")
            # Fallback to string comparison
            if version1 > version2:
                return 1
            elif version1 < version2:
                return -1
            return 0
    
    def check_for_updates(self, stored: List[Dict[str, str]], fetched: List[Dict[str, str]]) -> bool:
        """
        Compare fetched versions with stored versions.
        Returns True if any version is higher in fetched data.
        """
        updates_found = False
        updated_images = []
        
        # Create a lookup dict for stored versions
        stored_dict = {item['image_name']: item for item in stored}
        
        for fetched_item in fetched:
            image_name = fetched_item.get('image_name')
            fetched_version = fetched_item.get('version')
            
            if not image_name or not fetched_version:
                logger.warning(f"Invalid data format: {fetched_item}")
                continue
            
            # Check if we have this image stored
            if image_name in stored_dict:
                stored_version = stored_dict[image_name].get('version')
                
                # Compare versions
                comparison = self.compare_version(fetched_version, stored_version)
                
                if comparison > 0:
                    logger.info(f"Update detected for {image_name}: {stored_version} -> {fetched_version}")
                    updates_found = True
                    updated_images.append({
                        'image_name': image_name,
                        'old_version': stored_version,
                        'new_version': fetched_version,
                        'full_name': fetched_item.get('full_name', '')
                    })
                elif comparison < 0:
                    logger.warning(f"Fetched version is older for {image_name}: {fetched_version} < {stored_version}")
                else:
                    logger.debug(f"No change for {image_name}: {stored_version}")
            else:
                logger.info(f"New image detected: {image_name} (version {fetched_version})")
                updates_found = True
                updated_images.append({
                    'image_name': image_name,
                    'old_version': 'none',
                    'new_version': fetched_version,
                    'full_name': fetched_item.get('full_name', '')
                })
        
        if updates_found:
            logger.info(f"Total updates found: {len(updated_images)}")
            for update in updated_images:
                logger.info(f"  - {update['image_name']}: {update['old_version']} -> {update['new_version']}")
        
        return updates_found
    
    def generate_docker_compose(self, versions: List[Dict[str, str]]) -> bool:
        """Generate docker-compose.yml from dummy template and version data."""
        try:
            # Check if dummy file exists
            if not os.path.exists(self.docker_compose_dummy):
                logger.error(f"Dummy compose file not found: {self.docker_compose_dummy}")
                return False
            
            # Read the dummy template
            with open(self.docker_compose_dummy, 'r') as f:
                dummy_content = f.read()
            
            logger.info(f"Read dummy template from {self.docker_compose_dummy}")
            
            # Create a mapping of image_name to full_name
            image_map = {v['image_name']: v['full_name'] for v in versions if 'image_name' in v and 'full_name' in v}
            
            # Replace placeholders in the dummy content
            compose_content = dummy_content
            for image_name, full_name in image_map.items():
                placeholder = f"${{{image_name}}}"
                count = compose_content.count(placeholder)
                if count > 0:
                    compose_content = compose_content.replace(placeholder, full_name)
                    logger.info(f"Replaced {count} occurrence(s) of '{placeholder}' with '{full_name}'")
                else:
                    logger.warning(f"Placeholder '{placeholder}' not found in dummy file")
            
            # Write the generated docker-compose.yml
            with open(self.docker_compose_output, 'w') as f:
                f.write(compose_content)
            
            logger.info(f"Generated {self.docker_compose_output} successfully")
            return True
        
        except Exception as e:
            logger.error(f"Error generating docker-compose file: {e}", exc_info=True)
            return False
    
    def docker_login(self) -> bool:
        """Authenticate with container registry using token from API."""
        try:
            # Fetch token from API
            token_url = f"{self.base_url}/get-token"
            logger.info(f"Fetching registry token from {token_url}")
            
            response = requests.get(token_url, timeout=30)
            response.raise_for_status()
            
            token_data = response.json()
            oauth_token = token_data.get('token') or token_data.get('oauth_token')
            
            if not oauth_token:
                logger.error("No token found in API response")
                return False
            
            logger.info("Token fetched successfully, logging into registry...")
            
            # Login to docker registry by passing token via stdin
            login_process = subprocess.Popen(
                ['sudo', 'docker', 'login', '-u', 'oauth2accesstoken', '--password-stdin', 'https://asia-south1-docker.pkg.dev'],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            stdout, stderr = login_process.communicate(input=oauth_token + '\n', timeout=30)
            
            if login_process.returncode == 0:
                logger.info("Docker registry login successful")
                if stdout:
                    logger.info(f"  {stdout.strip()}")
                return True
            else:
                logger.error(f"Docker login failed with return code {login_process.returncode}")
                if stderr:
                    logger.error(f"Error: {stderr.strip()}")
                return False
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching token from API: {e}")
            return False
        except subprocess.TimeoutExpired:
            logger.error("Docker login command timed out")
            return False
        except Exception as e:
            logger.error(f"Error during docker login: {e}", exc_info=True)
            return False
    
    def docker_compose_down(self) -> bool:
        """Stop and remove all containers defined in docker-compose.yml."""
        try:
            logger.info("Running docker compose down...")
            
            result = subprocess.run(
                ['sudo', 'docker', 'compose', 'down'],
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode == 0:
                logger.info("Docker Compose down successful")
                if result.stdout:
                    for line in result.stdout.strip().split('\n'):
                        if line:
                            logger.info(f"  {line}")
                return True
            else:
                logger.warning(f"Docker Compose down returned code {result.returncode}")
                if result.stderr:
                    logger.warning(f"  {result.stderr.strip()}")
                # Continue anyway as services might not be running
                return True
        
        except subprocess.TimeoutExpired:
            logger.error("Docker Compose down command timed out")
            return False
        except Exception as e:
            logger.error(f"Error running docker compose down: {e}", exc_info=True)
            return False
    
    def run_docker_compose(self) -> bool:
        """Run docker-compose up to deploy services."""
        try:
            # Stop existing services first
            if not self.docker_compose_down():
                logger.error("Docker compose down failed. Aborting deployment.")
                return False
            
            # Login to registry
            if not self.docker_login():
                logger.error("Docker registry login failed. Aborting deployment.")
                return False
            
            logger.info("Running docker compose up -d with sudo...")
            
            result = subprocess.run(
                ['sudo', 'docker', 'compose', 'up', '-d'],
                capture_output=True,
                text=True,
                timeout=300
            )
            
            if result.returncode == 0:
                logger.info("Docker Compose deployment successful")
                if result.stdout:
                    for line in result.stdout.strip().split('\n'):
                        logger.info(f"  {line}")
                return True
            else:
                logger.error(f"Docker Compose failed with return code {result.returncode}")
                if result.stderr:
                    logger.error(f"Error: {result.stderr.strip()}")
                return False
        
        except subprocess.TimeoutExpired:
            logger.error("Docker Compose command timed out")
            return False
        except FileNotFoundError:
            logger.error("docker-compose command not found. Is Docker Compose installed?")
            return False
        except Exception as e:
            logger.error(f"Error running docker-compose: {e}", exc_info=True)
            return False
    
    def trigger_deployment(self, new_versions: List[Dict[str, str]]):
        """
        Trigger deployment with the new versions.
        This function will be called when version updates are detected.
        """
        logger.info("=" * 60)
        logger.info("TRIGGERING DEPLOYMENT")
        logger.info("=" * 60)
        
        # Log the new versions being deployed
        logger.info(f"Deploying {len(new_versions)} images:")
        for version in new_versions:
            logger.info(f"  - {version.get('image_name')}: {version.get('version')} ({version.get('full_name')})")
        
        # Step 1: Generate docker-compose.yml from dummy template
        logger.info("Step 1: Generating docker-compose.yml from template...")
        if not self.generate_docker_compose(new_versions):
            logger.error("Failed to generate docker-compose.yml. Aborting deployment.")
            logger.info("=" * 60)
            return
        
        # Step 2: Run docker-compose up
        logger.info("Step 2: Running docker-compose up...")
        if not self.run_docker_compose():
            logger.error("Failed to run docker-compose. Deployment incomplete.")
            logger.info("=" * 60)
            return
        
        # Step 3: Save the new versions after successful deployment
        logger.info("Step 3: Saving new versions...")
        self.save_versions(new_versions)
        
        logger.info("Deployment completed successfully!")
        logger.info("=" * 60)
    
    def check_cycle(self):
        """Perform one check cycle."""
        logger.info(f"=== Check cycle started at {datetime.now()} ===")
        
        # Load stored versions
        stored_versions = self.load_stored_versions()
        
        # Fetch current versions from API
        fetched_versions = self.fetch_versions_from_api()
        
        if not fetched_versions:
            logger.warning("No versions fetched from API, skipping this cycle")
            return
        
        # If no stored versions, this is first run - just save and continue
        if not stored_versions:
            logger.info("First run detected, saving initial versions")
            self.save_versions(fetched_versions)
            return
        
        # Check for updates
        updates_found = self.check_for_updates(stored_versions, fetched_versions)
        
        # Trigger deployment if updates found
        if updates_found:
            self.trigger_deployment(fetched_versions)
        else:
            logger.info("No updates detected")
        
        logger.info(f"=== Check cycle completed ===")
    
    def run(self):
        """Main loop - continuously check for version updates."""
        logger.info("Starting Version Monitor")
        logger.info(f"Will check every {self.check_interval / 60} minutes")
        
        try:
            while self.running:
                try:
                    self.check_cycle()
                except Exception as e:
                    logger.error(f"Error in check cycle: {e}", exc_info=True)
                
                logger.info(f"Sleeping for {self.check_interval / 60} minutes...")
                time.sleep(self.check_interval)
        
        except KeyboardInterrupt:
            logger.info("Received shutdown signal (Ctrl+C)")
            self.stop()
    
    def stop(self):
        """Stop the monitor."""
        logger.info("Stopping Version Monitor")
        self.running = False


def main():
    """Main entry point."""
    monitor = VersionMonitor()
    monitor.run()


if __name__ == '__main__':
    main()
