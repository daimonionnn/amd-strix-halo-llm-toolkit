# Ngram SSD A/B/A experiment

Evidence: `logs/experiments/ngram-aba/20261107T204851Z/`.

## Finding

The original 2.5-3.3% Samsung slowdown did not reproduce in the fresh A/B/A
sequence. Samsung was 0.13-0.39% faster than the mean of the two Kingston
controls for generation and 4K-128K prefill. This is a very small difference,
not a demonstrated practical advantage for either SSD in this workload.

The observations do not support sustained contention from sharing C: with
Windows as the explanation. During the Samsung leg, C: averaged 0.19% busy,
an average queue of 0.0024 and sampled read latency of 0.45 ms. C: was busier
during A1, when the ngram was on D:, but throughput remained similar.

Mean GPU clocks were 2630, 2631 and 2626 MHz across A1/B/A2; mean GPU
temperatures were 70.4, 71.7 and 71.8 C. These measurements do not identify
a specific clock/thermal cause for the earlier difference either.

Caching is a major limitation: A2 read only about 0.18 MiB physically from
the Kingston drive during measured requests, versus 180.77 MiB in A1, while
throughput stayed close. The test therefore describes this warm, repetitive
application workload. It cannot rule out subsecond stalls or differences
with a cold or more diverse ngram working set.

All 24 output texts per leg were identical to A1, as were request bodies and
resolved settings. The full sequence contains 63 measured requests and nine
excluded warmup/calibration requests. Samsung placement and the original
128K + MTP + vision profile were restored successfully.

Sequence: fresh Kingston, Samsung, fresh Kingston. Same binary, 128K + MTP + vision, three trials per workload, same 30-second post-load cooldown. Samsung placement was restored after completion.
All request bodies and resolved settings match across legs; prompt-cache reuse was zero. Windows file cache and Gufo's row cache remained active. No reboot, cache purge, power-profile change or background-service shutdown was performed.

## Median throughput

Rates are tokens/s. B is compared with the mean of the two A medians.

| Workload | A1 Kingston | B Samsung | A2 Kingston | B vs mean A | A2 vs A1 |
|---|---:|---:|---:|---:|---:|
| prose | 34.19 | 34.29 | 34.11 | +0.39% | -0.23% |
| code | 59.62 | 59.89 | 59.74 | +0.36% | +0.21% |
| slovak | 28.83 | 28.87 | 28.83 | +0.13% | +0.01% |
| prefill-0k | 134.01 | 133.13 | 129.22 | +1.15% | -3.57% |
| prefill-4k | 1671.98 | 1674.89 | 1673.46 | +0.13% | +0.09% |
| prefill-32k | 1614.25 | 1618.75 | 1615.34 | +0.25% | +0.07% |
| prefill-128k | 1539.12 | 1543.16 | 1541.03 | +0.20% | +0.12% |

## GPU and paging during measured requests

| Leg | GPU MHz mean | GPU temperature mean/max C | GPU power mean W | Page-read operations (approx.) | Minimum free RAM GiB |
|---|---:|---:|---:|---:|---:|
| A1-Kingston | 2630 | 70.4/87.0 | 113.4 | 89988.0 | 24.7 |
| B-Samsung | 2631 | 71.7/86.0 | 113.4 | 2248.8 | 24.9 |
| A2-Kingston | 2626 | 71.8/85.0 | 112.9 | 631.6 | 24.9 |

## Physical disk activity during measured requests

Read latency is weighted by sampled read-operation counts. Null means no sampled reads, not zero latency. Volumes are estimated by integrating one-second rates over request windows.

| Leg | Physical SSD | Read MiB | Write MiB | Read latency ms | Mean queue | Max sampled mean queue | Mean busy % |
|---|---|---:|---:|---:|---:|---:|---:|
| A1-Kingston | Samsung-C | 809.51 | 1267.24 | 0.183 | 0.0070 | 0.4768 | 0.97 |
| A1-Kingston | Kingston-D | 180.77 | 0.00 | 0.387 | 0.0328 | 6.4388 | 0.29 |
| B-Samsung | Samsung-C | 43.35 | 311.02 | 0.449 | 0.0024 | 0.3750 | 0.19 |
| B-Samsung | Kingston-D | 0.00 | 0.00 | unavailable | 0.0000 | 0.0000 | 0.03 |
| A2-Kingston | Samsung-C | 21.31 | 314.68 | 0.178 | 0.0018 | 0.0871 | 0.18 |
| A2-Kingston | Kingston-D | 0.18 | 0.00 | 1.906 | 0.0001 | 0.0127 | 0.04 |

## Measurement limits

PDH physical-disk counters include all processes and partitions on that SSD. Process IO counters are logical IO, including cached file/device/network operations; they cannot attribute individual physical reads to a process. Top logical-IO processes and per-workload phase data are retained in analysis.json.
Memory Page Reads/sec includes hard faults involving mapped files and executable images as well as pagefile reads. Its totals do not by themselves show pagefile pressure; see Microsoft's counter definitions linked from the protocol.
Telemetry is sampled once per second, so subsecond bursts and boundary attribution have limited resolution. ADLX measurements are driver-reported GPU values; CPU temperature and exact throttling causes were not measured. A/B/A controls some time drift but is not randomized, and the repeated corpus favors caches. These results apply to this warm application workload, not raw NVMe specifications.
The collector and benchmark write small logs to C: in every leg. Loading and cooldown samples are retained but excluded from measured-request summaries. No sensor value is replaced with zero when unsupported.

ADLX SDK commit: `32b5a740d42295c5dfe9026b9f52683da0f3af91`. The helper uses read-only performance APIs. Reproduction: `windows/ssd_crossover.py`, `windows/experiment_telemetry.py`, `windows/Select-NgramDrive.ps1`.

Protocol, sources and interpretation of counters: [NGRAM-SSD-ABA.md](NGRAM-SSD-ABA.md).
