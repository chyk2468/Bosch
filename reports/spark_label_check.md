# Spark labels: hand check

For each window, tick **agree** or **disagree**. Trouble = our rules found a real problem line.

## Marked TROUBLE (50)

### 1. 1485248649253_0043 · 2017-03-27 19:40:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
19:42:32 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-23/10.10.34.33:52740
19:42:32 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-23/10.10.34.33:52740 is closed
19:42:32 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
19:42:37 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
19:42:42 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
19:42:47 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
```

### 2. 1485248649253_0048 · 2017-03-28 16:00:00 · task_failed  [ ] agree  [ ] disagree
```
16:03:29 WARN TaskSetManager: Stage 1 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
16:03:32 WARN TaskSetManager: Stage 2 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
16:03:49 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
16:03:25 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
16:03:25 ERROR executor.Executor: Exception in task 13.0 in stage 2.0 (TID 55)
16:03:25 ERROR executor.Executor: Exception in task 0.1 in stage 2.0 (TID 82)
```

### 3. 1485248649253_0047 · 2017-03-28 15:20:00 · connection_problem,job_aborted,out_of_memory,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
15:20:13 WARN TaskSetManager: Stage 3 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:20:17 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 54.5 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:20:17 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 54.5 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:20:17 ERROR YarnClusterScheduler: Lost executor 6 on mesos-master-2: Container killed by YARN for exceeding memory limits. 54.5 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
15:20:17 WARN TaskSetManager: Lost task 31.0 in stage 3.0 (TID 82, mesos-master-2): ExecutorLostFailure (executor 6 exited caused by one of the running tasks) Reason: Container killed by YAR
15:20:17 WARN TaskSetManager: Lost task 13.0 in stage 3.0 (TID 64, mesos-master-2): ExecutorLostFailure (executor 6 exited caused by one of the running tasks) Reason: Container killed by YAR
```

### 4. 1474351042505_2578 · 2016-11-18 23:50:00 · shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
23:50:05 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks
```

### 5. 1485248649253_0059 · 2017-03-29 23:45:00 · connection_problem,out_of_memory,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
23:45:21 WARN TaskSetManager: Stage 9 contains a task of very large size (64340 KB). The maximum recommended task size is 100 KB.
23:45:30 WARN TransportChannelHandler: Exception in connection from mesos-slave-05/10.10.34.15:59498
23:45:30 ERROR TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-05/10.10.34.15:59498 is closed
23:45:30 ERROR TransportClient: Failed to send RPC 8212686680769530402 to mesos-slave-05/10.10.34.15:59498: java.nio.channels.ClosedChannelException
23:45:30 WARN NettyRpcEnv: Ignored failure: java.io.IOException: Failed to send RPC 8212686680769530402 to mesos-slave-05/10.10.34.15:59498: java.nio.channels.ClosedChannelException
23:45:30 ERROR TransportRequestHandler: Error sending result RpcResponse{requestId=6616770945069795616, body=NioManagedBuffer{buf=java.nio.HeapByteBuffer[pos=0 lim=241 cap=241]}} to mesos-slave-05/10.
```

### 6. 1485248649253_0002 · 2017-02-01 15:50:00 · connection_problem,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
15:54:37 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(1,[Lscala.Tuple2;@708c74b9,BlockManagerId(1, mesos-slave-17, 47765))] in 1 attempts
15:54:46 WARN client.TransportResponseHandler: Ignoring response for RPC 8431340525363588120 from mesos-master-3/10.10.34.13:40989 (81 bytes) since it is not outstanding
15:52:16 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(5,[Lscala.Tuple2;@2449b714,BlockManagerId(5, mesos-slave-13, 55492))] in 1 attempts
15:53:06 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:50:47 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(6,[Lscala.Tuple2;@240dc508,BlockManagerId(6, mesos-slave-13, 43960))] in 1 attempts
15:52:50 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(6,[Lscala.Tuple2;@240dc508,BlockManagerId(6, mesos-slave-13, 43960))] in 2 attempts
```

### 7. 1485248649253_0076 · 2017-05-08 12:40:00 · job_aborted,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
12:42:49 ERROR executor.Executor: Exception in task 0.0 in stage 5.1 (TID 15)
12:42:49 ERROR util.SparkUncaughtExceptionHandler: Uncaught exception in thread Thread[Executor task launch worker-0,5,main]
12:42:49 ERROR storage.ShuffleBlockFetcherIterator: Error occurred while fetching local blocks
12:42:50 ERROR storage.DiskBlockManager: Exception while deleting local spark dir: /opt/hdfs/nodemanager/usercache/curi/appcache/application_1485248649253_0076/blockmgr-5eefbe39-4165-4647-82c9-2b9bcb93
12:43:05 ERROR spark.MapOutputTracker: Missing an output location for shuffle 0
```

