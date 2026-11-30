// Cross-cutting SourceSnapshot rules that SHACL cannot compile. Returns violationCount; must be 0.
// 1 BOR properties only on the bor_layers snapshot; 2 a snapshot has no relationships; 3 no data node stores a data-through date; 4 a database table source has a source table.
CALL () {
  MATCH (s:SourceSnapshot)
  WHERE s.sourceKey <> 'bor_layers' AND (s.borRunId IS NOT NULL OR s.borSnapshotId IS NOT NULL OR s.borSha256 IS NOT NULL)
  RETURN count(s) AS v1
}
CALL () {
  MATCH (:SourceSnapshot)-[r]-()
  RETURN count(r) AS v2
}
// The label list is every data label in the graph (as in q16-computed-not-stored.cypher); add a new label here.
CALL () {
  MATCH (n:Lot|Building|Registration|Deed|Grantee|DosEntity|OperationalNetwork|Landlord|OwnerPortfolio|NetworkMaskedAddress|MailDropAddress|PortfolioMaskedAddress|Contact|Document|DocumentParty|Grantor|Violation|Problem|Litigation)
  WHERE n.dataThrough IS NOT NULL OR n.dataThroughBasis IS NOT NULL
  RETURN count(n) AS v3
}
CALL () {
  MATCH (s:SourceSnapshot)
  WHERE s.sourceKey <> 'bor_layers' AND s.sourceTable IS NULL
  RETURN count(s) AS v4
}
RETURN v1 + v2 + v3 + v4 AS violationCount;
