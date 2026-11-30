// Q5 rule: initialFilingDate is not after the DOS source's cut-off (the SourceSnapshot nodes carry it, measured at load time). Returns the violation count.
// A missing snapshot counts as one violation: the cut-off cannot be taken from code.
CALL () {
  MATCH (e:DosEntity), (s:SourceSnapshot {sourceKey: 'nys_corporations'})
  WHERE e.filingDate > s.dataThrough
  RETURN count(e) AS late
}
CALL () {
  OPTIONAL MATCH (s:SourceSnapshot {sourceKey: 'nys_corporations'})
  RETURN CASE WHEN s.dataThrough IS NULL THEN 1 ELSE 0 END AS noSnapshot
}
RETURN late + noSnapshot AS violationCount
