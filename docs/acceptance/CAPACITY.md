# Local capacity observations

The measurements below are from disposable test stacks on one Linux x86-64 Docker host. Docker Engine 28.0.4 and Compose 2.34.0 reported 12 CPUs, 33,246,834,688 bytes of host memory, cgroup v2 and the overlay2 storage driver. The workspace filesystem had about 33.7 GiB free when sampled after the runs.

## Packaged server and PostgreSQL

The two runs used the restricted-role server profile, an isolated database and a separate empty restoration target. Each ran 16 concurrent clients, 24 duplicate writes, 24 distinct writes and 96 authenticated list reads. Each yielded 25 durable Tasks and 25 creation events. Percentiles use the observed nearest rank in each batch and exclude model waiting because the workload makes no provider calls.

| Metric | Source `01a2495` | Source `d8e25a2` |
|---|---:|---:|
| Duplicate POST p95 | 4,734.9 ms | 3,106.9 ms |
| Distinct POST p95 | 3,873.3 ms | 3,904.7 ms |
| Authenticated GET p95 | 4,441.2 ms | 6,167.8 ms |
| Quiesced backup | 19.56 s | 18.12 s |
| Restore into empty database and workspace | 10.52 s | 10.27 s |
| Restored startup and smoke | 44.85 s | 37.24 s |

[First recovery run and image identities](m8-private-recovery.md) · [Second recovery run and image identities](m8-native-recovery.md)

## Team browser

Production Web build `7904942c617abfce2a055f48d89d61832ab0da9c` ran with intercepted synthetic data in Chromium 151.0.7922.34 at 1440 × 900. Each case cleared and disabled the browser cache. On graph and roster fixtures, opening one Agent's readiness made one scoped GET. Collapsed cards made zero readiness requests. Closing the disclosure removed the result.

| Fixture | CPU slowdown | Largest Contentful Paint | Worst observed interaction |
|---|---:|---:|---:|
| 80 Agent graph | 1× | 264 ms | 56 ms |
| 500 Agent roster | 1× | 204 ms | 40 ms |
| 80 Agent graph | 4× | 564 ms | 192 ms |
| 500 Agent roster | 4× | 612 ms | 104 ms |

The 1× browser report SHA-256 is `f0cdbd6be33010f169200c6a639ef84c04abc11e8433df438c1d5fc7e7a1fb7d`. The 4× report SHA-256 is `e65fe9892cc82cb2b8e838ea185186b4f455d4269ff001b51865101b7f18f190`. Both reports met the harness’s local ceilings of 2,500 ms for paint and 200 ms for the observed interaction.

```sh
python3.12 scripts/smoke_private_server.py --confirm DISPOSABLE_LOCAL --isolated-roles --capacity \
  --report .local/capacity-server.json
python scripts/smoke_ux1_performance_browser.py --base-url http://127.0.0.1:4173 \
  --workspace-id 12345678-1234-4123-8123-123456789abc --chrome /path/to/chromium \
  --server-mode preview --cpu-rate 4 --report .local/capacity-browser.json
```

QA-08 remains in progress. A supported-host envelope still needs CPU and memory consumption during useful work, queue and model-wait decomposition, concurrency across Workspaces, near-full disk and large artifact conditions, and an agreed recovery threshold. The browser numbers are local observations from two fixture pages.
