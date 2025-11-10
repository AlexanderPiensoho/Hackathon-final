"""
Couchbase repository layer for shipments, issues, and events.
"""

import os
import time
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from couchbase.cluster import Cluster
from couchbase.auth import PasswordAuthenticator
from couchbase.options import ClusterOptions, ClusterTimeoutOptions
from couchbase.exceptions import DocumentNotFoundException

from backend.models.shipment import Shipment, SupplierInfo, DestinationInfo, TimelineEvent
from backend.models.issue import Issue, ResolutionOption
from backend.models.event import Event
from backend.utils.log import get_logger

logger = get_logger(__name__)


def wait_for_couchbase_ready(host: str, username: str, password: str, max_retries: int = 10, retry_delay: int = 2) -> bool:
    """
    Wait for Couchbase to be ready by checking the REST API health endpoint.
    
    Args:
        host: Couchbase hostname (without protocol or port)
        username: Admin username
        password: Admin password
        max_retries: Maximum number of retry attempts
        retry_delay: Base delay between retries in seconds
        
    Returns:
        True if Couchbase is ready, False otherwise
    """
    rest_url = f"http://{host}:8091/pools/default"
    
    for attempt in range(max_retries):
        try:
            logger.info(f"Checking Couchbase health at {rest_url} (attempt {attempt + 1}/{max_retries})")
            response = requests.get(rest_url, auth=(username, password), timeout=5)
            
            if response.status_code == 200:
                logger.info("Couchbase is ready and responding")
                return True
            else:
                logger.warning(f"Couchbase returned status {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            logger.warning(f"Couchbase health check failed: {e}")
        
        if attempt < max_retries - 1:
            wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
            logger.info(f"Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)
    
    logger.error(f"Couchbase not ready after {max_retries} attempts")
    return False


class CouchbaseConnection:
    """Singleton class for managing Couchbase connection."""
    
    _instance = None
    _cluster = None
    _bucket = None
    _collections = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(CouchbaseConnection, cls).__new__(cls)
        return cls._instance
    
    def initialize(self):
        """Initialize Couchbase connection and collections with retry logic."""
        if self._cluster is not None:
            logger.info("Couchbase connection already initialized")
            return
        
        # Get connection details from environment variables
        host = os.getenv("COUCHBASE_HOST", "localhost")
        bucket_name = os.getenv("COUCHBASE_BUCKET", "shipments")
        username = os.getenv("COUCHBASE_USERNAME", "Administrator")
        password = os.getenv("COUCHBASE_PASSWORD", "password")
        
        # First, wait for Couchbase to be ready via REST API health check
        logger.info("Waiting for Couchbase to be ready...")
        if not wait_for_couchbase_ready(host, username, password, max_retries=10, retry_delay=2):
            raise ConnectionError("Couchbase is not ready after health checks")
        
        # Retry configuration for SDK connection
        max_retries = 5
        retry_delay = 2  # seconds
        
        for attempt in range(max_retries):
            try:
                # Configure timeouts - increase for container environments
                timeout_options = ClusterTimeoutOptions(
                    kv_timeout=timedelta(seconds=10),
                    connect_timeout=timedelta(seconds=20),
                    query_timeout=timedelta(seconds=30)
                )
                
                # Connect to cluster
                auth = PasswordAuthenticator(username, password)
                options = ClusterOptions(auth, timeout_options=timeout_options)
                connection_string = f"couchbase://{host}"
                
                logger.info(f"Connecting to Couchbase at {connection_string} (attempt {attempt + 1}/{max_retries})")
                self._cluster = Cluster(connection_string, options)
                
                # Wait for cluster to be ready
                self._cluster.wait_until_ready(timedelta(seconds=10))
                
                # Get bucket
                self._bucket = self._cluster.bucket(bucket_name)
                
                # Get collections
                scope = self._bucket.default_scope()
                self._collections = {
                    "shipments": scope.collection("shipments"),
                    "issues": scope.collection("issues"),
                    "events": scope.collection("events"),
                }
                
                logger.info("Couchbase connection initialized successfully")
                return  # Success!
                
            except Exception as e:
                logger.warning(f"Couchbase connection attempt {attempt + 1}/{max_retries} failed: {e}")
                
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)  # Exponential backoff
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Failed to initialize Couchbase connection after {max_retries} attempts")
                    raise
    
    def get_collection(self, name: str):
        """Get a collection by name."""
        if self._cluster is None:
            self.initialize()
        return self._collections.get(name)
    
    def close(self):
        """Close the Couchbase connection."""
        if self._cluster is not None:
            self._cluster.close()
            self._cluster = None
            self._bucket = None
            self._collections = {}
            logger.info("Couchbase connection closed")


# Global connection instance
_connection = CouchbaseConnection()


def get_connection() -> CouchbaseConnection:
    """Get the global Couchbase connection instance."""
    if _connection._cluster is None:
        _connection.initialize()
    return _connection


class ShipmentRepository:
    """Repository for managing shipments in Couchbase."""
    
    def __init__(self):
        self.collection = get_connection().get_collection("shipments")
    
    def _to_dict(self, shipment: Shipment) -> Dict[str, Any]:
        """Convert Shipment model to dictionary for Couchbase storage."""
        data = shipment.model_dump(mode='json')
        # Convert UUID to string for JSON storage
        if data.get('id'):
            data['id'] = str(data['id'])
        return data
    
    def _from_dict(self, data: Dict[str, Any]) -> Shipment:
        """Convert dictionary from Couchbase to Shipment model."""
        # Convert string ID back to UUID
        if isinstance(data.get('id'), str):
            data['id'] = UUID(data['id'])
        return Shipment.model_validate(data)
    
    def create_shipment(self, shipment: Shipment) -> Shipment:
        """Create a new shipment."""
        # Generate ID if not provided
        if shipment.id is None:
            shipment.id = uuid4()
        
        # Set created_at if not provided
        if shipment.created_at is None:
            shipment.created_at = datetime.utcnow()
        
        doc_id = str(shipment.id)
        data = self._to_dict(shipment)
        
        try:
            self.collection.insert(doc_id, data)
            logger.info(f"Created shipment: {doc_id}")
            return shipment
        except Exception as e:
            logger.error(f"Failed to create shipment {doc_id}: {e}")
            raise
    
    def get_shipment(self, id: str) -> Optional[Shipment]:
        """Get a shipment by ID."""
        try:
            result = self.collection.get(id)
            data = result.content_as[dict]
            return self._from_dict(data)
        except DocumentNotFoundException:
            logger.warning(f"Shipment not found: {id}")
            return None
        except Exception as e:
            logger.error(f"Failed to get shipment {id}: {e}")
            raise
    
    def list_shipments(self, filters: dict = None) -> List[Shipment]:
        """List shipments with optional filters."""
        try:
            # Build N1QL query
            bucket_name = os.getenv("COUCHBASE_BUCKET", "shipments")
            query = f"SELECT shipments.* FROM `{bucket_name}`.`_default`.`shipments`"
            
            params = {}
            conditions = []
            
            if filters:
                if 'status' in filters:
                    conditions.append("shipments.status = $status")
                    params['status'] = filters['status']
                
                if 'customs_status' in filters:
                    conditions.append("shipments.customs_status = $customs_status")
                    params['customs_status'] = filters['customs_status']
                
                if 'has_issues' in filters:
                    conditions.append("shipments.has_issues = $has_issues")
                    params['has_issues'] = filters['has_issues']
                
                if 'tracking_number' in filters:
                    conditions.append("shipments.tracking_number = $tracking_number")
                    params['tracking_number'] = filters['tracking_number']
            
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            
            query += " ORDER BY shipments.created_at DESC"
            
            # Execute query
            cluster = get_connection()._cluster
            result = cluster.query(query, **params)
            
            shipments = []
            for row in result:
                # The query returns the document directly, not nested
                shipments.append(self._from_dict(row))
            
            logger.info(f"Listed {len(shipments)} shipments")
            return shipments
            
        except Exception as e:
            logger.error(f"Failed to list shipments: {e}")
            raise
    
    def update_shipment(self, id: str, updates: dict) -> Shipment:
        """Update a shipment."""
        try:
            # Get existing shipment
            result = self.collection.get(id)
            data = result.content_as[dict]
            
            # Convert datetime objects in updates to ISO format strings
            serialized_updates = {}
            for key, value in updates.items():
                if isinstance(value, datetime):
                    serialized_updates[key] = value.isoformat()
                elif isinstance(value, UUID):
                    serialized_updates[key] = str(value)
                else:
                    serialized_updates[key] = value
            
            # Apply updates
            data.update(serialized_updates)
            
            # Replace document
            self.collection.replace(id, data)
            
            logger.info(f"Updated shipment: {id}")
            return self._from_dict(data)
            
        except DocumentNotFoundException:
            logger.error(f"Shipment not found for update: {id}")
            raise
        except Exception as e:
            logger.error(f"Failed to update shipment {id}: {e}")
            raise


class IssueRepository:
    """Repository for managing issues in Couchbase."""
    
    def __init__(self):
        self.collection = get_connection().get_collection("issues")
    
    def _to_dict(self, issue: Issue) -> Dict[str, Any]:
        """Convert Issue model to dictionary for Couchbase storage."""
        data = issue.model_dump(mode='json')
        # Convert UUIDs to strings for JSON storage
        if data.get('id'):
            data['id'] = str(data['id'])
        if data.get('shipment_id'):
            data['shipment_id'] = str(data['shipment_id'])
        return data
    
    def _from_dict(self, data: Dict[str, Any]) -> Issue:
        """Convert dictionary from Couchbase to Issue model."""
        # Convert string IDs back to UUID
        if isinstance(data.get('id'), str):
            data['id'] = UUID(data['id'])
        if isinstance(data.get('shipment_id'), str):
            data['shipment_id'] = UUID(data['shipment_id'])
        return Issue.model_validate(data)
    
    def create_issue(self, issue: Issue) -> Issue:
        """Create a new issue."""
        # Generate ID if not provided
        if issue.id is None:
            issue.id = uuid4()
        
        # Set created_at if not provided
        if issue.created_at is None:
            issue.created_at = datetime.utcnow()
        
        doc_id = str(issue.id)
        data = self._to_dict(issue)
        
        try:
            self.collection.insert(doc_id, data)
            logger.info(f"Created issue: {doc_id}")
            return issue
        except Exception as e:
            logger.error(f"Failed to create issue {doc_id}: {e}")
            raise
    
    def get_issue(self, id: str) -> Optional[Issue]:
        """Get an issue by ID."""
        try:
            result = self.collection.get(id)
            data = result.content_as[dict]
            return self._from_dict(data)
        except DocumentNotFoundException:
            logger.warning(f"Issue not found: {id}")
            return None
        except Exception as e:
            logger.error(f"Failed to get issue {id}: {e}")
            raise
    
    def list_issues(self) -> List[Issue]:
        """List all issues."""
        try:
            # Build N1QL query
            bucket_name = os.getenv("COUCHBASE_BUCKET", "shipments")
            query = f"SELECT issues.* FROM `{bucket_name}`.`_default`.`issues` ORDER BY issues.created_at DESC"
            
            # Execute query
            cluster = get_connection()._cluster
            result = cluster.query(query)
            
            issues = []
            for row in result:
                # The query returns the document directly, not nested
                issues.append(self._from_dict(row))
            
            logger.info(f"Listed {len(issues)} issues")
            return issues
            
        except Exception as e:
            logger.error(f"Failed to list issues: {e}")
            raise
    
    def resolve_issue(self, id: str, selected_option: str) -> Issue:
        """Resolve an issue with a selected option."""
        try:
            # Get existing issue
            result = self.collection.get(id)
            data = result.content_as[dict]
            
            # Update issue status and selected option
            data['status'] = 'resolved'
            data['selected_option'] = selected_option
            data['resolved_at'] = datetime.utcnow().isoformat()
            
            # Replace document
            self.collection.replace(id, data)
            
            logger.info(f"Resolved issue: {id} with option: {selected_option}")
            return self._from_dict(data)
            
        except DocumentNotFoundException:
            logger.error(f"Issue not found for resolution: {id}")
            raise
        except Exception as e:
            logger.error(f"Failed to resolve issue {id}: {e}")
            raise


class EventRepository:
    """Repository for managing events in Couchbase."""
    
    def __init__(self):
        self.collection = get_connection().get_collection("events")
    
    def _to_dict(self, event: Event) -> Dict[str, Any]:
        """Convert Event model to dictionary for Couchbase storage."""
        data = event.model_dump(mode='json')
        # Convert UUIDs to strings for JSON storage
        if data.get('id'):
            data['id'] = str(data['id'])
        if data.get('shipment_id'):
            data['shipment_id'] = str(data['shipment_id'])
        return data
    
    def _from_dict(self, data: Dict[str, Any]) -> Event:
        """Convert dictionary from Couchbase to Event model."""
        # Convert string IDs back to UUID
        if isinstance(data.get('id'), str):
            data['id'] = UUID(data['id'])
        if isinstance(data.get('shipment_id'), str):
            data['shipment_id'] = UUID(data['shipment_id'])
        return Event.model_validate(data)
    
    def create_event(self, event: Event) -> Event:
        """Create a new event."""
        # Generate ID if not provided
        if event.id is None:
            event.id = uuid4()
        
        # Set timestamp if not provided
        if event.timestamp is None:
            event.timestamp = datetime.utcnow()
        
        doc_id = str(event.id)
        data = self._to_dict(event)
        
        try:
            self.collection.insert(doc_id, data)
            logger.info(f"Created event: {doc_id}")
            return event
        except Exception as e:
            logger.error(f"Failed to create event {doc_id}: {e}")
            raise
    
    def get_events_by_shipment(self, shipment_id: str) -> List[Event]:
        """Get all events for a specific shipment."""
        try:
            # Build N1QL query
            bucket_name = os.getenv("COUCHBASE_BUCKET", "shipments")
            query = f"""
                SELECT events.* 
                FROM `{bucket_name}`.`_default`.`events` 
                WHERE events.shipment_id = $shipment_id 
                ORDER BY events.timestamp DESC
            """
            
            # Execute query
            cluster = get_connection()._cluster
            result = cluster.query(query, shipment_id=shipment_id)
            
            events = []
            for row in result:
                # The query returns the document directly, not nested
                events.append(self._from_dict(row))
            
            logger.info(f"Retrieved {len(events)} events for shipment: {shipment_id}")
            return events
            
        except Exception as e:
            logger.error(f"Failed to get events for shipment {shipment_id}: {e}")
            raise