### 8. 1485248649253_0076 · 2017-05-08 11:25:00 · connection_problem,executor_lost,job_aborted,out_of_memory,task_failed  [ ] agree  [ ] disagree
```
11:29:49 WARN TaskSetManager: Lost task 1.0 in stage 5.1 (TID 16, mesos-slave-26): java.lang.OutOfMemoryError
11:29:52 WARN YarnAllocator: Container marked as failed: container_1485248649253_0076_01_000005 on host: mesos-slave-26. Exit status: 52. Diagnostics: Exception from container-launch.
11:29:52 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0076_01_000005 on host: mesos-slave-26. Exit status: 52. Diagnostics: Exception from container-launch.
11:29:52 ERROR YarnClusterScheduler: Lost executor 3 on mesos-slave-26: Container marked as failed: container_1485248649253_0076_01_000005 on host: mesos-slave-26. Exit status: 52. Diagnostics: Exc
11:26:10 WARN server.TransportChannelHandler: Exception in connection from /10.10.34.27:58087
11:26:10 ERROR server.TransportRequestHandler: Error sending result ChunkFetchSuccess{streamChunkId=StreamChunkId{streamId=1003843761537, chunkIndex=0}, buffer=FileSegmentManagedBuffer{file=/opt/hdfs/nodeman
```

### 9. 1485248649253_0042 · 2017-03-27 15:00:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:00:56 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:02:58 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-10/10.10.34.20:46533
15:02:58 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-10/10.10.34.20:46533 is closed
15:02:58 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
15:03:03 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
15:03:08 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
```

### 10. 1485248649253_0002 · 2017-02-02 02:15:00 · connection_problem  [ ] agree  [ ] disagree
```
02:15:31 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(8,[Lscala.Tuple2;@743e8891,BlockManagerId(8, mesos-slave-25, 51209))] in 1 attempts
02:17:21 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_153_piece0)] in 1 attempts
02:17:34 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(8,[Lscala.Tuple2;@743e8891,BlockManagerId(8, mesos-slave-25, 51209))] in 2 attempts
02:19:24 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_153_piece0)] in 2 attempts
02:19:37 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(8,[Lscala.Tuple2;@743e8891,BlockManagerId(8, mesos-slave-25, 51209))] in 3 attempts
02:19:37 WARN executor.Executor: Issue communicating with driver in heartbeater
```

### 11. 1485248649253_0043 · 2017-03-27 19:55:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
19:56:37 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
19:58:32 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-21/10.10.34.31:43262
19:58:32 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-21/10.10.34.31:43262 is closed
19:58:32 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
19:58:37 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
19:58:42 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
```

### 12. 1485248649253_0002 · 2017-02-02 02:10:00 · connection_problem  [ ] agree  [ ] disagree
```
02:12:24 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(7,[Lscala.Tuple2;@860ced6,BlockManagerId(7, mesos-slave-27, 48624))] in 1 attempts
02:12:58 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
```

### 13. 1485248649253_0015 · 2017-03-14 21:25:00 · job_aborted  [ ] agree  [ ] disagree
```
21:25:49 ERROR ApplicationMaster: User application exited with status 1
21:25:49 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-slave-05:59581) dropped.
21:25:49 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-slave-05:59581) dropped.
21:26:31 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-28:48598) driver disconnected.
21:26:31 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.38:48598 disassociated! Shutting down.
21:29:41 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-28:48598) driver disconnected.
```

