# GPU Fleet Console

A reservation desk for GPU capacity across bare-metal and VM pools. Choose a pool, reserve GPUs for a workload, then release the allocation when it finishes. The inventory and usage counters update after each action. GPU-hours accumulate while an allocation is active and freeze when it is released.

Try reserving two GPUs in `mesa-a100`, then release the new allocation by ID. A request larger than the remaining capacity returns HTTP 409. The capacity check and insert run in one SQLite write transaction, so concurrent reservations can't overbook the pool.

Open [the captured dashboard](docs/run-preview.html) locally to view the dashboard with state recorded from an executed demo workflow. The preview is read-only.

![Live dashboard after a demo action](docs/dashboard.png)

## Run locally

Use Python 3.10 or newer. The dashboard uses HTML, CSS, and JavaScript. Python and SQLite handle the API and persistence. A fresh database loads sample data automatically.

```sh
python3 app.py --port 8080
```

Open [localhost:8080](http://127.0.0.1:8080). Use `--db path/to/demo.sqlite3` to run with a separate database.

## Data sources

The demo uses synthetic GPU pools and workload allocations seeded into SQLite on first run. Pool capacities and initial reservations are defined in [`core.py`](core.py). GPU-hours are calculated from the seeded and newly created allocations. No external datasets are required.

## Architecture

```mermaid
flowchart LR
  UI["Fleet dashboard"] --> API["Local JSON API"]
  API --> Capacity["Allocation and metering"]
  Capacity --> DB[("Pools and allocations")]
```

Physical provisioning, a Kubernetes operator, RBAC, and gRPC are outside this local simulation.

## How it works

When you reserve GPUs, the API checks how many units are free in the selected pool and records the allocation in the same SQLite write transaction. Concurrent requests therefore see capacity after earlier reservations have been applied. Releasing an allocation frees its GPUs and records the end time used to calculate GPU-hours.

## Test and benchmark

```sh
python3 -m unittest -v
python3 benchmark.py --requests 500 --workers 8
python3 benchmark.py --transport http --requests 500 --workers 8
```

The benchmark starts with a fresh temporary database and runs ten warmup iterations. An iteration measures this workload: allocate one gpu and release it (two http requests per iteration). The default transport feeds HTTP bytes into the same handler the server uses. Choose `--transport http` to include loopback socket and server-thread overhead.

The recorded run completed 500 iterations with 8 workers at 1401.2 iterations/s and 4.536 ms p95. See [the raw run](docs/benchmark.json) for environment and status counts. These results cover the local simulation and depend on the machine and transport.
