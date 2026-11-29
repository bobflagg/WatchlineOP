// Q19.3: were two lots connected before the Operational Network was subdivided, and are they in the same network?
// Louvain splits a connected component of more than 300 lots into communities. A link whose networkGroupId is absent crosses a cut, so a
// path over all network links shows connectivity in the original component. That is not membership: two lots with such a path can be
// in different networks. The search stops at 6 links (fixtures need at most 1; measured 2026-11-29: 6 links answers in 0.5s, 8 links times out at 100s). No row: no path over the links the network used (different components, or one lot has no network link).
MATCH (:Lot {bbl: $a})<-[:COVERS]-(x:Landlord), (:Lot {bbl: $b})<-[:COVERS]-(y:Landlord)
MATCH p = SHORTEST 1 (x)-[k:CONNECTED_BY_NAME|CONNECTED_BY_ADDRESS|CONNECTED_BY_IDENTITY WHERE k.networkEdgeId IS NOT NULL]-{1,6}(y)
WITH p ORDER BY length(p) LIMIT 1
RETURN length(p) AS steps,
       [r IN relationships(p) | {type: type(r), networkGroupId: r.networkGroupId, crossesCut: r.networkGroupId IS NULL}] AS links;