### 14. 1485248649253_0014 · 2017-03-14 21:20:00 · job_aborted  [ ] agree  [ ] disagree
```
21:24:48 ERROR ApplicationMaster: User application exited with status 1
```

### 15. 1485248649253_0002 · 2017-02-02 02:25:00 · connection_problem  [ ] agree  [ ] disagree
```
02:25:31 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_155_piece0)] in 1 attempts
02:26:24 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(8,[Lscala.Tuple2;@580c3c92,BlockManagerId(8, mesos-slave-25, 51209))] in 2 attempts
02:27:02 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
```

### 16. 1485248649253_0053 · 2017-03-29 17:20:00 · connection_problem,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
17:21:25 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-28/10.10.34.38:59371
17:21:25 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-28/10.10.34.38:59371 is closed
17:21:25 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
17:21:30 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
17:21:35 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
17:21:40 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
```

### 17. 1485248649253_0070 · 2017-04-13 22:35:00 · executor_lost  [ ] agree  [ ] disagree
```
22:39:09 WARN HeartbeatReceiver: Removing executor 4 with no recent heartbeats: 173126 ms exceeds timeout 120000 ms
22:39:09 ERROR YarnClusterScheduler: Lost executor 4 on mesos-slave-08: Executor heartbeat timed out after 173126 ms
22:39:09 WARN TaskSetManager: Lost task 1.0 in stage 3.0 (TID 11, mesos-slave-08): ExecutorLostFailure (executor 4 exited caused by one of the running tasks) Reason: Executor heartbeat timed
22:39:09 WARN HeartbeatReceiver: Removing executor 3 with no recent heartbeats: 145317 ms exceeds timeout 120000 ms
22:39:09 ERROR YarnClusterScheduler: Lost executor 3 on mesos-master-3: Executor heartbeat timed out after 145317 ms
22:39:09 WARN TaskSetManager: Lost task 3.0 in stage 3.0 (TID 13, mesos-master-3): ExecutorLostFailure (executor 3 exited caused by one of the running tasks) Reason: Executor heartbeat timed
```

### 18. 1485248649253_0024 · 2017-03-14 22:35:00 · job_aborted  [ ] agree  [ ] disagree
```
22:37:34 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-07:42128) driver disconnected.
22:37:34 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.17:42128 disassociated! Shutting down.
22:39:25 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-07:42128) driver disconnected.
22:39:25 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.17:42128 disassociated! Shutting down.
22:35:43 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-07:42128) driver disconnected.
22:35:43 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.17:42128 disassociated! Shutting down.
```

### 19. 1485248649253_0047 · 2017-03-28 15:15:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:19:05 WARN TaskSetManager: Stage 1 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:19:09 WARN TaskSetManager: Stage 2 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:17:37 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-master-2/10.10.34.12:36003 is closed
15:17:42 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
15:17:47 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
15:17:52 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
```

### 20. 1485248649253_0053 · 2017-03-29 17:35:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
17:36:31 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-27/10.10.34.37:37688
17:36:31 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-27/10.10.34.37:37688 is closed
17:36:31 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
17:36:36 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
17:36:41 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
17:36:46 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
```

### 21. 1485248649253_0042 · 2017-03-27 15:10:00 · connection_problem,job_aborted,out_of_memory,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:10:02 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 57.4 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:10:02 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 57.4 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:10:02 ERROR YarnClusterScheduler: Lost executor 7 on mesos-slave-20: Container killed by YARN for exceeding memory limits. 57.4 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
15:10:02 WARN TaskSetManager: Lost task 18.0 in stage 2.0 (TID 60, mesos-slave-20): ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by YAR
15:10:02 WARN TaskSetManager: Lost task 36.0 in stage 2.0 (TID 78, mesos-slave-20): ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by YAR
15:10:02 WARN TaskSetManager: Lost task 12.0 in stage 2.0 (TID 54, mesos-slave-20): ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by YAR
```

