# Roadmap

The shared expenses MVP supports local George and Raiffeisen imports, household rules, manual review, exact two-member EUR settlements, immutable corrections and a bilingual spending dashboard. See the [walkthrough](../README.md#try-a-settlement) and [calculation policy](architecture.md#financial-calculation).

## Future work

- Add local authentication, individual preferences and backup and restore tools. Require TLS and access controls before LAN deployment.
- Support deliberate reconciliation of ambiguous statement overlaps and clarify bank-specific timestamp semantics.
- Consider a monthly trend from non-overlapping current revisions and exportable reports. Keep historical figures independent of live rules.
- Evaluate broader allocation models only if everyday use warrants them. Keep automated category suggestions separate from financial obligations.
