#!/bin/bash
set -e

# Wait for Couchbase to be ready
echo "Waiting for Couchbase to be ready..."
until curl -s http://localhost:8091/ui/index.html > /dev/null; do
  echo "Waiting for Couchbase..."
  sleep 2
done

echo "Couchbase is ready. Initializing cluster..."

# Initialize the cluster (only if not already initialized)
curl -v -X POST http://localhost:8091/clusterInit \
  -d 'username=Administrator' \
  -d 'password=password' \
  -d 'port=8091' \
  -d 'services=kv,n1ql,index,fts' \
  -d 'memoryQuota=512' \
  -d 'indexMemoryQuota=256' \
  || echo "Cluster already initialized or error occurred"

echo "Waiting for cluster to be fully initialized..."
sleep 5

# Create bucket
echo "Creating shipments bucket..."
curl -v -X POST http://Administrator:password@localhost:8091/pools/default/buckets \
  -d 'name=shipments' \
  -d 'bucketType=couchbase' \
  -d 'ramQuota=512' \
  -d 'durabilityMinLevel=none' \
  -d 'flushEnabled=1' \
  || echo "Bucket may already exist"

echo "Waiting for bucket to be ready..."
sleep 10

# Set indexer storage mode
echo "Setting indexer storage mode..."
curl -v -X POST http://Administrator:password@localhost:8091/settings/indexes \
  -d 'storageMode=plasma' \
  || echo "Storage mode may already be set"

echo "Waiting for indexer to initialize..."
sleep 5

# Create primary index for N1QL queries
echo "Creating primary index..."
curl -v http://Administrator:password@localhost:8093/query/service \
  -d 'statement=CREATE PRIMARY INDEX ON `shipments`._default.shipments' \
  || echo "Primary index may already exist"

curl -v http://Administrator:password@localhost:8093/query/service \
  -d 'statement=CREATE PRIMARY INDEX ON `shipments`._default.issues' \
  || echo "Primary index may already exist"

curl -v http://Administrator:password@localhost:8093/query/service \
  -d 'statement=CREATE PRIMARY INDEX ON `shipments`._default.events' \
  || echo "Primary index may already exist"

echo "Couchbase initialization complete!"
echo "Web Console: http://localhost:8091"
echo "Username: Administrator"
echo "Password: password"