### 22. 1485248649253_0031 · 2017-03-21 00:15:00 · job_aborted  [ ] agree  [ ] disagree
```
00:17:51 ERROR ApplicationMaster: User application exited with status 1
00:18:01 ERROR ApplicationMaster: SparkContext did not initialize after waiting for 100000 ms. Please check earlier log output for errors. Failing the application.
```

### 23. 1474351042505_2578 · 2016-11-19 00:55:00 · connection_problem  [ ] agree  [ ] disagree
```
00:55:38 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_83_piece0)] in 1 attempts
00:56:25 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(6,[Lscala.Tuple2;@23a18b7,BlockManagerId(6, mesos-slave-31, 49896))] in 2 attempts
00:57:42 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_83_piece0)] in 2 attempts
00:58:28 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(6,[Lscala.Tuple2;@23a18b7,BlockManagerId(6, mesos-slave-31, 49896))] in 3 attempts
00:58:28 WARN executor.Executor: Issue communicating with driver in heartbeater
00:59:04 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
```

### 24. 1485248649253_0042 · 2017-03-27 15:15:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:15:04 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
15:15:10 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
15:15:15 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
15:15:15 WARN storage.BlockManager: Failed to fetch remote block broadcast_6_piece306 from BlockManagerId(8, mesos-slave-10, 46533) (failed attempt 1)
15:18:26 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:15:03 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
```

### 25. 1485248649253_0057 · 2017-03-29 21:30:00 · connection_problem,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
21:30:12 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-10/10.10.34.20:34946
21:30:12 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-10/10.10.34.20:34946 is closed
21:30:12 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
21:30:17 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
21:30:22 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
21:30:27 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
```

### 26. 1485248649253_0051 · 2017-03-29 10:05:00 · connection_problem  [ ] agree  [ ] disagree
```
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
10:08:39 ERROR ApplicationMaster: Failed to connect to driver at 10.10.34.11:49939, retrying ...
```

### 27. 1485248649253_0035 · 2017-03-21 09:50:00 · connection_problem,executor_lost,out_of_memory,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
09:52:56 WARN TaskSetManager: Stage 1 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
09:53:15 WARN YarnAllocator: Container marked as failed: container_1485248649253_0035_01_000002 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
09:53:15 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0035_01_000002 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
09:54:28 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 54.6 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
09:54:28 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 54.6 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
09:54:28 ERROR YarnClusterScheduler: Lost executor 5 on mesos-master-1: Container killed by YARN for exceeding memory limits. 54.6 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
```

### 28. 1485248649253_0071 · 2017-04-14 00:20:00 · connection_problem,executor_lost,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
00:21:56 WARN HeartbeatReceiver: Removing executor 1 with no recent heartbeats: 162133 ms exceeds timeout 120000 ms
00:21:56 ERROR YarnClusterScheduler: Lost executor 1 on mesos-slave-08: Executor heartbeat timed out after 162133 ms
00:21:56 WARN TaskSetManager: Lost task 3.0 in stage 3.0 (TID 13, mesos-slave-08): ExecutorLostFailure (executor 1 exited caused by one of the running tasks) Reason: Executor heartbeat timed
00:22:56 WARN HeartbeatReceiver: Removing executor 4 with no recent heartbeats: 143711 ms exceeds timeout 120000 ms
00:22:56 ERROR YarnClusterScheduler: Lost executor 4 on mesos-slave-05: Executor heartbeat timed out after 143711 ms
00:22:56 WARN TaskSetManager: Lost task 0.0 in stage 3.0 (TID 10, mesos-slave-05): ExecutorLostFailure (executor 4 exited caused by one of the running tasks) Reason: Executor heartbeat timed
```

### 29. 1485248649253_0132 · 2017-06-08 22:40:00 · executor_lost  [ ] agree  [ ] disagree
```
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000004 on host: mesos-slave-27. Exit status: 1. Diagnostics: Exception from container-launch.
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000013 on host: mesos-master-2. Exit status: 1. Diagnostics: Exception from container-launch.
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000038 on host: mesos-master-2. Exit status: 1. Diagnostics: Exception from container-launch.
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000063 on host: mesos-master-2. Exit status: 1. Diagnostics: Exception from container-launch.
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000156 on host: mesos-master-2. Exit status: 1. Diagnostics: Exception from container-launch.
22:41:44 WARN YarnAllocator: Container marked as failed: container_1485248649253_0132_01_000053 on host: mesos-slave-26. Exit status: 1. Diagnostics: Exception from container-launch.
```

