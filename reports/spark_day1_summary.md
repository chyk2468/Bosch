# LogPulse · Day 1 summary (Spark)

_All numbers computed from the data. Dataset: loghub Spark, 27,406,384 clean log lines._

## 1. Ingest & explore
- **Loaded:** 27,406,384 log lines from 194 Spark jobs on YARN, 3,852 workers (containers), 3,852 raw files (2.8 GB).
- **Time range:** 2015-09-01 18:14:40 to 2017-07-27 21:45:00 (almost all jobs in Feb–Jul 2017).
- **Log sources:** Spark application logs (driver/ApplicationMaster + executors). Format: plain text `yy/MM/dd HH:mm:ss LEVEL component: message`, plus stack traces.
- **Services/components:** 114 components. Busiest: executor.Executor (7,343,443), python.PythonRunner (4,479,340), storage.BlockManager (4,029,979), executor.CoarseGrainedExecutorBackend (3,690,854), storage.MemoryStore (2,362,465).
- **Levels:** INFO 27,385,606 (99.92%), WARN 9,595, ERROR 11,183. Problems are a tiny slice.

## 2. Parse & structure
- **Cleaned:** removed start-up noise, program print-outs (5.5M `Update row` lines), stack-trace lines, odd characters.
- **Columns:** app_id (job) · attempt · container_no (worker/resource) · timestamp · level · component (service) · message · message_short · exception (error code).
- **message_short:** lowercase, symbols removed, stop words removed, lemmatized, digits kept (15% shorter).
- **Queryable:** `data/clean/spark_short.parquet` (299 MB) and `spark_short.csv` (3.0 GB).

## 3. Key events & baseline metrics
**Important events found (5-minute windows):**
- Connection problem: 199
- Data transfer failed: 173
- Worker lost: 121
- Job aborted: 102
- Out of memory: 92
- Task failed: 81
- Timeouts: 272 lines · retries/restarts/resubmits: 4,047 lines · jobs that had to restart (attempt 2+): 78

**Baseline (normal) per job-minute:**
- Log volume: median 320 lines/min
- Error rate: 0.050% of all lines are real problems (~1 in 2,017)
- Response time (task duration): median 8,342 ms per task, busy minutes up to 890,224 ms (95th pct)
- Memory: median free block-store memory 0.3 MB per minute (low values are normal: cache fills up)

## 4. Early anomaly detection
Six detectors watch every minute of every job. They never see the labels.

| Detector | Anomalous minutes |
|---|---|
| Error spike (threshold) | 585 |
| Volume jump (statistical) | 160 |
| New error type (statistical) | 238 |
| Slow tasks / response time (statistical) | 1 |
| Low memory (statistical) | 144 |
| ML outlier (IsolationForest) | 104 |

- **Alarms:** 463 episodes (109 high, 126 medium). Each comes with proof: metrics, log snippets, time window.
- **Early warning:** 39 of 58 failed jobs warned before the failure, median **8 min** early. 18 failed jobs wrote no WARN/ERROR line before crashing, so 39 of 40 possible.
- **False alarms:** 1 of 96 healthy jobs. A simple 'any ERROR line' rule alarms on 96 of 96.
- **First warning signs:** Connection problem 14, Worker lost 9, Out of memory 8, Task failed 4, Data transfer failed 3, Job aborted 1.

