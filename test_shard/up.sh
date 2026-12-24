#!/bin/sh
# Starts a F1R3FLY shard for this project's tests: one bootstrap node, three
# bonded validators, one deploy queue per validator, one read-only observer.
#
# It is separate from any other shard on the machine, including the one the
# first project (dort/if) runs: its own compose project, container names
# (test.*), Docker network (f1t3r-test), data volumes and host ports. The two
# must never share a network, because both use upstream's public development
# keys and would act as the same validators.
#
# The compose file, node configuration, genesis files and development keys are
# fetched from f1r3node-rust at the commit below into test_shard/upstream/,
# which git ignores. The node image is pinned by digest. Commit and digest are
# the ones the first project's shard runs.
#
# Host ports, on the loopback address only:
#   validator1's deploy queue: gRPC 41411, HTTP 41413
#   validator2's deploy queue: gRPC 41421, HTTP 41423
#   validator3's deploy queue: gRPC 41431, HTTP 41433
#   observer:                  gRPC 41451, HTTP 41453
#
# Usage:
#   test_shard/up.sh          start the shard and wait until every service is ready
#   test_shard/up.sh down     stop it and keep the chain data
#   test_shard/up.sh reset    stop it and delete the chain data

set -e

UPSTREAM_COMMIT=b622788b9b2068618e2a0ff495f9a97ad18c2d5a
export F1R3FLY_RUST_IMAGE=f1r3flyindustries/f1r3fly-rust@sha256:0339c31e86b78185ec68af5707f98f543306706103188e7ed38810c2ac7efa14
export BOOTSTRAP_HOST=test.bootstrap VALIDATOR1_HOST=test.validator1 VALIDATOR2_HOST=test.validator2 \
       VALIDATOR3_HOST=test.validator3 READONLY_HOST=test.readonly
NODES="boot validator1 validator2 validator3 readonly"
READY_DEADLINE_SECONDS=300

cd "$(dirname "$0")"

if [ ! -d upstream/.git ]; then
    git init -q upstream
    git -C upstream remote add origin https://github.com/F1R3FLY-io/f1r3node-rust.git
    git -C upstream sparse-checkout set docker
fi
if [ "$(git -C upstream rev-parse -q --verify HEAD)" != "$UPSTREAM_COMMIT" ]; then
    git -C upstream fetch -q --depth 1 --filter=blob:none origin "$UPSTREAM_COMMIT"
    git -C upstream checkout -q "$UPSTREAM_COMMIT"
fi

cd upstream/docker
[ -e .env ] || cp .env.example .env
compose="docker compose -p f1t3r-test -f shard.yml -f ../../test.yml"

case "$1" in
    down)  $compose down;    exit 0 ;;
    reset) $compose down -v; exit 0 ;;
esac

# Named services only: this leaves out upstream's Chroma, Prometheus and Grafana.
$compose up -d $NODES deploy-queue1 deploy-queue2 deploy-queue3

not_ready() {
    for node in $NODES; do
        $compose logs "$node" 2>&1 | grep -q "Making a transition to Running state" || echo "$node"
    done
    curl -fsS -o /dev/null http://127.0.0.1:41413/queue/status 2>/dev/null || echo deploy-queue1
    curl -fsS -o /dev/null http://127.0.0.1:41423/queue/status 2>/dev/null || echo deploy-queue2
    curl -fsS -o /dev/null http://127.0.0.1:41433/queue/status 2>/dev/null || echo deploy-queue3
    curl -fsS -o /dev/null http://127.0.0.1:41453/api/status   2>/dev/null || echo readonly-http
}

echo "Waiting for every service to be ready (genesis takes 1 to 3 minutes)..."
waited=0
while missing=$(not_ready) && [ -n "$missing" ]; do
    if [ "$waited" -ge "$READY_DEADLINE_SECONDS" ]; then
        echo "Not ready after ${READY_DEADLINE_SECONDS}s:" $missing >&2
        exit 1
    fi
    sleep 5
    waited=$((waited + 5))
done
echo "The test shard is ready."