### 30. 1485248649253_0011 · 2017-03-14 21:15:00 · job_aborted  [ ] agree  [ ] disagree
```
21:18:58 ERROR ApplicationMaster: User application exited with status 1
21:18:58 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-slave-17:59022) dropped.
21:18:58 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-master-1:54839) dropped.
21:18:58 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-slave-18:36171) dropped.
21:18:58 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-master-1:54839) dropped.
21:18:58 WARN Dispatcher: Message RemoteProcessDisconnected(mesos-slave-17:59022) dropped.
```

### 31. 1485248649253_0042 · 2017-03-27 15:05:00 · executor_lost,out_of_memory  [ ] agree  [ ] disagree
```
15:06:40 WARN TaskSetManager: Stage 1 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
15:07:11 WARN YarnAllocator: Container marked as failed: container_1485248649253_0042_02_000004 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
15:07:11 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0042_02_000004 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
15:07:44 WARN TaskSetManager: Stage 2 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
15:08:45 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 47.5 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:08:45 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 47.5 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
```

### 32. 1485248649253_0054 · 2017-03-29 17:25:00 · executor_lost  [ ] agree  [ ] disagree
```
17:25:21 WARN YarnAllocator: Container marked as failed: container_1485248649253_0054_01_000006 on host: mesos-slave-15. Exit status: -100. Diagnostics: Container expired since it was unuse
17:25:21 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0054_01_000006 on host: mesos-slave-15. Exit status: -100. Diagnostics: Container expired since it was unuse
17:26:31 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-06:46130) driver disconnected.
17:26:31 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.16:46130 disassociated! Shutting down.
17:26:21 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-06:46130) driver disconnected.
17:26:21 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.16:46130 disassociated! Shutting down.
```

### 33. 1485248649253_0050 · 2017-03-28 18:25:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
18:25:10 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-25/10.10.34.35:36802 is closed
18:25:15 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
18:25:20 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 2 retries)
18:25:25 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 3 retries)
18:25:25 WARN storage.BlockManager: Failed to fetch remote block broadcast_6_piece275 from BlockManagerId(16, mesos-slave-25, 36802) (failed attempt 1)
18:25:45 WARN server.TransportChannelHandler: Exception in connection from mesos-master-3/10.10.34.13:50093
```

### 34. 1485248649253_0076 · 2017-05-08 13:05:00 · connection_problem,executor_lost,out_of_memory,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
13:05:28 WARN TaskSetManager: Lost task 0.0 in stage 5.2 (TID 21, mesos-slave-27): java.lang.OutOfMemoryError
13:05:28 WARN TaskSetManager: Lost task 0.1 in stage 5.2 (TID 23, mesos-slave-27): FetchFailed(BlockManagerId(5, mesos-slave-27, 49090), shuffleId=0, mapId=0, reduceId=0, message=
13:05:28 WARN TaskSetManager: Stage 4 contains a task of very large size (28823 KB). The maximum recommended task size is 100 KB.
13:05:30 WARN TransportChannelHandler: Exception in connection from mesos-slave-27/10.10.34.37:33245
13:05:31 WARN YarnAllocator: Container marked as failed: container_1485248649253_0076_02_000006 on host: mesos-slave-27. Exit status: 52. Diagnostics: Exception from container-launch.
13:05:31 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0076_02_000006 on host: mesos-slave-27. Exit status: 52. Diagnostics: Exception from container-launch.
```

