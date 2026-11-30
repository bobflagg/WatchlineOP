// Source cut-off dates. Each answer cites the SourceSnapshot of every source it used; no single date covers the database.
MATCH (s:SourceSnapshot {sourceKey: $sourceKey})
RETURN s.sourceKey AS sourceKey, s.dataThrough AS dataThrough, s.dataThroughBasis AS dataThroughBasis, s.rowCount AS rowCount,
       s.sourceTable AS sourceTable, s.database AS database, s.loadedAt AS loadedAt,
       s.borRunId AS borRunId, s.borSnapshotId AS borSnapshotId, s.borSha256 AS borSha256
