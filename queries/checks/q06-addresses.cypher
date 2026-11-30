// Q6 rules: masked address texts are unique within each method; no node carries two of the labels NetworkMaskedAddress, PortfolioMaskedAddress and
// MailDropAddress; the list key is address|zip5 (zip5 empty when absent); every portfolio masked address counts at least one masked identity (the
// total equals the release's, checked by scripts/load_service_addresses.py and tests/q6_3, not fixed here). Returns the violation count.
CALL () {
  MATCH (a:NetworkMaskedAddress)
  WITH a.address AS text, count(*) AS n
  WHERE n > 1
  RETURN count(text) AS duplicateText
}
CALL () {
  MATCH (a:PortfolioMaskedAddress)
  WITH a.address AS text, count(*) AS n
  WHERE n > 1
  RETURN count(text) AS duplicatePortfolioText
}
CALL () {
  MATCH (a)
  WHERE size([l IN labels(a) WHERE l IN ['NetworkMaskedAddress', 'PortfolioMaskedAddress', 'MailDropAddress']]) > 1
  RETURN count(a) AS bothLabels
}
CALL () {
  MATCH (a:PortfolioMaskedAddress)
  WHERE a.maskedIdentities IS NULL OR a.maskedIdentities < 1
  RETURN count(a) AS badIdentityTotal
}
CALL () {
  MATCH (a:MailDropAddress)
  WHERE a.listKey <> a.address + '|' + coalesce(a.zip5, '')
  RETURN count(a) AS badListKey
}
RETURN duplicateText + duplicatePortfolioText + bothLabels + badListKey + badIdentityTotal AS violationCount