### 35. 1485248649253_0124 · 2017-06-08 14:55:00 · executor_lost  [ ] agree  [ ] disagree
```
14:58:56 WARN YarnAllocator: Container marked as failed: container_1485248649253_0124_02_000016 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
14:58:56 WARN YarnAllocator: Container marked as failed: container_1485248649253_0124_02_000003 on host: mesos-slave-17. Exit status: -100. Diagnostics: Container expired since it was unuse
14:58:56 WARN YarnAllocator: Container marked as failed: container_1485248649253_0124_02_000013 on host: mesos-slave-15. Exit status: -100. Diagnostics: Container expired since it was unuse
```

### 36. 1485248649253_0039 · 2017-03-23 15:05:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:05:09 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:05:39 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:05:08 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-08/10.10.34.18:34897
15:05:08 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-08/10.10.34.18:34897 is closed
15:05:08 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
15:05:13 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
```

### 37. 1485248649253_0060 · 2017-03-30 00:35:00 · connection_problem,out_of_memory,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
00:35:49 WARN TaskSetManager: Stage 11 contains a task of very large size (64340 KB). The maximum recommended task size is 100 KB.
00:35:54 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 29.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
00:35:54 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 29.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
00:35:54 ERROR YarnClusterScheduler: Lost executor 7 on mesos-slave-25: Container killed by YARN for exceeding memory limits. 29.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.exe
00:35:54 WARN TaskSetManager: Lost task 111.0 in stage 11.0 (TID 846, mesos-slave-25): ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by 
00:35:54 WARN TaskSetManager: Lost task 109.0 in stage 11.0 (TID 842, mesos-slave-25): ExecutorLostFailure (executor 7 exited caused by one of the running tasks) Reason: Container killed by 
```

### 38. 1485248649253_0037 · 2017-03-23 14:15:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
14:18:24 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
14:19:23 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-06:37380) driver disconnected.
14:19:23 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.16:37380 disassociated! Shutting down.
14:18:53 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-27/10.10.34.37:54380
14:18:53 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-27/10.10.34.37:54380 is closed
14:18:53 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
```

### 39. 1485248649253_0073 · 2017-04-25 19:30:00 · executor_lost,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
19:31:18 WARN YarnAllocator: Container marked as failed: container_1485248649253_0073_01_000011 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
19:31:18 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0073_01_000011 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
19:31:47 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
19:32:27 ERROR spark.MapOutputTracker: Missing an output location for shuffle 0
```