## 5. Key findings & affected components
- **Jobs:** 119 succeeded, 58 failed, 17 unknown (Spark's own verdict).
- **Most affected components (problem lines inside alarms):**

| Component | Problem lines | Alarms | Jobs |
|---|---|---|---|
| TaskSetManager | 3,610 | 117 | 32 |
| shuffle.RetryingBlockFetcher | 3,033 | 101 | 27 |
| ApplicationMaster | 1,034 | 52 | 32 |
| executor.CoarseGrainedExecutorBackend | 925 | 146 | 42 |
| storage.ShuffleBlockFetcherIterator | 889 | 39 | 9 |
| YarnAllocator | 579 | 111 | 40 |
| executor.Executor | 506 | 55 | 27 |
| YarnClusterScheduler | 501 | 109 | 29 |
| YarnSchedulerBackend$YarnSchedulerEndpoint | 436 | 98 | 31 |
| netty.NettyRpcEndpointRef | 399 | 69 | 30 |

**Top high-severity alarms:**

| Alarm | Job | Start | Problem lines | Job result | AI finding |
|---|---|---|---|---|---|
| SP-0136 | 1485248649253_0051 | 2017-03-29 10:08 | 983 | FAILED | Application failed to connect to driver, job aborted |
| SP-0167 | 1485248649253_0059 | 2017-03-29 23:40 | 506 | FAILED | — |
| SP-0190 | 1485248649253_0060 | 2017-03-30 00:27 | 382 | FAILED | — |
| SP-0116 | 1485248649253_0044 | 2017-03-28 11:28 | 317 | FAILED | Shuffle fetch failures due to connection resets |
| SP-0007 | 1460011102909_0176 | 2016-07-26 12:00 | 313 | FAILED | Job failed due to missing Python interpreter |
| SP-0147 | 1485248649253_0056 | 2017-03-29 19:55 | 279 | FAILED | — |
| SP-0099 | 1485248649253_0038 | 2017-03-23 15:03 | 269 | FAILED | — |
| SP-0131 | 1485248649253_0050 | 2017-03-28 18:12 | 268 | FAILED | — |

**Key patterns (failed vs finished jobs):**
- **Restart = danger:** 55/75 restarted jobs failed (73%) vs 3/102 without a restart.
- **Memory kill = certain failure:** 106 kills in 22 jobs, all 22 failed (median 28 GB used vs 22 GB allowed).
- **Silent failures:** 19 failed jobs got no alarm, but 16 restarted first (median 3.5 min before the crash).
- **One program:** pnmf4.py failed 47 of 55 runs.
- **Bursts:** 66% of failures on 5 days: 2017-03-14 (11/17), 2017-03-29 (8/10), 2017-03-28 (7/7), 2017-04-13 (7/7), 2017-03-23 (5/5).
- **Hot machines:** mesos-master-1 (574), mesos-slave-27 (372), mesos-master-2 (371), mesos-slave-13 (359).
- **Quiet start ≠ healthy:** WARN/ERROR in first 5 min: 19% of failed vs 53% of succeeded jobs.

**AI agent reports (cited):**
- **Application failed to connect to driver, job aborted** (SP-0136): Network connectivity issue between the ApplicationMaster and driver → _Verify network connectivity and driver availability on 10.10.34.11:49939, and restart the job once the issue is resolved_
- **Executors killed due to memory overrun** (SP-0075): Executors used more memory (57.3 GB) than the YARN container limit (46.2 GB). → _Increase spark.yarn.executor.memoryOverhead or reduce executor memory usage._
- **Executor lost due to heartbeat timeout and low memory** (SP-0316): Executor heartbeat timed out, likely because the node ran out of memory → _Check memory usage on the affected nodes and increase executor memory or adjust heartbeat timeout settings._
- **Executor lost due to heartbeat timeouts** (SP-0242): Network latency or overload causing RPC timeouts and missed heartbeats. → _Investigate network health and consider increasing spark.rpc.askTimeout or executor heartbeat interval._
- **Shuffle fetch failures due to connection resets** (SP-0116): Network connection reset between workers (mesos-slave-13) caused shuffle fetch failures. → _Check network stability and firewall settings between the affected Mesos slaves and restart the affected worker._
- **Job failed due to missing Python interpreter** (SP-0007): The required Python executable is absent or mis‑located on the worker nodes. → _Deploy the correct Python interpreter to the specified path on all cluster nodes or update the job configuration to point to the existing Python location._

## Ready for Day 2 (correlation & prediction)
- `spark_minutes.parquet`: per-minute metrics for every job (volume, error rate, response time, memory, timeouts, restarts).
- `spark_episodes.parquet` + `spark_evidence.parquet`: alarms with proof. `spark_job_eval.parquet`: failure times.
- **Day 2 idea:** chain the signs (connection problem → worker lost → data transfer failed → job aborted) to say which component broke first, and turn the per-minute metrics into a High/Medium/Low risk score.
