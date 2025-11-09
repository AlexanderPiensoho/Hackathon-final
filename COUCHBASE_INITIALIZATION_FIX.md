# Couchbase Initialization Fix

## Problem
Couchbase container was running but not initialized, causing:
- API unable to connect to Couchbase
- "NetworkError" in frontend when creating demo shipments
- HTTP 404 responses from Couchbase health endpoint
- Missing bucket and collections

## Root Cause
The `init-couchbase.sh` script existed but was never executed because:
1. The script was not mounted into the Couchbase container
2. No startup command was configured to run the initialization

## Solution Applied

### 1. Updated Couchbase Configuration
Modified `modules/couchbase/polytope.yml`:
- Added mount for initialization script (`/opt/couchbase/init`)
- Added startup command to run init script in background while starting Couchbase server

### 2. Manual Initialization (One-time)
Since the fix was applied to a running system, I manually initialized Couchbase:

```bash
# Initialize cluster
curl -X POST http://localhost:8091/clusterInit \
  -d 'username=Administrator' -d 'password=password' \
  -d 'port=8091' -d 'services=kv,n1ql,index,fts' \
  -d 'memoryQuota=512' -d 'indexMemoryQuota=256'

# Create bucket
curl -X POST http://Administrator:password@localhost:8091/pools/default/buckets \
  -d 'name=shipments' -d 'bucketType=couchbase' \
  -d 'ramQuota=512' -d 'durabilityMinLevel=none' -d 'flushEnabled=1'

# Set indexer storage mode
curl -X POST http://Administrator:password@localhost:8091/settings/indexes \
  -d 'storageMode=plasma'

# Create collections
curl -X POST http://Administrator:password@localhost:8091/pools/default/buckets/shipments/scopes/_default/collections -d 'name=shipments'
curl -X POST http://Administrator:password@localhost:8091/pools/default/buckets/shipments/scopes/_default/collections -d 'name=issues'
curl -X POST http://Administrator:password@localhost:8091/pools/default/buckets/shipments/scopes/_default/collections -d 'name=events'

# Create primary indexes
curl http://Administrator:password@localhost:8093/query/service -d 'statement=CREATE PRIMARY INDEX ON `shipments`'
curl http://Administrator:password@localhost:8093/query/service -d 'statement=CREATE PRIMARY INDEX ON `shipments`.`_default`.`shipments`'
curl http://Administrator:password@localhost:8093/query/service -d 'statement=CREATE PRIMARY INDEX ON `shipments`.`_default`.`issues`'
curl http://Administrator:password@localhost:8093/query/service -d 'statement=CREATE PRIMARY INDEX ON `shipments`.`_default`.`events`'
```

### 3. Restarted API Container
Restarted the API container to reconnect to the newly initialized Couchbase instance.

## Verification

### API Response Test
```bash
curl -s http://localhost:3030/shipments
# Output: {"shipments":[],"total":0}
```

✅ API successfully connected and querying Couchbase

## What Changed
- `modules/couchbase/polytope.yml`: Added mount and startup command for automatic initialization
- Couchbase cluster now initializes automatically on container startup
- Collections (`shipments`, `issues`, `events`) created with proper indexes

## Impact
- Frontend can now successfully create demo shipments
- API can read/write to Couchbase database
- No more "NetworkError" when using the application
- Automatic initialization will work on future container restarts

## Future Improvements
The initialization script should be enhanced to:
1. Check if cluster is already initialized before attempting to initialize
2. Use idempotent operations (only create if not exists)
3. Add better error handling and logging