### 40. 1485248649253_0038 · 2017-03-23 15:05:00 · connection_problem,executor_lost,out_of_memory,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
15:05:05 WARN YarnAllocator: Container marked as failed: container_1485248649253_0038_02_000003 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
15:05:05 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0038_02_000003 on host: mesos-slave-16. Exit status: -100. Diagnostics: Container expired since it was unuse
15:07:44 WARN TaskSetManager: Stage 1 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:08:44 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 57.2 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:08:44 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 57.2 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:08:44 ERROR YarnClusterScheduler: Lost executor 5 on mesos-master-3: Container killed by YARN for exceeding memory limits. 57.2 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
```

### 41. 1485248649253_0068 · 2017-04-13 22:00:00 · connection_problem,executor_lost,job_aborted,out_of_memory,task_failed  [ ] agree  [ ] disagree
```
22:04:14 WARN YarnAllocator: Container marked as failed: container_1485248649253_0068_01_000007 on host: mesos-slave-09. Exit status: -100. Diagnostics: Container expired since it was unuse
22:04:14 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container marked as failed: container_1485248649253_0068_01_000007 on host: mesos-slave-09. Exit status: -100. Diagnostics: Container expired since it was unuse
22:04:30 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 23.4 GB of 22 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
22:04:30 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 23.4 GB of 22 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
22:04:30 ERROR YarnClusterScheduler: Lost executor 1 on mesos-slave-13: Container killed by YARN for exceeding memory limits. 23.4 GB of 22 GB physical memory used. Consider boosting spark.yarn.exe
22:04:30 WARN TaskSetManager: Lost task 2.0 in stage 3.0 (TID 10, mesos-slave-13): ExecutorLostFailure (executor 1 exited caused by one of the running tasks) Reason: Container killed by YARN
```

### 42. 1485248649253_0048 · 2017-03-28 15:45:00 · connection_problem,shuffle_fetch_failed  [ ] agree  [ ] disagree
```
15:49:29 WARN TaskSetManager: Stage 1 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:49:33 WARN TaskSetManager: Stage 2 contains a task of very large size (1181 KB). The maximum recommended task size is 100 KB.
15:48:23 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:48:50 WARN server.TransportChannelHandler: Exception in connection from mesos-slave-13/10.10.34.23:51123
15:48:50 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-slave-13/10.10.34.23:51123 is closed
15:48:50 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
```

### 43. 1485248649253_0002 · 2017-02-01 22:05:00 · connection_problem  [ ] agree  [ ] disagree
```
22:06:49 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(4,[Lscala.Tuple2;@38fba1a2,BlockManagerId(4, mesos-slave-13, 40185))] in 1 attempts
22:07:59 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_44_piece0)] in 1 attempts
22:08:18 WARN client.TransportResponseHandler: Ignoring response for RPC 7889417782710634861 from mesos-master-3/10.10.34.13:46011 (81 bytes) since it is not outstanding
22:08:52 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(4,[Lscala.Tuple2;@38fba1a2,BlockManagerId(4, mesos-slave-13, 40185))] in 2 attempts
```

### 44. 1485248649253_0029 · 2017-03-16 17:25:00 · job_aborted,task_failed  [ ] agree  [ ] disagree
```
17:27:48 WARN TaskSetManager: Stage 1 contains a task of very large size (1436 KB). The maximum recommended task size is 100 KB.
17:27:54 WARN TaskSetManager: Lost task 19.0 in stage 1.0 (TID 21, mesos-slave-18): org.apache.spark.api.python.PythonException: Traceback (most recent call last):
17:27:56 ERROR TaskSetManager: Task 14 in stage 1.0 failed 4 times; aborting job
17:27:56 WARN TaskSetManager: Lost task 24.3 in stage 1.0 (TID 61, mesos-slave-18): TaskKilled (killed intentionally)
17:27:56 WARN TaskSetManager: Lost task 4.3 in stage 1.0 (TID 59, mesos-slave-18): TaskKilled (killed intentionally)
17:27:56 WARN TaskSetManager: Lost task 9.3 in stage 1.0 (TID 62, mesos-slave-18): TaskKilled (killed intentionally)
```

### 45. 1485248649253_0023 · 2017-03-14 22:35:00 · job_aborted  [ ] agree  [ ] disagree
```
22:36:35 ERROR ApplicationMaster: User application exited with status 1
22:35:29 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-14:32825) driver disconnected.
22:35:29 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.24:32825 disassociated! Shutting down.
22:36:35 WARN executor.CoarseGrainedExecutorBackend: An unknown (mesos-slave-14:32825) driver disconnected.
22:36:35 ERROR executor.CoarseGrainedExecutorBackend: Driver 10.10.34.24:32825 disassociated! Shutting down.
```

### 46. 1485248649253_0039 · 2017-03-23 15:15:00 · connection_problem,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
15:15:41 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:18:13 ERROR executor.CoarseGrainedExecutorBackend: RECEIVED SIGNAL 15: SIGTERM
15:15:47 WARN server.TransportChannelHandler: Exception in connection from mesos-master-2/10.10.34.12:51044
15:15:47 ERROR client.TransportResponseHandler: Still have 1 requests outstanding when connection from mesos-master-2/10.10.34.12:51044 is closed
15:15:47 ERROR shuffle.OneForOneBlockFetcher: Failed while starting block fetches
15:15:52 ERROR shuffle.RetryingBlockFetcher: Exception while beginning fetch of 1 outstanding blocks (after 1 retries)
```

### 47. 1485248649253_0002 · 2017-02-02 00:45:00 · connection_problem,task_failed  [ ] agree  [ ] disagree
```
00:45:16 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(10,[Lscala.Tuple2;@5e742e4f,BlockManagerId(10, mesos-slave-21, 47254))] in 2 attempts
00:46:39 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_114_piece0)] in 2 attempts
00:47:19 WARN netty.NettyRpcEndpointRef: Error sending message [message = Heartbeat(10,[Lscala.Tuple2;@5e742e4f,BlockManagerId(10, mesos-slave-21, 47254))] in 3 attempts
00:47:19 WARN executor.Executor: Issue communicating with driver in heartbeater
00:48:42 WARN netty.NettyRpcEndpointRef: Error sending message [message = GetLocations(broadcast_114_piece0)] in 3 attempts
00:48:42 ERROR executor.Executor: Exception in task 1.0 in stage 382.0 (TID 71945)
```

### 48. 1485248649253_0038 · 2017-03-23 15:10:00 · connection_problem,job_aborted,out_of_memory,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
15:10:49 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 62.9 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:10:49 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 62.9 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
15:10:49 ERROR YarnClusterScheduler: Lost executor 9 on mesos-slave-27: Container killed by YARN for exceeding memory limits. 62.9 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
15:10:49 WARN TaskSetManager: Lost task 0.1 in stage 1.0 (TID 59, mesos-slave-27): ExecutorLostFailure (executor 9 exited caused by one of the running tasks) Reason: Container killed by YARN
15:10:49 WARN TaskSetManager: Lost task 24.1 in stage 1.0 (TID 62, mesos-slave-27): ExecutorLostFailure (executor 9 exited caused by one of the running tasks) Reason: Container killed by YAR
15:10:49 WARN TaskSetManager: Lost task 30.1 in stage 1.0 (TID 65, mesos-slave-27): ExecutorLostFailure (executor 9 exited caused by one of the running tasks) Reason: Container killed by YAR
```

### 49. 1485248649253_0044 · 2017-03-28 11:30:00 · connection_problem,job_aborted,out_of_memory,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
11:30:03 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 53.3 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
11:30:03 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 53.3 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.executor.memoryOverhead.
11:30:03 ERROR YarnClusterScheduler: Lost executor 3 on mesos-slave-10: Container killed by YARN for exceeding memory limits. 53.3 GB of 46.2 GB virtual memory used. Consider boosting spark.yarn.ex
11:30:03 WARN TaskSetManager: Lost task 41.0 in stage 2.0 (TID 91, mesos-slave-10): ExecutorLostFailure (executor 3 exited caused by one of the running tasks) Reason: Container killed by YAR
11:30:03 WARN TaskSetManager: Lost task 23.0 in stage 2.0 (TID 73, mesos-slave-10): ExecutorLostFailure (executor 3 exited caused by one of the running tasks) Reason: Container killed by YAR
11:30:03 WARN TaskSetManager: Lost task 5.0 in stage 2.0 (TID 55, mesos-slave-10): ExecutorLostFailure (executor 3 exited caused by one of the running tasks) Reason: Container killed by YARN
```

### 50. 1485248649253_0059 · 2017-03-29 23:50:00 · job_aborted,out_of_memory,shuffle_fetch_failed,task_failed  [ ] agree  [ ] disagree
```
23:51:50 WARN YarnAllocator: Container killed by YARN for exceeding memory limits. 28.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
23:51:50 WARN YarnSchedulerBackend$YarnSchedulerEndpoint: Container killed by YARN for exceeding memory limits. 28.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.executor.memoryOverhead.
23:51:50 ERROR YarnClusterScheduler: Lost executor 19 on mesos-slave-21: Container killed by YARN for exceeding memory limits. 28.1 GB of 28 GB physical memory used. Consider boosting spark.yarn.ex
23:51:50 WARN TaskSetManager: Lost task 20.0 in stage 11.3 (TID 1369, mesos-slave-21): ExecutorLostFailure (executor 19 exited caused by one of the running tasks) Reason: Container killed by
23:51:50 WARN TaskSetManager: Lost task 23.0 in stage 11.3 (TID 1372, mesos-slave-21): ExecutorLostFailure (executor 19 exited caused by one of the running tasks) Reason: Container killed by
23:51:50 WARN TaskSetManager: Lost task 19.0 in stage 11.3 (TID 1368, mesos-slave-21): ExecutorLostFailure (executor 19 exited caused by one of the running tasks) Reason: Container killed by
```

## Marked NORMAL (0)
